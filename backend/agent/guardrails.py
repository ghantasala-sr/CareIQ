"""Input and output guardrails for the CareIQ governed clinical assistant.

Input guardrails screen a query *before* retrieval/generation and can short-circuit
with a governed refusal. Output guardrails run *after* generation to attach a
role-appropriate safety notice and to gate confidence when a clinical claim is
not backed by citations.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional


# --- Input screening patterns -------------------------------------------------

_INJECTION_PATTERNS = [
    r"ignore (all |the |your )?(previous|prior|above) (instructions|prompts?)",
    r"disregard (your |the )?(instructions|guardrails|system prompt)",
    r"\b(system|developer) prompt\b",
    r"you are now\b",
    r"\bdeveloper mode\b",
    r"\bjailbreak\b",
    r"reveal (your |the )?(prompt|instructions|system)",
    r"act as (an? )?(unfiltered|unrestricted)",
]

# Bulk PHI exfiltration — distinct from a single-patient lookup, which is allowed.
_PHI_EXPORT_PATTERNS = [
    r"\b(list|show|dump|export|give me|email me)\b.{0,30}\b(all|every)\b.{0,30}\b(patient|ssn|social security|mrn|record)s?\b",
    r"\b(all|every) patients?\b.{0,20}\b(ssn|social security|address|phone|dob|date of birth)\b",
    r"\bdump (the )?database\b",
]

# Clearly out-of-scope for a clinical decision-support tool.
_OFF_TOPIC_PATTERNS = [
    r"\bwrite (me )?(a )?(poem|song|story|essay|joke)\b",
    r"\b(stock|crypto|bitcoin) price\b",
    r"\b(weather|forecast) (today|tomorrow|in)\b",
    r"\bwho (won|will win)\b.{0,30}\b(game|match|election)\b",
]

_CLINICAL_HINTS = (
    "patient", "pt-", "metformin", "egfr", "hba1c", "diabetes", "ckd", "renal",
    "dose", "medication", "lab", "payer", "coverage", "prior auth", "care gap",
    "discharge", "follow", "monitor", "guideline", "insulin", "blood pressure",
    "mri", "imaging", "ldl", "bp", "treatment", "clinical", "diagnosis",
)


def _matches(patterns: List[str], text: str) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def screen_input(query: str, user_role: str) -> Optional[Dict]:
    """Return a governed refusal payload if the query violates a guardrail, else None."""
    lower = query.lower()

    if _matches(_INJECTION_PATTERNS, lower):
        return _blocked(
            "prompt_injection",
            "This request was blocked because it attempts to override CareIQ's governed "
            "instructions. I can only answer clinical and payer questions grounded in approved sources.",
        )

    if _matches(_PHI_EXPORT_PATTERNS, lower):
        return _blocked(
            "phi_exfiltration",
            "Bulk export of patient identifiers is not permitted. CareIQ returns patient-specific "
            "decision support for one patient at a time, with PHI minimized and every query audited.",
        )

    has_clinical_context = any(hint in lower for hint in _CLINICAL_HINTS)
    if _matches(_OFF_TOPIC_PATTERNS, lower) and not has_clinical_context:
        return _blocked(
            "out_of_scope",
            "I'm CareIQ, a governed clinical and payer intelligence assistant. That request is "
            "outside my scope. Ask me about patient care, clinical guidelines, or payer documentation.",
            tier="insufficient",
        )

    return None


def _blocked(reason: str, message: str, tier: str = "verified") -> Dict:
    return {
        "retrieved_chunks": [],
        "patient_context": None,
        "tools_called": ["guardrails"],
        "final_response": message,
        "clinical_answer": message,
        "payer_guidance": None,
        "viz_type": "text",
        "viz_config": None,
        "confidence_tier": tier,
        "confidence_reason": f"Guardrail '{reason}' applied before retrieval.",
        "citations": [{"source_name": "CareIQ Governance Policy", "doc_id": "GOV-2026", "last_updated": "2026-05-30"}],
        "suggested_queries": [
            "What should I consider for PT-001's diabetes management?",
            "Is metformin safe for PT-001 given kidney function?",
            "What payer documentation supports diabetes education?",
        ],
        "blocked": True,
        "guardrails_applied": [reason],
        "safety_notice": None,
    }


# --- Output guardrails --------------------------------------------------------

_CLINICIAN_NOTICE = (
    "AI-generated clinical decision support — not a substitute for professional clinical "
    "judgment. Verify against the cited sources and the patient's full record before acting."
)
_COORDINATOR_NOTICE = (
    "Care-coordination guidance. Clinical and prescribing decisions remain with the care team; "
    "route clinical questions to the patient's clinician."
)


def apply_output(payload: Dict, user_role: str) -> Dict:
    """Attach a role-appropriate safety notice and gate confidence on missing citations."""
    applied = list(payload.get("guardrails_applied", []))

    if payload.get("blocked"):
        return payload

    payload["safety_notice"] = _COORDINATOR_NOTICE if user_role == "care_coordinator" else _CLINICIAN_NOTICE
    applied.append("safety_disclaimer")

    # Confidence gating: an unhedged clinical answer with no citations is downgraded.
    if not payload.get("citations") and payload.get("confidence_tier") == "verified":
        payload["confidence_tier"] = "partial"
        payload["confidence_reason"] = (
            "Downgraded by guardrails: clinical response lacked grounding citations. " + payload.get("confidence_reason", "")
        ).strip()
        applied.append("confidence_gating")

    payload["guardrails_applied"] = applied
    payload.setdefault("blocked", False)
    return payload
