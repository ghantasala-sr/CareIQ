from __future__ import annotations

from datetime import datetime, timezone
import os
from typing import List

from data.schemas import AuditRecord, AuditSummary


MAX_AUDIT_RECORDS = 500
_records: List[AuditRecord] = []


def append_audit_record(payload: dict) -> AuditRecord:
    record = AuditRecord(
        query_id=payload["query_id"],
        timestamp=datetime.fromisoformat(payload["timestamp"]),
        user_id=payload["user_id"],
        user_role=payload["user_role"],
        query_text=payload["query_text"],
        mode=payload["mode"],
        patient_id=payload.get("patient_id"),
        namespaces_queried=payload.get("namespaces_queried", []),
        chunks_retrieved=payload.get("chunks_retrieved", 0),
        patient_context_used=payload.get("patient_context_used", False),
        confidence_tier=payload.get("confidence_tier", "verified"),
        phi_detected_in_query=payload.get("phi_detected_in_query", False),
        tools_called=payload.get("tools_called", []),
        response_time_ms=payload.get("response_time_ms", 0),
        session_id=payload["session_id"],
    )
    _records.insert(0, record)
    del _records[MAX_AUDIT_RECORDS:]
    return record


def audit_summary(limit: int = 100) -> AuditSummary:
    records = _records[:limit]
    total = len(_records)
    response_times = [record.response_time_ms for record in _records]
    return AuditSummary(
        total_queries=total,
        phi_events=sum(1 for record in _records if record.phi_detected_in_query),
        verified=sum(1 for record in _records if record.confidence_tier == "verified"),
        partial=sum(1 for record in _records if record.confidence_tier == "partial"),
        insufficient=sum(1 for record in _records if record.confidence_tier == "insufficient"),
        average_response_time_ms=int(sum(response_times) / len(response_times)) if response_times else 0,
        records=records,
    )


def audit_summary_from_bigquery(limit: int = 100) -> AuditSummary | None:
    if not os.getenv("GCP_PROJECT_ID"):
        return None
    try:
        from google.cloud import bigquery

        project_id = os.getenv("GCP_PROJECT_ID")
        dataset_id = os.getenv("BIGQUERY_DATASET", "careiq_audit")
        table_id = os.getenv("BIGQUERY_TABLE", "query_audit_log")
        client = bigquery.Client(project=project_id)
        table = f"`{project_id}.{dataset_id}.{table_id}`"
        query = f"""
        SELECT
          query_id, timestamp, user_id, user_role, query_text, mode, patient_id,
          namespaces_queried, chunks_retrieved, patient_context_used,
          confidence_tier, phi_detected_in_query, tools_called,
          response_time_ms, session_id
        FROM {table}
        ORDER BY timestamp DESC
        LIMIT @limit
        """
        job_config = bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("limit", "INT64", limit)]
        )
        records = [
            AuditRecord(
                query_id=row.query_id,
                timestamp=row.timestamp,
                user_id=row.user_id,
                user_role=row.user_role,
                query_text=row.query_text,
                mode=row.mode,
                patient_id=row.patient_id,
                namespaces_queried=list(row.namespaces_queried or []),
                chunks_retrieved=row.chunks_retrieved,
                patient_context_used=row.patient_context_used,
                confidence_tier=row.confidence_tier,
                phi_detected_in_query=row.phi_detected_in_query,
                tools_called=list(row.tools_called or []),
                response_time_ms=row.response_time_ms,
                session_id=row.session_id,
            )
            for row in client.query(query, job_config=job_config).result()
        ]
        total = _bigquery_scalar(client, f"SELECT COUNT(*) FROM {table}")
        phi_events = _bigquery_scalar(client, f"SELECT COUNT(*) FROM {table} WHERE phi_detected_in_query = TRUE")
        verified = _bigquery_scalar(client, f"SELECT COUNT(*) FROM {table} WHERE confidence_tier = 'verified'")
        partial = _bigquery_scalar(client, f"SELECT COUNT(*) FROM {table} WHERE confidence_tier = 'partial'")
        insufficient = _bigquery_scalar(client, f"SELECT COUNT(*) FROM {table} WHERE confidence_tier = 'insufficient'")
        average = _bigquery_scalar(client, f"SELECT CAST(COALESCE(AVG(response_time_ms), 0) AS INT64) FROM {table}")
        return AuditSummary(
            total_queries=total,
            phi_events=phi_events,
            verified=verified,
            partial=partial,
            insufficient=insufficient,
            average_response_time_ms=average,
            records=records,
        )
    except Exception:
        return None


def _bigquery_scalar(client, query: str) -> int:
    for row in client.query(query).result():
        return int(row[0])
    return 0


def seed_startup_audits() -> None:
    if _records:
        return
    now = datetime.now(timezone.utc).isoformat()
    samples = [
        ("audit-demo-001", "What should I consider when adjusting this patient's diabetes management?", "verified", "PT-001", 42),
        ("audit-demo-002", "Is metformin safe for this patient given her kidney function?", "partial", "PT-001", 39),
        ("audit-demo-003", "Show me the care gap dashboard", "verified", None, 18),
    ]
    for query_id, query, tier, patient_id, response_time in samples:
        append_audit_record(
            {
                "query_id": query_id,
                "timestamp": now,
                "user_id": "demo-user-001",
                "user_role": "clinician" if patient_id else "care_coordinator",
                "query_text": query,
                "mode": "ask" if patient_id else "surface",
                "patient_id": patient_id,
                "namespaces_queried": ["clinical_knowledge", "payer_guidelines"] + (["patient_context"] if patient_id else []),
                "chunks_retrieved": 8,
                "patient_context_used": bool(patient_id),
                "confidence_tier": tier,
                "phi_detected_in_query": False,
                "tools_called": ["clinical_knowledge", "payer_guidelines"] + (["patient_context"] if patient_id else []),
                "response_time_ms": response_time,
                "session_id": "demo-seeded",
            }
        )
