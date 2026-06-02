from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


class AgentState(TypedDict):
    query: str
    user_id: str
    user_role: str
    patient_id: Optional[str]
    mode: str
    session_id: str
    retrieved_chunks: List[Dict]
    patient_context: Optional[Dict]
    tools_called: List[str]
    clinical_answer: Optional[str]
    payer_guidance: Optional[str]
    care_gaps: Optional[List[Dict]]
    insights: List[str]
    viz_type: str
    viz_config: Optional[Dict]
    confidence_tier: str
    confidence_reason: str
    citations: List[Dict]
    phi_detected: bool
    final_response: str
    suggested_queries: List[str]
    action_required: bool
    pending_action: Optional[Dict[str, Any]]
