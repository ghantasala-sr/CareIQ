"""Deterministic clinical calculators + a small drug-interaction check, exposed to Claude
as tools so scores are computed (never hallucinated). Each calculator returns
{"result": <human-readable str>, "detail": <optional str>}.
"""
from __future__ import annotations

from typing import Dict, List


def ckd_epi_egfr(creatinine_mg_dl: float, age: int, sex: str) -> Dict:
    """CKD-EPI 2021 (race-free) creatinine eGFR."""
    female = str(sex).upper().startswith("F")
    k = 0.7 if female else 0.9
    a = -0.241 if female else -0.302
    scr = float(creatinine_mg_dl)
    egfr = (
        142
        * min(scr / k, 1) ** a
        * max(scr / k, 1) ** -1.200
        * (0.9938 ** int(age))
        * (1.012 if female else 1.0)
    )
    egfr = round(egfr)
    stage = (
        "G1 (≥90, normal)" if egfr >= 90 else
        "G2 (60-89, mildly decreased)" if egfr >= 60 else
        "G3a (45-59)" if egfr >= 45 else
        "G3b (30-44)" if egfr >= 30 else
        "G4 (15-29, severe)" if egfr >= 15 else
        "G5 (<15, kidney failure)"
    )
    return {"result": f"eGFR {egfr} mL/min/1.73m² · CKD stage {stage}", "detail": "CKD-EPI 2021 creatinine equation (race-free)."}


def cockcroft_gault_crcl(age: int, weight_kg: float, creatinine_mg_dl: float, sex: str) -> Dict:
    """Cockcroft-Gault creatinine clearance (used for renal drug dosing)."""
    female = str(sex).upper().startswith("F")
    crcl = ((140 - int(age)) * float(weight_kg)) / (72 * float(creatinine_mg_dl))
    if female:
        crcl *= 0.85
    return {"result": f"CrCl {round(crcl)} mL/min", "detail": "Cockcroft-Gault; use for renal dose adjustment."}


def cha2ds2_vasc(
    age: int,
    sex: str,
    chf: bool = False,
    hypertension: bool = False,
    diabetes: bool = False,
    stroke_tia: bool = False,
    vascular_disease: bool = False,
) -> Dict:
    """CHA₂DS₂-VASc stroke risk score for atrial fibrillation."""
    age = int(age)
    score = 0
    score += 2 if age >= 75 else 1 if age >= 65 else 0
    score += 1 if str(sex).upper().startswith("F") else 0
    score += sum(1 for flag in (chf, hypertension, diabetes, vascular_disease) if flag)
    score += 2 if stroke_tia else 0
    risk = "low" if score == 0 else "low-moderate" if score == 1 else "high"
    return {"result": f"CHA₂DS₂-VASc {score} ({risk} stroke risk)", "detail": "Score ≥2 generally warrants anticoagulation consideration."}


def bmi(weight_kg: float, height_cm: float) -> Dict:
    value = float(weight_kg) / (float(height_cm) / 100) ** 2
    value = round(value, 1)
    category = (
        "underweight" if value < 18.5 else
        "normal" if value < 25 else
        "overweight" if value < 30 else
        "obese"
    )
    return {"result": f"BMI {value} kg/m² ({category})", "detail": None}


_INTERACTIONS = [
    ({"metformin", "iodinated_contrast"}, "Hold metformin around iodinated contrast (lactic acidosis / contrast-induced AKI risk)."),
    ({"metformin", "contrast"}, "Hold metformin around iodinated contrast (lactic acidosis / contrast-induced AKI risk)."),
    ({"lisinopril", "spironolactone"}, "ACE inhibitor + potassium-sparing diuretic → hyperkalemia risk; monitor K⁺ and renal function."),
    ({"lisinopril", "potassium"}, "ACE inhibitor + potassium supplement → hyperkalemia risk."),
    ({"warfarin", "nsaid"}, "Warfarin + NSAID → major bleeding risk."),
    ({"warfarin", "ibuprofen"}, "Warfarin + NSAID → major bleeding risk."),
    ({"amlodipine", "simvastatin"}, "Amlodipine limits simvastatin to ≤20 mg/day (myopathy risk)."),
    ({"lisinopril", "nsaid"}, "ACE inhibitor + NSAID → reduced renal perfusion / AKI and blunted BP control."),
]


