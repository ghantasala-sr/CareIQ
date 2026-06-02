"""Durable, BigQuery-backed persistence for chat session memory.

Each user/assistant turn is appended as a row keyed by session_id, so conversation
context survives backend restarts and (with a stable session_id) page reloads. A
"reset" marker row is written on patient-switch / clear so loads ignore prior turns
WITHOUT a DML delete (which would fail on rows still in BigQuery's streaming buffer).

Writes are fire-and-forget on a small threadpool to keep them off the request path;
the in-process cache in services/memory.py serves reads during a live session, so BQ
is only queried to hydrate a session the process hasn't seen yet.
"""
from __future__ import annotations

import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import List, Optional

from data.schemas import MemoryTurn

logger = logging.getLogger(__name__)

_MEMORY_TABLE = os.getenv("BIGQUERY_MEMORY_TABLE", "session_memory")
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="memory-bq")

MEMORY_SCHEMA = [
    ("session_id", "STRING", "REQUIRED"),
    ("role", "STRING", "REQUIRED"),  # user | assistant | reset
    ("content", "STRING", "NULLABLE"),
    ("patient_id", "STRING", "NULLABLE"),
    ("query_id", "STRING", "NULLABLE"),
    ("created_at", "TIMESTAMP", "REQUIRED"),
]


def enabled() -> bool:
    return bool(os.getenv("GCP_PROJECT_ID"))


def _table_id() -> str:
    project = os.getenv("GCP_PROJECT_ID")
    dataset = os.getenv("BIGQUERY_DATASET", "careiq_audit")
    return f"{project}.{dataset}.{_MEMORY_TABLE}"


def setup_memory_table() -> dict:
    if not enabled():
        return {"status": "not_configured", "table": _MEMORY_TABLE}
    try:
        from google.cloud import bigquery

        project = os.getenv("GCP_PROJECT_ID")
        dataset = os.getenv("BIGQUERY_DATASET", "careiq_audit")
        client = bigquery.Client(project=project)
        dataset_ref = bigquery.Dataset(f"{project}.{dataset}")
        dataset_ref.location = os.getenv("GCP_REGION", "us-central1")
        client.create_dataset(dataset_ref, exists_ok=True)
        schema = [bigquery.SchemaField(n, t, mode=m) for n, t, m in MEMORY_SCHEMA]
        client.create_table(bigquery.Table(_table_id(), schema=schema), exists_ok=True)
        return {"status": "ready", "table": _table_id()}
    except Exception as exc:  # pragma: no cover - best effort
        return {"status": "error", "table": _MEMORY_TABLE, "reason": str(exc)}


def _insert(rows: List[dict]) -> None:
    try:
        from google.cloud import bigquery

        client = bigquery.Client(project=os.getenv("GCP_PROJECT_ID"))
        errors = client.insert_rows_json(_table_id(), rows)
        if errors:
            logger.warning("bigquery_memory_insert_errors %s", errors)
    except Exception as exc:  # pragma: no cover - best effort
        logger.warning("bigquery_memory_insert_skipped %s", exc)


def persist_turn(
    session_id: str,
    role: str,
    content: str,
    patient_id: Optional[str],
    query_id: Optional[str],
    created_at: datetime,
) -> None:
    if not enabled():
        return
    _executor.submit(
        _insert,
        [
            {
                "session_id": session_id,
                "role": role,
                "content": content,
                "patient_id": patient_id,
                "query_id": query_id,
                "created_at": created_at.isoformat(),
            }
        ],
    )


def persist_reset(session_id: str, created_at: datetime) -> None:
    if not enabled():
        return
    _executor.submit(
        _insert,
        [
            {
                "session_id": session_id,
                "role": "reset",
                "content": None,
                "patient_id": None,
                "query_id": None,
                "created_at": created_at.isoformat(),
            }
        ],
    )


def load_session(session_id: str) -> Optional[List[MemoryTurn]]:
    """Return the turns persisted for this session (after the last reset marker), or
    None when BigQuery isn't configured/reachable so the caller keeps in-memory state."""
    if not enabled():
        return None
    try:
        from google.cloud import bigquery

        client = bigquery.Client(project=os.getenv("GCP_PROJECT_ID"))
        query = (
            f"SELECT role, content, patient_id, query_id, created_at "
            f"FROM `{_table_id()}` WHERE session_id = @sid ORDER BY created_at ASC"
        )
        config = bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("sid", "STRING", session_id)]
        )
        rows = list(client.query(query, job_config=config).result())

        # Keep only rows after the most recent reset marker.
        start = 0
        for index, row in enumerate(rows):
            if row.role == "reset":
                start = index + 1

        return [
            MemoryTurn(
                role=row.role,
                content=row.content or "",
                patient_id=row.patient_id,
                query_id=row.query_id,
                timestamp=row.created_at,
            )
            for row in rows[start:]
            if row.role != "reset"
        ]
    except Exception as exc:  # pragma: no cover - best effort
        logger.warning("bigquery_memory_load_skipped %s", exc)
        return None
