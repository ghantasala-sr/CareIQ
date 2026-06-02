from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


Role = Literal["clinician", "care_coordinator"]
Mode = Literal["ask", "surface", "dashboard", "audit"]
ConfidenceTier = Literal["verified", "partial", "insufficient"]
VizType = Literal["bar", "line", "progress", "scorecard", "table", "text", "vitals_trend"]


class Medication(BaseModel):
    name: str
    dose: str
    frequency: str


class Patient(BaseModel):
    patient_id: str
    age: int
    gender: str
    conditions: List[str]
    current_medications: List[Medication]
    recent_labs: Dict[str, Any]
    last_visit_date: str
    insurance_type: str
    risk_score: Literal["low", "medium", "high", "critical"]


class CareGap(BaseModel):
    gap_id: str
    patient_id: str
    patient_age: int
    conditions: List[str]
    gap_type: str
    risk_score: Literal["low", "medium", "high", "critical"]
    assigned_coordinator: str
    priority: Literal["routine", "urgent", "critical"]
    suggested_action: str
    days_overdue: int = 0
    medication: Optional[str] = None
    days_since_last_fill: Optional[int] = None
    days_since_discharge: Optional[int] = None
    lab_flagged: Optional[str] = None


class Citation(BaseModel):
    source_name: str
    doc_id: str
    last_updated: str


class SourcePassage(BaseModel):
    """A verbatim passage from a retrieved source that grounds part of the answer
    (produced by Anthropic's Citations API)."""
    source_name: str
    doc_id: str
    cited_text: str


class Calculation(BaseModel):
    """Result of a tool invoked agentically via tool use (local calculator or MCP server)."""
    name: str
    inputs: Dict[str, Any]
    result: str
    detail: Optional[str] = None
    source: Optional[str] = None  # e.g. "MCP: careiq-fda" when served by an MCP server


class QueryRequest(BaseModel):
    query: str
    user_id: str = "demo-user-001"
    user_role: Role = "clinician"
    patient_id: Optional[str] = None
    mode: Mode = "ask"
    session_id: str


class MemoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    patient_id: Optional[str] = None
    query_id: Optional[str] = None
    timestamp: datetime


class MemorySnapshot(BaseModel):
    session_id: str
    active_patient_id: Optional[str] = None
    turn_count: int
    turns: List[MemoryTurn] = Field(default_factory=list)


class AgentResponse(BaseModel):
    query_id: str
    mode: Mode
    final_response: str
    clinical_answer: Optional[str] = None
    payer_guidance: Optional[str] = None
    care_gaps: Optional[List[CareGap]] = None
    insights: List[str] = Field(default_factory=list)
    viz_type: VizType = "text"
    viz_config: Optional[Dict[str, Any]] = None
    confidence_tier: ConfidenceTier = "verified"
    confidence_reason: str = "Grounded in retrieved demo source data."
    citations: List[Citation] = Field(default_factory=list)
    suggested_queries: List[str] = Field(default_factory=list)
    action_required: bool = False
    pending_action: Optional[Dict[str, Any]] = None
    tools_called: List[str] = Field(default_factory=list)
    phi_detected: bool = False
    response_time_ms: int = 0
    safety_notice: Optional[str] = None
    guardrails_applied: List[str] = Field(default_factory=list)
    blocked: bool = False
    source_passages: List[SourcePassage] = Field(default_factory=list)
    calculations: List[Calculation] = Field(default_factory=list)
    grounding_score: Optional[float] = None
    unsupported_claims: List[str] = Field(default_factory=list)
    memory: Optional[MemorySnapshot] = None


class DashboardSummary(BaseModel):
    total_flagged: int
    critical: int
    urgent: int
    routine: int
    by_gap_type: Dict[str, int]
    by_priority: Dict[str, int]
    care_gaps: List[CareGap]
    updated_at: datetime
    role: str = "care_coordinator"
    restricted: bool = False


class ActionRequest(BaseModel):
    gap_id: str
    action: Literal["approve", "dismiss", "snooze"]
    user_id: str = "demo-user-001"


NoteType = Literal["soap", "visit_summary", "patient_summary", "prior_auth_letter"]


class NoteRequest(BaseModel):
    session_id: str
    patient_id: Optional[str] = None
    note_type: NoteType = "soap"
    user_role: Role = "clinician"


class NoteResponse(BaseModel):
    note_type: str
    title: str
    content: str
    patient_id: Optional[str] = None
    generated_at: datetime
    generation_provider: str = "anthropic"


class AuditRecord(BaseModel):
    query_id: str
    timestamp: datetime
    user_id: str
    user_role: str
    query_text: str
    mode: str
    patient_id: Optional[str] = None
    namespaces_queried: List[str] = Field(default_factory=list)
    chunks_retrieved: int
    patient_context_used: bool
    confidence_tier: str
    phi_detected_in_query: bool
    tools_called: List[str] = Field(default_factory=list)
    response_time_ms: int
    session_id: str


class AuditSummary(BaseModel):
    total_queries: int
    phi_events: int
    verified: int
    partial: int
    insufficient: int
    average_response_time_ms: int
    records: List[AuditRecord]
