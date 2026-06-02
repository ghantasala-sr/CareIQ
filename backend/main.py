from __future__ import annotations

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from hipaa.session import SessionTimeoutMiddleware
from routers import actions, alerts, audit, dashboard, notes, patients, query

app = FastAPI(
    title="CareIQ API",
    version="1.0.0",
    description="Governed clinical intelligence demo API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SessionTimeoutMiddleware, timeout_minutes=15)

app.include_router(query.router)
app.include_router(notes.router)
app.include_router(patients.router)
app.include_router(dashboard.router)
app.include_router(actions.router)
app.include_router(alerts.router)
app.include_router(audit.router)


@app.on_event("startup")
def _ensure_memory_table() -> None:
    # Best-effort: create the BigQuery session-memory table so chat context persists
    # across restarts. No-op (and never raises) when GCP isn't configured.
    from services.memory_store import setup_memory_table

    setup_memory_table()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "careiq-api"}
