from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


class SessionTimeoutMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, timeout_minutes: int = 15):
        super().__init__(app)
        self.timeout_minutes = timeout_minutes

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-CareIQ-Session-Timeout-Minutes"] = str(self.timeout_minutes)
        response.headers["Cache-Control"] = "no-store"
        return response