def drug_interaction_check(medications: List[str]) -> Dict:
    meds = {str(m).strip().lower().replace(" ", "_") for m in medications}
    hits = [note for pair, note in _INTERACTIONS if pair <= meds]
    if not hits:
        return {"result": f"No significant interactions flagged among: {', '.join(sorted(meds))}.", "detail": None}
    return {"result": f"{len(hits)} potential interaction(s) flagged.", "detail": " ".join(hits)}


_DISPATCH = {
    "ckd_epi_egfr": ckd_epi_egfr,
    "cockcroft_gault_crcl": cockcroft_gault_crcl,
    "cha2ds2_vasc": cha2ds2_vasc,
    "bmi": bmi,
    "drug_interaction_check": drug_interaction_check,
}


def dispatch(name: str, tool_input: Dict) -> Dict:
    fn = _DISPATCH.get(name)
    if fn is None:
        return {"result": f"Unknown calculator: {name}", "detail": None}
    try:
        return fn(**dict(tool_input))
    except Exception as exc:
        return {"result": f"Could not compute {name}: {exc}", "detail": None}


# Anthropic tool specifications (the model decides which to call).
TOOL_SPECS = [
    {
        "name": "ckd_epi_egfr",
        "description": "Estimate kidney function (eGFR, CKD-EPI 2021) from serum creatinine, age, and sex. Call when the question involves kidney function, CKD staging, or renal-adjusted dosing.",
        "input_schema": {
            "type": "object",
            "properties": {
                "creatinine_mg_dl": {"type": "number", "description": "Serum creatinine in mg/dL"},
                "age": {"type": "integer"},
                "sex": {"type": "string", "enum": ["M", "F"]},
            },
            "required": ["creatinine_mg_dl", "age", "sex"],
        },
    },
    {
        "name": "cockcroft_gault_crcl",
        "description": "Estimate creatinine clearance (Cockcroft-Gault) for renal drug dosing. Call when dosing a renally-cleared medication.",
        "input_schema": {
            "type": "object",
            "properties": {
                "age": {"type": "integer"},
                "weight_kg": {"type": "number"},
                "creatinine_mg_dl": {"type": "number"},
                "sex": {"type": "string", "enum": ["M", "F"]},
            },
            "required": ["age", "weight_kg", "creatinine_mg_dl", "sex"],
        },
    },
    {
        "name": "cha2ds2_vasc",
        "description": "Compute CHA₂DS₂-VASc stroke-risk score for atrial fibrillation / anticoagulation decisions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "age": {"type": "integer"},
                "sex": {"type": "string", "enum": ["M", "F"]},
                "chf": {"type": "boolean"},
                "hypertension": {"type": "boolean"},
                "diabetes": {"type": "boolean"},
                "stroke_tia": {"type": "boolean"},
                "vascular_disease": {"type": "boolean"},
            },
            "required": ["age", "sex"],
        },
    },
    {
        "name": "bmi",
        "description": "Compute body mass index from weight (kg) and height (cm).",
        "input_schema": {
            "type": "object",
            "properties": {
                "weight_kg": {"type": "number"},
                "height_cm": {"type": "number"},
            },
            "required": ["weight_kg", "height_cm"],
        },
    },
    {
        "name": "drug_interaction_check",
        "description": "Check a list of medication names for known drug-drug or drug-procedure interactions. Call when the question involves medication safety, adding a drug, or a procedure like contrast imaging.",
        "input_schema": {
            "type": "object",
            "properties": {
                "medications": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["medications"],
        },
    },
]
