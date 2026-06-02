"""Ambient documentation: generate clinical notes (SOAP, visit summary, patient-friendly
summary, prior-authorization letter) from the patient record + the chat conversation."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Optional

from data.schemas import NoteResponse
from data.store import get_patient
from services.llm import llm_service
from services.memory import get_memory

_NOTE_SPECS = {
    "soap": (
        "SOAP Note",
        "Write a concise clinical SOAP note with `## Subjective`, `## Objective`, `## Assessment`, "
        "and `## Plan` sections. Use the patient's recorded labs and medications in Objective.",
    ),
    "visit_summary": (
        "Visit Summary",
        "Write a clinical visit summary: reason for encounter, key findings, decisions made, and "
        "follow-up actions with timeframes.",
    ),
    "patient_summary": (
        "Patient Summary",
        "Write a warm, plain-language summary FOR THE PATIENT at roughly a 6th-grade reading level: "
        "what we discussed, what it means, and what to do next. Avoid jargon; define any necessary terms.",
    ),
    "prior_auth_letter": (
        "Prior Authorization Letter",
        "Draft a prior-authorization letter to the payer establishing medical necessity: patient "
        "diagnosis and risk factors, objective findings (labs), prior management, the requested "
        "service/medication, and why it changes management. Professional letter format.",
    ),
}

_DISCLAIMER = (
    "\n\n---\n*AI-drafted by CareIQ from the patient record and conversation. "
    "Requires clinician review and sign-off before use.*"
)


def generate_note(session_id: str, patient_id: Optional[str], note_type: str, user_role: str) -> NoteResponse:
    title, instruction = _NOTE_SPECS.get(note_type, _NOTE_SPECS["soap"])
    patient = get_patient(patient_id)
    memory = get_memory(session_id)
    transcript = "\n".join(f"{turn.role}: {turn.content}" for turn in memory.turns) or "(no prior conversation)"
    patient_block = patient.model_dump() if patient else "(no patient selected — use the conversation only)"
    now = datetime.now(timezone.utc)

    if not llm_service.available:
        content = (
            f"# {title}\n\n_(Demo fallback — set ANTHROPIC_API_KEY for AI-generated notes.)_\n\n"
            f"**Patient:** {patient_id or 'N/A'}\n\n**Conversation:**\n{transcript}{_DISCLAIMER}"
        )
        return NoteResponse(
            note_type=note_type, title=title, content=content, patient_id=patient_id,
            generated_at=now, generation_provider="deterministic_fallback",
        )

    system = (
        "You are CareIQ, generating governed clinical documentation for a "
        f"{user_role}. {instruction} Use ONLY the patient record and conversation provided; "
        "do not invent findings. Output clean Markdown."
    )
    user = (
        f"Patient record:\n{patient_block}\n\n"
        f"Conversation so far:\n{transcript}\n\n"
        f"Generate the {title.lower()} now."
    )
    message = llm_service._client.messages.create(
        model=llm_service.model,
        max_tokens=1200,
        temperature=0.2,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in message.content if getattr(b, "type", "") == "text").strip()
    return NoteResponse(
        note_type=note_type,
        title=title,
        content=(text + _DISCLAIMER) if text else f"# {title}\n\n(No content generated.){_DISCLAIMER}",
        patient_id=patient_id,
        generated_at=now,
        generation_provider="anthropic",
    )
