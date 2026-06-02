from __future__ import annotations

import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict

from agent.state import AgentState
from services.audit_store import append_audit_record

logger = logging.getLogger(__name__)

# Background writer for BigQuery so the request path isn't blocked on network I/O.
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="audit-bq")


def _build_payload(state: AgentState, response_time_ms: int) -> Dict[str, Any]:
    return {
        "query_id": state.get("query_id", ""),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_id": state["user_id"],
        "user_role": state["user_role"],
        "query_text": state["query"],
        "mode": state["mode"],
        "patient_id": state.get("patient_id"),
        "namespaces_queried": state.get("tools_called", []),
        "chunks_retrieved": len(state.get("retrieved_chunks", [])),
        "patient_context_used": bool(state.get("patient_context")),
        "confidence_tier": state.get("confidence_tier", "verified"),
        "phi_detected_in_query": state.get("phi_detected", False),
        "tools_called": state.get("tools_called", []),
        "response_time_ms": response_time_ms,
        "session_id": state["session_id"],
    }


def fire_and_forget(state: AgentState, response_time_ms: int) -> None:
    """Record an audit entry. Fully synchronous + event-loop-independent: appends to the
    in-memory store immediately (so /audit reflects it at once) and writes to BigQuery on a
    background thread. Safe from sync endpoints and threadpool-run streaming generators."""
    payload = _build_payload(state, response_time_ms)
    try:
        append_audit_record(payload)
    except Exception as exc:  # pragma: no cover - never break the request
        logger.warning("audit_append_failed %s", exc)
    if os.getenv("GCP_PROJECT_ID"):
        _executor.submit(_bigquery_insert, payload)
    logger.info("careiq_audit_log %s", payload.get("query_id"))


def _bigquery_insert(payload: Dict[str, Any]) -> None:
    try:
        from google.cloud import bigquery

        project_id = os.getenv("GCP_PROJECT_ID")
        dataset_id = os.getenv("BIGQUERY_DATASET", "careiq_audit")
        table_id = os.getenv("BIGQUERY_TABLE", "query_audit_log")
        table = f"{project_id}.{dataset_id}.{table_id}"
        row = {
            "query_id": payload["query_id"],
            "timestamp": payload["timestamp"],
            "user_id": payload["user_id"],
            "user_role": payload["user_role"],
            "query_text": payload["query_text"],
            "mode": payload["mode"],
            "patient_id": payload.get("patient_id"),
            "namespaces_queried": payload.get("namespaces_queried", []),
            "chunks_retrieved": payload.get("chunks_retrieved", 0),
            "patient_context_used": payload.get("patient_context_used", False),
            "confidence_tier": payload.get("confidence_tier", "verified"),
            "phi_detected_in_query": payload.get("phi_detected_in_query", False),
            "phi_types_found": payload.get("phi_types_found", []),
            "tools_called": payload.get("tools_called", []),
            "response_time_ms": payload.get("response_time_ms", 0),
            "session_id": payload["session_id"],
        }
        client = bigquery.Client(project=project_id)
        errors = client.insert_rows_json(table, [row])
        if errors:
            logger.warning("bigquery_audit_insert_errors %s", errors)
    except Exception as exc:  # pragma: no cover - best effort
        logger.warning("bigquery_audit_insert_skipped %s", exc)
