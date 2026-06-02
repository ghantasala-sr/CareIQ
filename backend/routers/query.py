from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from agent.graph import run_graph, run_graph_stream
from data.schemas import AgentResponse, QueryRequest

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=AgentResponse)
def query(request: QueryRequest) -> AgentResponse:
    # Sync endpoint: FastAPI runs it in a threadpool, off the event loop. This keeps the
    # MCP client's asyncio.run() calls (in the agentic tool phase) safe, and avoids
    # blocking the loop on Anthropic/Pinecone I/O.
    return run_graph(request)


@router.post("/stream")
async def query_stream(request: QueryRequest) -> StreamingResponse:
    """Server-Sent Events: `delta` events stream the answer tokens, then a final `done`
    event carries the full structured AgentResponse. Starlette runs the sync generator in
    a threadpool, so the blocking Anthropic stream doesn't stall the event loop."""
    return StreamingResponse(
        run_graph_stream(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # disable proxy buffering so deltas flush immediately
        },
    )
