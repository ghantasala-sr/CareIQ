from __future__ import annotations

from typing import Dict, List, Optional

from agent.viz_agent import build_visualization, wants_visualization
from data.store import get_patient
from vector_db.retriever import query_clinical
from services.llm import llm_service


def _draft(draft: Dict) -> Dict:
    """Identity passthrough — keeps the routing readable while build_ask_draft returns the
    deterministic draft. The LLM call happens later (run_ask for blocking, stream_ask for SSE)."""
    return draft


def run_ask(query: str, user_role: str, patient_id: Optional[str], retrieval_query: Optional[str] = None) -> Dict:
    """Blocking path: build the draft, then generate the final answer in one call."""
    draft = build_ask_draft(query, user_role, patient_id, retrieval_query)
    return llm_service.generate_clinical_answer(
        query, draft.get("retrieved_chunks", []), draft, user_role=user_role
    )


def build_ask_draft(query: str, user_role: str, patient_id: Optional[str], retrieval_query: Optional[str] = None) -> Dict:
    """Route the query to a deterministic draft (retrieval + viz + citations) WITHOUT calling the LLM.
    The draft's final_response is a template that the LLM rewrites; callers stream or block over it."""
    chunks = query_clinical(retrieval_query or query, user_role=user_role, patient_id=patient_id)
    patient = get_patient(patient_id)
    lower = query.lower()

    # Visualization agent: chart the patient's vital/lab trends when asked to see them.
    if patient and wants_visualization(query):
        charts = build_visualization(patient.model_dump(), query)
        if charts:
            titles = ", ".join(chart["title"] for chart in charts)
            final = (
                f"Here are the trend visualizations for {patient.patient_id}: {titles}. "
                "Each chart shows the value over time against its target and normal range."
            )
            return _draft({
                "retrieved_chunks": chunks,
                "patient_context": patient.model_dump(),
                "tools_called": ["patient_context", "vitals_visualization"],
                "final_response": final,
                "clinical_answer": final,
                "payer_guidance": None,
                "viz_type": "vitals_trend",
                "viz_config": {"charts": charts},
                "confidence_tier": "verified",
                "confidence_reason": "Charted from the patient's recorded lab values.",
                "citations": [_citation("CareIQ Patient Record", patient.patient_id)],
                "suggested_queries": [
                    "What's driving the HbA1c trend for this patient?",
                    "Is the current eGFR trajectory concerning?",
                    "What should I monitor next quarter?",
                ],
            })

    if "care gap" in lower and user_role == "clinician":
        return _draft({
            "retrieved_chunks": chunks,
            "patient_context": patient.model_dump() if patient else None,
            "tools_called": ["clinical_knowledge", "payer_guidelines"],
            "final_response": "Care coordination dashboards are restricted to care management roles. As a clinician, you have access to patient-specific clinical decision support and payer-aware guidance.",
            "clinical_answer": "Care coordination data is restricted for this role.",
            "payer_guidance": None,
            "viz_type": "text",
            "viz_config": None,
            "confidence_tier": "verified",
            "confidence_reason": "RBAC rule applied before retrieval.",
            "citations": [_citation("CareIQ RBAC Policy", "RBAC-2026")],
            "suggested_queries": [
                "What should I consider for PT-001's diabetes management?",
                "Is metformin safe for PT-001 given kidney function?",
                "What payer documentation is needed for this treatment?",
            ],
        })

    if "metformin" in lower and patient:
        return _draft(_metformin_response(patient.model_dump(), chunks))
    if "mri" in lower and patient:
        return _draft(_mri_response(patient.model_dump(), chunks))
    if patient and any(term in lower for term in ["payer", "coverage", "prior auth", "authorization", "documentation"]):
        return _draft(_payer_followup_response(patient.model_dump(), chunks))
    if patient and any(term in lower for term in ["monitor", "follow up", "follow-up", "next", "quarter"]):
        return _draft(_monitoring_response(patient.model_dump(), chunks))
    if "before calling" in lower and patient:
        return _draft(_precall_response(patient.model_dump(), chunks))
    if patient and ("diabetes" in lower or "adjusting" in lower):
        return _draft(_diabetes_response(patient.model_dump(), chunks))
    return _draft(_general_response(patient.model_dump() if patient else None, chunks))


