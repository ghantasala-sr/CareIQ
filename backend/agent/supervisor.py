from __future__ import annotations

import re
from typing import Optional, Tuple


def classify(query: str, mode: str) -> Tuple[str, Optional[str]]:
    patient_match = re.search(r"\bPT[-\s]?(\d{3})\b|\bpatient\s+(\d{3})\b", query, re.IGNORECASE)
    patient_id = None
    if patient_match:
        patient_id = f"PT-{patient_match.group(1) or patient_match.group(2)}"

    lower = query.lower()
    if mode == "surface" or "dashboard" in lower or "care gap" in lower or "surface" in lower:
        return ("dashboard" if "dashboard" in lower else "surface", patient_id)
    return "ask", patient_id
