from __future__ import annotations

import json
import time
import uuid
from typing import Iterator, Optional, Tuple

from agent.ask_agent import build_ask_draft
from agent.audit_node import audit_node
from agent.confidence import score_response
from agent.faithfulness import apply_grounding
from agent.guardrails import apply_output, screen_input
from agent.supervisor import classify
from agent.surface_agent import run_surface
from agent.tools import run_tool_phase
from data.schemas import AgentResponse, QueryRequest
from hipaa.phi_detector import PhiResult, detector
from services.llm import llm_service
from services.memory import clear_memory, contextualize_query, get_memory, remember_turn, resolve_patient_id


def _prepare(request: QueryRequest) -> Tuple[PhiResult, str, Optional[str], str]:
    """Shared front-half: PHI mask, intent, patient-switch reset, memory, context."""
    phi = detector.mask(request.query)
    intent, extracted_patient_id = classify(phi.text, request.mode)

    # If the user switches to a different patient, drop the prior patient's
    # conversation context so it cannot leak into the new patient's answer.
    explicit_patient_id = request.patient_id or extracted_patient_id
    previous_patient_id = get_memory(request.session_id).active_patient_id
    if explicit_patient_id and previous_patient_id and explicit_patient_id != previous_patient_id:
        clear_memory(request.session_id)

    patient_id = resolve_patient_id(request.session_id, explicit_patient_id)
    remember_turn(request.session_id, "user", phi.text, patient_id=patient_id)
    contextual_query = contextualize_query(request.session_id, phi.text)
    return phi, intent, patient_id, contextual_query


def _finalize(
    request: QueryRequest,
    phi: PhiResult,
    intent: str,
    patient_id: Optional[str],
    payload: dict,
    started: float,
) -> AgentResponse:
    """Shared back-half: grounding check, confidence scoring, output guardrails, audit, memory, response."""
    payload = apply_grounding(payload, request.user_role)
    payload = score_response(payload)
    payload = apply_output(payload, request.user_role)
    response_time_ms = int((time.perf_counter() - started) * 1000)
    query_id = str(uuid.uuid4())
    response_mode = "surface" if intent == "surface" else "ask"
    state = {
        "query_id": query_id,
        "query": phi.text,
        "user_id": request.user_id,
        "user_role": request.user_role,
        "patient_id": patient_id,
        "mode": response_mode,
        "session_id": request.session_id,
        "retrieved_chunks": payload.get("retrieved_chunks", []),
        "patient_context": payload.get("patient_context"),
        "tools_called": payload.get("tools_called", []),
        "clinical_answer": payload.get("clinical_answer"),
        "payer_guidance": payload.get("payer_guidance"),
        "care_gaps": payload.get("care_gaps"),
        "insights": payload.get("insights", []),
        "viz_type": payload.get("viz_type", "text"),
        "viz_config": payload.get("viz_config"),
        "confidence_tier": payload.get("confidence_tier", "verified"),
        "confidence_reason": payload.get("confidence_reason", ""),
        "citations": payload.get("citations", []),
        "phi_detected": phi.detected,
        "final_response": payload["final_response"],
        "suggested_queries": payload.get("suggested_queries", []),
        "action_required": payload.get("action_required", False),
        "pending_action": payload.get("pending_action"),
        "safety_notice": payload.get("safety_notice"),
        "guardrails_applied": payload.get("guardrails_applied", []),
        "blocked": payload.get("blocked", False),
        "source_passages": payload.get("source_passages", []),
        "calculations": payload.get("calculations", []),
        "grounding_score": payload.get("grounding_score"),
        "unsupported_claims": payload.get("unsupported_claims", []),
    }
    audit_node(state, response_time_ms)
    memory = remember_turn(request.session_id, "assistant", state["final_response"], patient_id=patient_id, query_id=query_id)
    return AgentResponse(
        query_id=query_id,
        mode=response_mode,
        final_response=state["final_response"],
        clinical_answer=state["clinical_answer"],
        payer_guidance=state["payer_guidance"],
        care_gaps=state["care_gaps"],
        insights=state["insights"],
        viz_type=state["viz_type"],
        viz_config=state["viz_config"],
        confidence_tier=state["confidence_tier"],
        confidence_reason=state["confidence_reason"],
        citations=state["citations"],
        suggested_queries=state["suggested_queries"],
        action_required=state["action_required"],
        pending_action=state["pending_action"],
        tools_called=state["tools_called"],
        phi_detected=state["phi_detected"],
        response_time_ms=response_time_ms,
        safety_notice=state["safety_notice"],
        guardrails_applied=state["guardrails_applied"],
        blocked=state["blocked"],
        source_passages=state["source_passages"],
        calculations=state["calculations"],
        grounding_score=state["grounding_score"],
        unsupported_claims=state["unsupported_claims"],
        memory=memory,
    )


def run_graph(request: QueryRequest) -> AgentResponse:
    started = time.perf_counter()
    phi, intent, patient_id, contextual_query = _prepare(request)

    blocked = screen_input(phi.text, request.user_role)
    if blocked is not None:
        payload = blocked
    elif intent == "surface":
        payload = run_surface(request.user_role)
    else:
        payload = build_ask_draft(phi.text, request.user_role, patient_id, retrieval_query=contextual_query)
        payload["calculations"] = run_tool_phase(phi.text, payload.get("patient_context"), request.user_role)
        payload = llm_service.generate_clinical_answer(
            phi.text, payload.get("retrieved_chunks", []), payload, user_role=request.user_role
        )
    return _finalize(request, phi, intent, patient_id, payload, started)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def run_graph_stream(request: QueryRequest) -> Iterator[str]:
    """SSE generator: streams `delta` events with token text, then a single `done` event
    carrying the full structured AgentResponse (citations, viz, confidence, guardrails, memory)."""
    started = time.perf_counter()
    phi, intent, patient_id, contextual_query = _prepare(request)

    blocked = screen_input(phi.text, request.user_role)
    if blocked is not None:
        payload, stream_tokens = blocked, False
    elif intent == "surface":
        payload, stream_tokens = run_surface(request.user_role), False
    else:
        # Build the deterministic draft (retrieval + viz + citations) without the LLM,
        # run the agentic calculator phase, then stream the LLM rewrite over it.
        payload = build_ask_draft(phi.text, request.user_role, patient_id, retrieval_query=contextual_query)
        payload["calculations"] = run_tool_phase(phi.text, payload.get("patient_context"), request.user_role)
        stream_tokens = True

    if stream_tokens:
        accumulated = ""
        for delta in llm_service.stream_clinical_answer(
            phi.text, payload.get("retrieved_chunks", []), payload, request.user_role
        ):
            if not delta:
                continue
            accumulated += delta
            yield _sse("delta", {"text": delta})
        if accumulated:
            payload["final_response"] = accumulated
            payload["clinical_answer"] = accumulated
            payload["generation_provider"] = "anthropic" if llm_service.available else "deterministic_fallback"
    else:
        # Governance refusals and Surface data are deterministic — emit as a single delta
        # so the client renders identically to the streamed path.
        yield _sse("delta", {"text": payload.get("final_response", "")})

    response = _finalize(request, phi, intent, patient_id, payload, started)
    yield _sse("done", response.model_dump(mode="json"))
