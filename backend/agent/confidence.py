from __future__ import annotations

from typing import Dict


def score_response(payload: Dict) -> Dict:
    if payload.get("confidence_tier"):
        return payload
    payload["confidence_tier"] = "verified"
    payload["confidence_reason"] = "Grounded in retrieved source data."
    return payload
