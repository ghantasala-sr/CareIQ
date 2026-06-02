"""Vitals/lab trend data for the visualization agent.

Synthetic patients only carry a single current value per lab, so we deterministically
generate a plausible historical series (seeded by patient + vital, so it's stable across
runs) and pair it with clinical reference ranges and targets. build_vital_chart() returns
a complete chart spec — title, unit, axis label, normal band, target line, colored points,
trend, and interpretation — that the frontend renders as a proper graph.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

# direction: lower_better | higher_better | in_range
REFERENCE: Dict[str, Dict] = {
    "HbA1c": {"unit": "%", "label": "HbA1c (%)", "normal": (4.0, 5.7), "target": 7.0,
              "target_label": "Diabetes goal <7%", "direction": "lower_better", "decimals": 1, "floor": 4.5, "ceil": 14.0},
    "eGFR": {"unit": "mL/min/1.73m²", "label": "eGFR", "normal": (90, 120), "target": 60,
             "target_label": "CKD threshold ≥60", "direction": "higher_better", "decimals": 0, "floor": 10, "ceil": 120},
    "LDL": {"unit": "mg/dL", "label": "LDL-C", "normal": (0, 100), "target": 100,
            "target_label": "Goal <100", "direction": "lower_better", "decimals": 0, "floor": 40, "ceil": 220},
    "blood_pressure": {"unit": "mmHg", "label": "Blood pressure", "direction": "lower_better", "decimals": 0},
    "potassium": {"unit": "mmol/L", "label": "Potassium", "normal": (3.5, 5.0), "target": None,
                  "target_label": "Normal 3.5–5.0", "direction": "in_range", "decimals": 1, "floor": 2.8, "ceil": 6.5},
    "BNP": {"unit": "pg/mL", "label": "BNP", "normal": (0, 100), "target": 100,
            "target_label": "Goal <100", "direction": "lower_better", "decimals": 0, "floor": 20, "ceil": 1200},
    "ALT": {"unit": "U/L", "label": "ALT", "normal": (7, 56), "target": None,
            "target_label": "Normal 7–56", "direction": "in_range", "decimals": 0, "floor": 5, "ceil": 200},
    "INR": {"unit": "", "label": "INR", "normal": (2.0, 3.0), "target": None,
            "target_label": "Therapeutic 2.0–3.0", "direction": "in_range", "decimals": 1, "floor": 0.9, "ceil": 5.0},
    "oxygen_saturation": {"unit": "%", "label": "SpO₂", "normal": (95, 100), "target": 95,
                          "target_label": "Goal ≥95%", "direction": "higher_better", "decimals": 0, "floor": 80, "ceil": 100},
    "BMI": {"unit": "kg/m²", "label": "BMI", "normal": (18.5, 25.0), "target": None,
            "target_label": "Normal 18.5–25", "direction": "in_range", "decimals": 1, "floor": 16, "ceil": 50},
    "vitamin_D": {"unit": "ng/mL", "label": "Vitamin D", "normal": (30, 100), "target": 30,
                  "target_label": "Sufficient ≥30", "direction": "higher_better", "decimals": 1, "floor": 8, "ceil": 80},
}

SYNONYMS = {
    "hba1c": "HbA1c", "a1c": "HbA1c", "hemoglobin a1c": "HbA1c", "glucose control": "HbA1c",
    "egfr": "eGFR", "kidney": "eGFR", "renal function": "eGFR", "gfr": "eGFR",
    "ldl": "LDL", "cholesterol": "LDL", "lipid": "LDL",
    "blood pressure": "blood_pressure", "bp": "blood_pressure", "hypertension": "blood_pressure",
    "potassium": "potassium", "bnp": "BNP", "alt": "ALT", "liver": "ALT",
    "inr": "INR", "oxygen": "oxygen_saturation", "spo2": "oxygen_saturation", "o2 sat": "oxygen_saturation",
    "bmi": "BMI", "weight": "BMI", "vitamin d": "vitamin_D",
}

_POINTS = 6
_STEP_DAYS = 90


def _round(value: float, decimals: int) -> float:
    return round(value, decimals) if decimals else int(round(value))


def _clamp(value: float, ref: Dict) -> float:
    return max(ref.get("floor", -1e9), min(ref.get("ceil", 1e9), value))


def _series_points(patient_id: str, vital: str, current: float, ref: Dict) -> List[Dict]:
    """Generate a seeded historical series ending at the current value. Earlier points drift
    toward the 'worse' side so the chart shows a managed-patient trend toward today."""
    rnd = random.Random(f"{patient_id}:{vital}")
    decimals = ref["decimals"]
    direction = ref["direction"]
    values = [current]
    value = current
    for _ in range(_POINTS - 1):
        magnitude = abs(current) * rnd.uniform(0.04, 0.11) + (0.1 if decimals else 1)
        if direction == "lower_better":
            value = value + magnitude            # earlier = higher (improving toward now)
        elif direction == "higher_better":
            value = value - magnitude            # earlier = lower
        else:
            value = value + rnd.choice([-1, 1]) * magnitude  # in_range: wobble
        values.append(_clamp(_round(value, decimals), ref))
    values = values[::-1]  # oldest first

    anchor = date.today()
    points = []
    for i, val in enumerate(values):
        when = anchor - timedelta(days=_STEP_DAYS * (len(values) - 1 - i))
        points.append({"date": when.strftime("%Y-%m"), "value": val, "ok": _in_target(val, ref)})
    return points


def _in_target(value: float, ref: Dict) -> bool:
    direction = ref["direction"]
    if direction == "lower_better":
        return value <= ref["target"]
    if direction == "higher_better":
        return value >= ref["target"]
    low, high = ref["normal"]
    return low <= value <= high


def _trend(points: List[Dict], direction: str) -> str:
    if len(points) < 2:
        return "stable"
    delta = points[-1]["value"] - points[0]["value"]
    if abs(delta) < 1e-9:
        return "stable"
    if direction == "lower_better":
        return "improving" if delta < 0 else "worsening"
    if direction == "higher_better":
        return "improving" if delta > 0 else "worsening"
    return "stable"


def available_vitals(patient: Dict) -> List[str]:
    labs = patient.get("recent_labs", {})
    return [key for key in REFERENCE if key in labs]


def match_vitals(query: str, patient: Dict) -> List[str]:
    present = available_vitals(patient)
    lower = query.lower()
    if any(term in lower for term in ("all vitals", "all labs", "every vital", "all her", "all his")):
        return present
    matched = []
    for phrase, vital in SYNONYMS.items():
        if phrase in lower and vital in present and vital not in matched:
            matched.append(vital)
    # Bare "vitals"/"labs" with no specific vital → show the whole panel.
    if not matched and any(term in lower for term in ("vitals", "labs", "trends")):
        return present
    return matched


def build_vital_chart(patient: Dict, vital: str) -> Optional[Dict]:
    ref = REFERENCE.get(vital)
    labs = patient.get("recent_labs", {})
    if not ref or vital not in labs:
        return None
    patient_id = patient.get("patient_id", "PT")

    if vital == "blood_pressure":
        return _bp_chart(patient_id, str(labs[vital]))

    try:
        current = float(labs[vital])
    except (TypeError, ValueError):
        return None
    points = _series_points(patient_id, vital, current, ref)
    series = [{
        "name": vital,
        "color": "#2563eb",
        "target": ref.get("target"),
        "target_label": ref.get("target_label"),
        "points": points,
    }]
    low, high = ref.get("normal", (None, None))
    trend = _trend(points, ref["direction"])
    interpretation = (
        f"{points[0]['value']}{ref['unit']} → {points[-1]['value']}{ref['unit']} over "
        f"~{(_POINTS - 1) * _STEP_DAYS // 30} months ({trend}); "
        f"latest is {'within' if _in_target(current, ref) else 'outside'} the {ref.get('target_label', 'normal range')}."
    )
    return {
        "title": f"{ref['label']} trend",
        "unit": ref["unit"],
        "y_label": ref["label"],
        "reference": {"low": low, "high": high, "label": "normal range"} if low is not None else None,
        "series": series,
        "latest": current,
        "trend": trend,
        "interpretation": interpretation,
    }


def _bp_chart(patient_id: str, bp_value: str) -> Optional[Dict]:
    try:
        systolic, diastolic = (float(x) for x in bp_value.split("/")[:2])
    except (ValueError, IndexError):
        return None
    sys_ref = {"direction": "lower_better", "target": 130, "decimals": 0, "floor": 95, "ceil": 200}
    dia_ref = {"direction": "lower_better", "target": 80, "decimals": 0, "floor": 55, "ceil": 120}
    sys_points = _series_points(patient_id, "bp_sys", systolic, sys_ref)
    dia_points = _series_points(patient_id, "bp_dia", diastolic, dia_ref)
    trend = _trend(sys_points, "lower_better")
    return {
        "title": "Blood pressure trend",
        "unit": "mmHg",
        "y_label": "Blood pressure (mmHg)",
        "reference": None,
        "series": [
            {"name": "Systolic", "color": "#dc2626", "target": 130, "target_label": "Systolic goal <130", "points": sys_points},
            {"name": "Diastolic", "color": "#2563eb", "target": 80, "target_label": "Diastolic goal <80", "points": dia_points},
        ],
        "latest": f"{int(systolic)}/{int(diastolic)}",
        "trend": trend,
        "interpretation": (
            f"Systolic {sys_points[0]['value']}→{sys_points[-1]['value']} mmHg ({trend}); "
            f"latest {int(systolic)}/{int(diastolic)} vs goal <130/80."
        ),
    }


def build_charts(patient: Dict, vitals: List[str]) -> List[Dict]:
    charts = [build_vital_chart(patient, v) for v in vitals]
    return [c for c in charts if c]
