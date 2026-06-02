"""Citation-faithfulness check.

After generation we know which answer spans the Citations API actually grounded
(each response text block carries citations or not). This module flags clinical
claims — specific numbers/doses/thresholds/safety statements — that sit in an
*uncited* span, computes a grounding score, and downgrades confidence when the
answer makes unsupported clinical assertions. Deterministic; no extra LLM call.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

# A sentence is treated as a hard clinical claim (one that must be sourced) if it
# states a number+unit, a dose, a named lab threshold, or a safety/interaction fact.
# Narrative/synthesis sentences are intentionally NOT flagged to avoid noise.
_CLAIM_PATTERNS = [
    r"\b\d+(?:\.\d+)?\s?(?:mg|mcg|g|ml|ml/min|mmhg|mg/dl|mmol(?:/l)?|%|units?)\b",
    r"\b(?:egfr|hba1c|ldl|hdl|creatinine|crcl|inr|potassium|bnp|alt|blood pressure|bp)\b[^.]*?\b\d",
    r"\b\d+(?:\.\d+)?\s?(?:once|twice|daily|bid|tid|qid|weekly)\b",
    r"\b(?:contraindicat\w*|black box|hold the|discontinue|do not (?:use|give|start)|avoid in|drug interaction|interacts? with)\b",
    r"[<>≥≤]\s?\d",
]
_CLAIM_RE = re.compile("|".join(_CLAIM_PATTERNS), re.IGNORECASE)

GROUNDING_MIN = 0.5  # below this (with ≥2 unsupported claims) we downgrade confidence
MAX_FLAGGED = 4


def _split_sentences(text: str) -> List[str]:
    # Split on sentence boundaries and bullet/newline breaks; keep it simple.
    parts = re.split(r"(?<=[.!?])\s+|\n+|•|•", text)
    return [p.strip(" -*\t") for p in parts if p and p.strip(" -*\t")]


def _is_claim(sentence: str) -> bool:
    return bool(_CLAIM_RE.search(sentence))


def _numbers(text: str) -> set:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def assess(segments: List[Dict], source_text: str = "") -> Optional[Dict]:
    """segments: [{"text": str, "cited": bool}]. A clinical claim counts as grounded if the
    model cited its span OR the specific values it asserts actually appear in the retrieved
    sources (so restating the patient's own labs / a source fact isn't flagged). Only claims
    whose facts are absent from every source are treated as unsupported. Returns None when
    the answer makes no hard clinical claims."""
    source_numbers = _numbers(source_text)
    supported = 0
    total = 0
    flagged: List[str] = []
    for segment in segments or []:
        cited = bool(segment.get("cited"))
        for sentence in _split_sentences(segment.get("text", "")):
            if not _is_claim(sentence):
                continue
            total += 1
            claim_numbers = _numbers(sentence)
            # Grounded if the span was cited, or every number it asserts is present in a source.
            content_backed = bool(claim_numbers) and claim_numbers <= source_numbers
            if cited or content_backed:
                supported += 1
            elif len(flagged) < MAX_FLAGGED:
                flagged.append(sentence[:200])
    if total == 0:
        return None
    return {
        "grounding_score": round(supported / total, 2),
        "supported": supported,
        "total": total,
        "unsupported_claims": flagged,
    }


def apply_grounding(payload: Dict, user_role: str) -> Dict:
    """Compute grounding from payload['answer_segments'] and, when weak, downgrade
    confidence and record the 'grounding_gating' guardrail. No-op without segments."""
    segments = payload.get("answer_segments")
    if not segments:
        return payload

    # Build the source corpus the answer was generated from: retrieved chunks + tool results.
    source_parts: List[str] = []
    for chunk in payload.get("retrieved_chunks", []):
        source_parts.append(str(chunk.get("content", "")))
    for calc in payload.get("calculations", []):
        source_parts.append(f"{calc.get('result', '')} {calc.get('detail') or ''}")
    # Chart/viz data (e.g., vitals trend points) is also a legitimate source for narration.
    if payload.get("viz_config"):
        source_parts.append(str(payload["viz_config"]))
    source_text = " ".join(source_parts)

    result = assess(segments, source_text)
    if result is None:
        return payload

    payload["grounding_score"] = result["grounding_score"]
    payload["unsupported_claims"] = result["unsupported_claims"]

    weak = result["grounding_score"] < GROUNDING_MIN and len(result["unsupported_claims"]) >= 2
    if weak:
        if payload.get("confidence_tier") == "verified":
            payload["confidence_tier"] = "partial"
        n = len(result["unsupported_claims"])
        payload["confidence_reason"] = (
            f"Downgraded by grounding check: {n} clinical claim(s) not supported by any retrieved source. "
            + (payload.get("confidence_reason") or "")
        ).strip()
        applied = list(payload.get("guardrails_applied", []))
        applied.append("grounding_gating")
        payload["guardrails_applied"] = applied
    return payload
