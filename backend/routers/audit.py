from __future__ import annotations

from fastapi import APIRouter, Query

from data.schemas import AuditSummary, MemorySnapshot
from services.audit_store import audit_summary, audit_summary_from_bigquery, seed_startup_audits
from services.memory import clear_memory, get_memory

router = APIRouter(tags=["audit"])


@router.get("/audit", response_model=AuditSummary)
async def audit(limit: int = Query(100, ge=1, le=500)) -> AuditSummary:
    bigquery_summary = audit_summary_from_bigquery(limit=limit)
    if bigquery_summary:
        return bigquery_summary
    seed_startup_audits()
    return audit_summary(limit=limit)


@router.get("/memory/{session_id}", response_model=MemorySnapshot)
async def memory(session_id: str) -> MemorySnapshot:
    return get_memory(session_id)


@router.delete("/memory/{session_id}", response_model=MemorySnapshot)
async def delete_memory(session_id: str) -> MemorySnapshot:
    return clear_memory(session_id)
