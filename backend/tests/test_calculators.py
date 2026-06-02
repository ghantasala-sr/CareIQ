from services.calculators import (
    bmi,
    cha2ds2_vasc,
    ckd_epi_egfr,
    dispatch,
    drug_interaction_check,
)


def test_egfr_monotonic_and_labeled():
    low_cr = ckd_epi_egfr(creatinine_mg_dl=0.8, age=60, sex="F")["result"]
    high_cr = ckd_epi_egfr(creatinine_mg_dl=2.0, age=60, sex="F")["result"]
    assert "eGFR" in low_cr and "CKD stage" in low_cr
    # Higher creatinine -> lower eGFR
    egfr_low = int(low_cr.split()[1])
    egfr_high = int(high_cr.split()[1])
    assert egfr_high < egfr_low


def test_cha2ds2_vasc_known_value():
    # 67F with hypertension + diabetes -> age(1) + female(1) + htn(1) + dm(1) = 4
    out = cha2ds2_vasc(age=67, sex="F", hypertension=True, diabetes=True)
    assert "4" in out["result"]
    assert "high" in out["result"]


def test_bmi_category():
    out = bmi(weight_kg=80, height_cm=178)
    assert "BMI" in out["result"]
    assert "overweight" in out["result"]  # ~25.2


def test_drug_interaction_flagged_and_clear():
    flagged = drug_interaction_check(["metformin", "iodinated_contrast"])
    assert "interaction" in flagged["result"].lower()
    assert flagged["detail"]
    clear = drug_interaction_check(["amlodipine"])
    assert "no significant" in clear["result"].lower()


def test_dispatch_unknown_is_safe():
    out = dispatch("does_not_exist", {})
    assert "Unknown calculator" in out["result"]


def test_dispatch_bad_args_does_not_raise():
    out = dispatch("bmi", {"weight_kg": "oops"})
    assert "Could not compute" in out["result"]
