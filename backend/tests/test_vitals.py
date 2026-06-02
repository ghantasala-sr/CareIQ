from agent.viz_agent import build_visualization, wants_visualization
from services.vitals import build_vital_chart

_PATIENT = {
    "patient_id": "PT-001",
    "recent_labs": {"HbA1c": 8.2, "eGFR": 58, "blood_pressure": "148/92", "LDL": 112},
}


def test_intent_detection():
    assert wants_visualization("show me her HbA1c trend over time")
    assert wants_visualization("plot the blood pressure")
    assert not wants_visualization("is metformin safe for this patient?")


def test_hba1c_chart_spec_complete():
    chart = build_vital_chart(_PATIENT, "HbA1c")
    assert chart["unit"] == "%"
    assert chart["series"][0]["target"] == 7.0
    assert chart["reference"]["low"] == 4.0 and chart["reference"]["high"] == 5.7
    points = chart["series"][0]["points"]
    assert len(points) == 6
    # Latest point equals the current recorded value.
    assert points[-1]["value"] == 8.2
    # Every point has date + value + ok flag.
    assert all({"date", "value", "ok"} <= set(p) for p in points)


def test_blood_pressure_two_series():
    chart = build_vital_chart(_PATIENT, "blood_pressure")
    names = [s["name"] for s in chart["series"]]
    assert names == ["Systolic", "Diastolic"]
    assert chart["series"][0]["points"][-1]["value"] == 148


def test_deterministic_history():
    a = build_vital_chart(_PATIENT, "HbA1c")["series"][0]["points"]
    b = build_vital_chart(_PATIENT, "HbA1c")["series"][0]["points"]
    assert a == b  # seeded by patient+vital


def test_select_all_vitals():
    charts = build_visualization(_PATIENT, "show me all her vitals over time")
    assert len(charts) == 4  # HbA1c, eGFR, blood_pressure, LDL
