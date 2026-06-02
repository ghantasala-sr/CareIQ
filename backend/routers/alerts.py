from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse

from data.store import care_gaps

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("")
async def alerts() -> EventSourceResponse:
    async def event_stream():
        top = care_gaps()[:3]
        for gap in top:
            yield {"event": "care_gap", "data": json.dumps(gap.model_dump())}
            await asyncio.sleep(0.25)

    return EventSourceResponse(event_stream())
