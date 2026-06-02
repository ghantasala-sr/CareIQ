from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

from data.schemas import MemorySnapshot, MemoryTurn
from services import memory_store


MAX_TURNS = 12
_sessions: Dict[str, List[MemoryTurn]] = {}
_active_patient: Dict[str, str] = {}
_hydrated: Set[str] = set()  # sessions already loaded from BigQuery (avoids re-querying per turn)


def _ensure_hydrated(session_id: str) -> None:
    """Load a session's turns from BigQuery the first time the process sees it, so
    context survives restarts and stable-session-id page reloads. No-op once cached."""
    if session_id in _hydrated:
        return
    _hydrated.add(session_id)
    turns = memory_store.load_session(session_id)
    if turns:
        _sessions[session_id] = turns[-MAX_TURNS:]
        for turn in reversed(turns):
            if turn.patient_id:
                _active_patient[session_id] = turn.patient_id
                break


def get_memory(session_id: str) -> MemorySnapshot:
    _ensure_hydrated(session_id)
    turns = _sessions.get(session_id, [])
    return MemorySnapshot(
        session_id=session_id,
        active_patient_id=_active_patient.get(session_id),
        turn_count=len(turns),
        turns=turns[-MAX_TURNS:],
    )


def remember_turn(
    session_id: str,
    role: str,
    content: str,
    patient_id: Optional[str] = None,
    query_id: Optional[str] = None,
) -> MemorySnapshot:
    _ensure_hydrated(session_id)
    if patient_id:
        _active_patient[session_id] = patient_id
    timestamp = datetime.now(timezone.utc)
    turn = MemoryTurn(
        role=role,  # type: ignore[arg-type]
        content=content,
        patient_id=patient_id or _active_patient.get(session_id),
        query_id=query_id,
        timestamp=timestamp,
    )
    turns = _sessions.setdefault(session_id, [])
    turns.append(turn)
    if len(turns) > MAX_TURNS:
        del turns[:-MAX_TURNS]
    # Write-through to BigQuery (fire-and-forget; no-op if not configured).
    memory_store.persist_turn(session_id, turn.role, turn.content, turn.patient_id, query_id, timestamp)
    return get_memory(session_id)


def resolve_patient_id(session_id: str, explicit_patient_id: Optional[str]) -> Optional[str]:
    if explicit_patient_id:
        _active_patient[session_id] = explicit_patient_id
        return explicit_patient_id
    _ensure_hydrated(session_id)
    return _active_patient.get(session_id)


def contextualize_query(session_id: str, query: str) -> str:
    memory = get_memory(session_id)
    if not memory.turns:
        return query
    recent = "\n".join(f"{turn.role}: {turn.content[:280]}" for turn in memory.turns[-4:])
    active = f"Active patient: {memory.active_patient_id}\n" if memory.active_patient_id else ""
    return f"{active}Recent conversation:\n{recent}\n\nCurrent user query: {query}"


def clear_memory(session_id: str) -> MemorySnapshot:
    _sessions.pop(session_id, None)
    _active_patient.pop(session_id, None)
    _hydrated.add(session_id)  # keep marked so we don't re-load the pre-reset turns
    # Append a reset marker so a later restart/reload ignores everything before it.
    memory_store.persist_reset(session_id, datetime.now(timezone.utc))
    return get_memory(session_id)
