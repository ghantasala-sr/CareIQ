"""Visualization agent: detects when the clinician wants to *see* a patient's vitals/labs
as a trend, selects the relevant vital(s) from the question, and produces complete chart
specs (rendered by the frontend as proper graphs with axes, normal band, target line, and
colored points). The LLM still narrates the trend over the same data."""
from __future__ import annotations

from typing import Dict, List

from services.vitals import build_charts, match_vitals

_VIZ_TRIGGERS = (
    "trend", "graph", "chart", "plot", "visuali", "over time", "history",
    "track", "show me her", "show me his", "show the", "trajectory",
)


def wants_visualization(query: str) -> bool:
    lower = query.lower()
    return any(trigger in lower for trigger in _VIZ_TRIGGERS)


def build_visualization(patient: Dict, query: str) -> List[Dict]:
    """Return chart specs for the vital(s) the query refers to (or the whole panel)."""
    vitals = match_vitals(query, patient)
    return build_charts(patient, vitals)
