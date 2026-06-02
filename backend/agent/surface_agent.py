from __future__ import annotations

from collections import Counter
from typing import Dict

from data.store import care_gaps


def _citation(source_name: str, doc_id: str) -> Dict:
    return {"source_name": source_name, "doc_id": doc_id, "last_updated": "2026-05-30"}


def run_surface(user_role: str) -> Dict:
    """Population-level care-gap surfacing. This is a Care Coordinator capability;
    clinicians get a governed, role-appropriate explanation instead of patient lists."""
    if user_role != "care_coordinator":
        message = (
            "Population care-gap surfacing is a Care Coordinator capability. As a clinician, your "
            "workspace is patient-level clinical decision support in Ask mode — switch to the Care "
            "Coordinator role to see the outreach queue, or open a patient in Ask for clinical guidance."
        )
        return {
            "retrieved_chunks": [],
            "patient_context": None,
            "care_gaps": [],
            "insights": ["Care-gap surfacing is restricted to the Care Coordinator role."],
            "tools_called": ["rbac"],
            "final_response": message,
            "clinical_answer": message,
            "payer_guidance": None,
            "viz_type": "text",
            "viz_config": None,
            "confidence_tier": "verified",
            "confidence_reason": "RBAC rule applied before retrieval.",
            "citations": [_citation("CareIQ RBAC Policy", "RBAC-2026")],
            "suggested_queries": [
                "What should I consider for PT-001's diabetes management?",
                "Is metformin safe for PT-001 given kidney function?",
                "What payer documentation supports diabetes education?",
            ],
        }

    gaps = care_gaps()
    by_priority = Counter(gap.priority for gap in gaps)
    by_gap_type = Counter(gap.gap_type for gap in gaps)
    final = (
        f"{len(gaps)} patients are flagged for outreach: {by_priority.get('critical', 0)} critical, "
        f"{by_priority.get('urgent', 0)} urgent, {by_priority.get('routine', 0)} routine. "
        "Critical post-discharge and medication-adherence gaps are sorted to the top of the queue."
    )
    return {
        "retrieved_chunks": [],
        "patient_context": None,
        "care_gaps": [gap.model_dump() for gap in gaps],
        "insights": [
            f"{len(gaps)} patients flagged for outreach.",
            "Critical and urgent records are sorted to the top.",
            "Open a patient row to switch into Ask mode with context loaded.",
        ],
        "tools_called": ["patient_context", "care_gaps"],
        "final_response": final,
        "clinical_answer": final,
        "payer_guidance": None,
        "viz_type": "bar",
        "viz_config": {"data": [{"name": k.replace("_", " "), "value": v} for k, v in by_gap_type.items()]},
        "confidence_tier": "verified",
        "confidence_reason": "Grounded in the live synthetic care-gap dataset.",
        "citations": [_citation("CareIQ Care Gap Engine", "CG-ENGINE-2026")],
        "suggested_queries": [
            "Which patients are critical post-discharge follow-ups?",
            "What should I know before calling PT-002?",
            "Show medication-adherence gaps over 120 days overdue",
        ],
    }
