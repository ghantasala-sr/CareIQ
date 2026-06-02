from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from fastapi import APIRouter, Query

from data.schemas import DashboardSummary
from data.store import care_gaps

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardSummary)
async def dashboard(user_role: str = Query("care_coordinator")) -> DashboardSummary:
    restricted = user_role != "care_coordinator"
    gaps = [] if restricted else care_gaps()
    by_priority = Counter(gap.priority for gap in gaps)
    by_gap_type = Counter(gap.gap_type for gap in gaps)
    return DashboardSummary(
        total_flagged=len(gaps),
        critical=by_priority.get("critical", 0),
        urgent=by_priority.get("urgent", 0),
        routine=by_priority.get("routine", 0),
        by_gap_type=dict(by_gap_type),
        by_priority=dict(by_priority),
        care_gaps=gaps,
        updated_at=datetime.now(timezone.utc),
        role=user_role,
        restricted=restricted,
    )