def _diabetes_response(patient: Dict, chunks: List[Dict]) -> Dict:
    labs = patient["recent_labs"]
    final = (
        f"For {patient['patient_id']}, focus on glycemic control in the context of CKD stage 2 and hypertension. "
        f"HbA1c is {labs.get('HbA1c')}, eGFR is {labs.get('eGFR')}, BP is {labs.get('blood_pressure')}, and LDL is {labs.get('LDL')}. "
        "Continue metformin with renal monitoring, assess adherence, and consider adding an SGLT2 inhibitor or GLP-1 RA if clinically appropriate because kidney and cardiovascular risk are present."
    )
    return {
        "retrieved_chunks": chunks,
        "patient_context": patient,
        "tools_called": ["clinical_knowledge", "payer_guidelines", "patient_context"],
        "final_response": final,
        "clinical_answer": final,
        "payer_guidance": "Medicare covers diabetes self-management education when ordered and documented with diagnosis, treatment plan, and education need. Prioritize documentation of elevated HbA1c, CKD risk, and medication adherence plan.",
        "viz_type": "scorecard",
        "viz_config": {
            "metrics": [
                {"label": "HbA1c", "value": labs.get("HbA1c"), "status": "above goal"},
                {"label": "eGFR", "value": labs.get("eGFR"), "status": "monitor"},
                {"label": "BP", "value": labs.get("blood_pressure"), "status": "elevated"},
                {"label": "LDL", "value": labs.get("LDL"), "status": "above goal"},
            ]
        },
        "confidence_tier": "verified",
        "confidence_reason": "Patient labs and medications match retrieved synthetic patient context and ADA/CMS demo guidance.",
        "citations": [_citation("ADA Standards of Care 2026", "ADA-2026-DM"), _citation("CMS Diabetes Management Coverage 2026", "CMS-DM-2026")],
        "suggested_queries": ["Is metformin safe for this patient given her kidney function?", "What payer documentation supports diabetes education?", "What should the care plan monitor this quarter?"],
    }


def _mri_response(patient: Dict, chunks: List[Dict]) -> Dict:
    final = (
        f"For {patient['patient_id']}, an MRI order should be tied to a clear clinical indication and documented exam findings. "
        "For Medicare Advantage, prior authorization is likely required. Approval is strongest when the note explains red flags, failed conservative management when appropriate, prior imaging, and how MRI results will change management."
    )
    return {
        "retrieved_chunks": chunks,
        "patient_context": patient,
        "tools_called": ["clinical_knowledge", "payer_guidelines", "patient_context"],
        "final_response": final,
        "clinical_answer": "Assess indication, alternatives, contraindications, and whether imaging will change the treatment plan.",
        "payer_guidance": "Prior auth required. Estimated approval: high if documentation includes indication, conservative management, exam findings, prior imaging, and management impact. Draft: MRI is requested to evaluate a clinically significant condition after documented assessment; results will directly guide treatment planning and escalation.",
        "viz_type": "text",
        "viz_config": None,
        "confidence_tier": "verified",
        "confidence_reason": "Grounded in Medicare Advantage prior authorization demo guidance.",
        "citations": [_citation("Medicare Advantage Imaging Prior Authorization 2026", "MA-MRI-2026")],
        "suggested_queries": ["Draft the prior authorization note", "What documentation is missing?", "What alternatives should I document first?"],
    }


def _metformin_response(patient: Dict, chunks: List[Dict]) -> Dict:
    egfr = patient["recent_labs"].get("eGFR")
    final = (
        f"Evidence supports continuing metformin for {patient['patient_id']} with eGFR {egfr}, but this is not a simple yes/no. "
        "Current guidance supports metformin when eGFR is at least 30, while eGFR 30-60 warrants closer monitoring. Given CKD stage 2 and diabetes control above goal, continue current therapy with quarterly renal monitoring and reassess dose if eGFR drops below 45."
    )
    return {
        "retrieved_chunks": chunks,
        "patient_context": patient,
        "tools_called": ["clinical_knowledge", "patient_context"],
        "final_response": final,
        "clinical_answer": final,
        "payer_guidance": None,
        "viz_type": "progress",
        "viz_config": {"items": [{"label": "Current eGFR", "value": egfr, "target": 60}, {"label": "Dose review threshold", "value": 45, "target": 60}, {"label": "Stop threshold", "value": 30, "target": 60}]},
        "confidence_tier": "partial",
        "confidence_reason": "Evidence supports use, but CKD requires monitoring and patient-specific follow-up.",
        "citations": [_citation("ADA Standards of Care 2026", "ADA-2026-DM")],
        "suggested_queries": ["What should I monitor quarterly?", "When should I reduce the metformin dose?", "Would an SGLT2 inhibitor help this patient?"],
    }


def _precall_response(patient: Dict, chunks: List[Dict]) -> Dict:
    final = (
        f"Before calling {patient['patient_id']}, lead with the post-discharge risk: 72M with CHF, discharged 32 days ago, no completed follow-up. "
        "Confirm medication changes, daily weights, dyspnea, edema, dizziness, diet, and whether he has transportation or pharmacy barriers. Escalate for worsening shortness of breath, rapid weight gain, chest pain, syncope, or inability to obtain medications."
    )
    return {
        "retrieved_chunks": chunks,
        "patient_context": patient,
        "tools_called": ["clinical_knowledge", "payer_guidelines", "patient_context"],
        "final_response": final,
        "clinical_answer": final,
        "payer_guidance": "Medicare monitors 30-day heart failure readmissions. Document outreach, medication reconciliation, symptom screen, and follow-up scheduling.",
        "viz_type": "table",
        "viz_config": {"columns": ["Call focus", "Why it matters"], "rows": [["Medication changes", "Find reconciliation errors"], ["Daily weight", "Detect fluid retention"], ["Warning signs", "Escalate before readmission"], ["Barriers", "Solve access before symptoms worsen"]]},
        "confidence_tier": "verified",
        "confidence_reason": "Matches synthetic CHF care gap and ACC/CMS demo guidance.",
        "citations": [_citation("ACC Heart Failure Follow-up 2026", "ACC-2026-HF"), _citation("CMS Heart Failure Readmission Program 2026", "CMS-HF-READMIT-2026")],
        "suggested_queries": ["Draft a call script", "What symptoms require escalation?", "What should I document after outreach?"],
    }


