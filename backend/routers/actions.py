from __future__ import annotations

from fastapi import APIRouter

from data.schemas import ActionRequest

router = APIRouter(prefix="/actions", tags=["actions"])


@router.post("/approve")
async def approve_action(request: ActionRequest) -> dict:
    return {"status": "recorded", "gap_id": request.gap_id, "action": request.action, "user_id": request.user_id}
