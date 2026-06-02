from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from data.schemas import CareGap, Patient


DATA_DIR = Path(__file__).resolve().parent / "synthetic"
PRIORITY_ORDER = {"critical": 0, "urgent": 1, "routine": 2}


@lru_cache
def patients() -> List[Patient]:
    return [Patient.model_validate(item) for item in _read_json("patients.json")]


@lru_cache
def patient_map() -> Dict[str, Patient]:
    return {patient.patient_id: patient for patient in patients()}


@lru_cache
def care_gaps() -> List[CareGap]:
    base = [CareGap.model_validate(item) for item in _read_json("care_gaps.json")]
    generated = list(base)
    gap_types = [
        ("medication_gap", 20),
        ("missed_followup_post_discharge", 12),
        ("abnormal_labs_no_followup", 8),
        ("overdue_annual_wellness", 7),
    ]
    existing_counts = {gap_type: sum(1 for gap in base if gap.gap_type == gap_type) for gap_type, _ in gap_types}
    idx = len(base) + 1
    patients_cycle = patients()
    for gap_type, target in gap_types:
        for _ in range(max(0, target - existing_counts[gap_type])):
            patient = patients_cycle[(idx - 1) % len(patients_cycle)]
            days = 90 + (idx * 7) % 80 if gap_type == "medication_gap" else 30 + (idx * 5) % 120
            priority = "critical" if idx in {11, 17, 23, 31, 39} or days > 120 else "urgent" if days >= 90 or patient.risk_score in {"high", "critical"} else "routine"
            risk = "critical" if priority == "critical" else patient.risk_score
            generated.append(
                CareGap(
                    gap_id=f"GAP-{idx:03d}",
                    patient_id=patient.patient_id,
                    patient_age=patient.age,
                    conditions=patient.conditions[:2],
                    gap_type=gap_type,
                    medication=patient.current_medications[0].name if gap_type == "medication_gap" and patient.current_medications else None,
                    days_since_last_fill=days if gap_type == "medication_gap" else None,
                    days_since_discharge=days if gap_type == "missed_followup_post_discharge" else None,
                    lab_flagged="HbA1c elevated / renal monitoring due" if gap_type == "abnormal_labs_no_followup" else None,
                    days_overdue=days,
                    risk_score=risk,
                    assigned_coordinator=["Sarah M.", "Mina K.", "Luis R."][idx % 3],
                    priority=priority,
                    suggested_action=_suggested_action(gap_type),
                )
            )
            idx += 1
    normalized = sorted(generated[:47], key=lambda gap: (gap.gap_id != "GAP-002", -gap.days_overdue, gap.patient_id))
    for index, gap in enumerate(normalized):
        if index < 8:
            gap.priority = "critical"
            gap.risk_score = "critical"
        elif index < 27:
            gap.priority = "urgent"
            if gap.risk_score == "low":
                gap.risk_score = "medium"
        else:
            gap.priority = "routine"
            if gap.risk_score == "critical":
                gap.risk_score = "medium"
    return sorted(normalized, key=lambda gap: (gap.gap_id != "GAP-002", PRIORITY_ORDER[gap.priority], -gap.days_overdue, gap.patient_id))


@lru_cache
def clinical_guidelines() -> List[Dict[str, Any]]:
    return _read_json("clinical_guidelines.json")


@lru_cache
def payer_guidelines() -> List[Dict[str, Any]]:
    return _read_json("payer_guidelines.json")


def get_patient(patient_id: Optional[str]) -> Optional[Patient]:
    if not patient_id:
        return None
    return patient_map().get(patient_id.upper())


def _read_json(name: str) -> List[Dict[str, Any]]:
    with (DATA_DIR / name).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _suggested_action(gap_type: str) -> str:
    return {
        "medication_gap": "Call patient - refill adherence check",
        "missed_followup_post_discharge": "Call patient - post-discharge follow-up and escalation screen",
        "abnormal_labs_no_followup": "Route to clinician - abnormal lab requires follow-up plan",
        "overdue_annual_wellness": "Schedule annual wellness visit",
    }[gap_type]