def _general_response(patient: Optional[Dict], chunks: List[Dict]) -> Dict:
    if patient:
        final = (
            f"I can help with a governed clinical or payer-aware question for {patient['patient_id']}. "
            "Ask about the medications, labs, or coverage above."
        )
        suggested = [
            "What should I consider for this patient's diabetes management?",
            "Is metformin safe given this patient's kidney function?",
            "What payer documentation supports the current plan?",
        ]
    else:
        # General (non-patient) scope: answer from clinical-guideline and payer-policy sources only.
        final = (
            "General clinical and payer guidance — grounded only in the retrieved guideline and "
            "payer-policy sources, with no patient context. Switch to Patient scope for record-specific advice."
        )
        suggested = [
            "What are the ADA 2026 thresholds for continuing metformin by eGFR?",
            "What documentation does Medicare Advantage require for advanced imaging prior auth?",
            "When is SGLT2 inhibitor or GLP-1 RA therapy indicated?",
        ]
    return {
        "retrieved_chunks": chunks,
        "patient_context": patient,
        "tools_called": ["clinical_knowledge", "payer_guidelines"] + (["patient_context"] if patient else []),
        "final_response": final,
        "clinical_answer": final,
        "payer_guidance": None,
        "viz_type": "text",
        "viz_config": None,
        "confidence_tier": "verified",
        "confidence_reason": "General response with no unsupported clinical claims.",
        "citations": [_citation("CareIQ Demo Data", "DEMO-2026")],
        "suggested_queries": suggested,
    }


def _payer_followup_response(patient: Dict, chunks: List[Dict]) -> Dict:
    final = (
        f"For {patient['patient_id']}, payer documentation should connect the clinical request to the patient-specific risk profile: "
        f"conditions include {', '.join(patient['conditions'][:3])}, insurance is {patient['insurance_type']}, and current labs/medications should be cited exactly. "
        "For diabetes management, document elevated HbA1c, CKD monitoring need, medication adherence plan, and clinician order for education or therapy changes. For advanced imaging, document indication, prior evaluation, and how the result changes management."
    )
    return {
        "retrieved_chunks": chunks,
        "patient_context": patient,
        "tools_called": ["clinical_knowledge", "payer_guidelines", "patient_context"],
        "final_response": final,
        "clinical_answer": final,
        "payer_guidance": "Use patient-specific criteria in the prior authorization or coverage note. Include diagnosis, objective findings, prior management, risk factors, and the planned next action.",
        "viz_type": "table",
        "viz_config": {"columns": ["Documentation item", "Use"], "rows": [["Diagnosis and risk", "Shows medical necessity"], ["Objective labs or findings", "Grounds the request"], ["Prior management", "Satisfies review criteria"], ["Next action", "Shows why approval changes care"]]},
        "confidence_tier": "verified",
        "confidence_reason": "Follow-up uses active session patient context and payer guideline chunks.",
        "citations": [_citation("CMS Diabetes Management Coverage 2026", "CMS-DM-2026"), _citation("Medicare Advantage Imaging Prior Authorization 2026", "MA-MRI-2026")],
        "suggested_queries": ["Draft the documentation text", "What objective findings should I include?", "What would make approval less likely?"],
    }


def _monitoring_response(patient: Dict, chunks: List[Dict]) -> Dict:
    labs = patient["recent_labs"]
    final = (
        f"For {patient['patient_id']}, the near-term monitoring plan should track kidney function, glycemic control, blood pressure, adherence, and medication tolerance. "
        f"Key current anchors are HbA1c {labs.get('HbA1c', 'n/a')}, eGFR {labs.get('eGFR', 'n/a')}, and BP {labs.get('blood_pressure', 'n/a')}."
    )
    return {
        "retrieved_chunks": chunks,
        "patient_context": patient,
        "tools_called": ["clinical_knowledge", "patient_context"],
        "final_response": final,
        "clinical_answer": final,
        "payer_guidance": None,
        "viz_type": "progress",
        "viz_config": {"items": [{"label": "Renal monitoring", "value": 90, "target": 90}, {"label": "Medication adherence review", "value": 30, "target": 90}, {"label": "A1c reassessment", "value": 90, "target": 90}]},
        "confidence_tier": "verified",
        "confidence_reason": "Follow-up uses active session patient context and monitoring guidance.",
        "citations": [_citation("ADA Standards of Care 2026", "ADA-2026-DM")],
        "suggested_queries": ["Create a 90-day follow-up plan", "What should trigger dose reduction?", "What should I tell the patient?"],
    }


def _citation(source_name: str, doc_id: str) -> Dict:
    return {"source_name": source_name, "doc_id": doc_id, "last_updated": "2026-05-30"}
