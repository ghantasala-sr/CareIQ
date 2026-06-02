from agent.faithfulness import apply_grounding, assess


def test_cited_claim_scores_full():
    segments = [{"text": "Metformin may be continued when eGFR is at least 30 mL/min.", "cited": True}]
    result = assess(segments)
    assert result is not None
    assert result["grounding_score"] == 1.0
    assert result["unsupported_claims"] == []


def test_uncited_claim_is_flagged():
    segments = [
        {"text": "Metformin is safe when eGFR is at least 30 mL/min.", "cited": True},
        {"text": "Start empagliflozin 25 mg daily for this patient.", "cited": False},
    ]
    result = assess(segments)
    assert result["total"] == 2
    assert result["supported"] == 1
    assert result["grounding_score"] == 0.5
    assert any("empagliflozin" in claim for claim in result["unsupported_claims"])


def test_content_backed_claim_counts_even_if_uncited():
    # An uncited restatement of a fact whose numbers appear in the sources is grounded.
    segments = [{"text": "With an eGFR of 58, metformin can be continued.", "cited": False}]
    source = "patient_context PT-001 eGFR 58 HbA1c 8.2"
    result = assess(segments, source)
    assert result["grounding_score"] == 1.0
    assert result["unsupported_claims"] == []


def test_fabricated_number_still_flagged_with_source():
    segments = [{"text": "Start insulin glargine 80 units nightly.", "cited": False}]
    source = "patient_context eGFR 58 HbA1c 8.2"  # 80 not present
    result = assess(segments, source)
    assert result["grounding_score"] == 0.0
    assert result["unsupported_claims"]


def test_no_claims_returns_none():
    segments = [{"text": "This patient has several issues we should discuss.", "cited": False}]
    assert assess(segments) is None


def test_weak_grounding_downgrades_confidence():
    payload = {
        "confidence_tier": "verified",
        "confidence_reason": "ok",
        "answer_segments": [
            {"text": "Give warfarin 5 mg daily.", "cited": False},
            {"text": "Target INR is 2 to 3.", "cited": False},
        ],
    }
    apply_grounding(payload, "clinician")
    assert payload["confidence_tier"] == "partial"
    assert "grounding_gating" in payload["guardrails_applied"]
    assert payload["grounding_score"] < 0.5


def test_no_segments_is_noop():
    payload = {"confidence_tier": "verified"}
    apply_grounding(payload, "clinician")
    assert payload.get("grounding_score") is None
    assert payload["confidence_tier"] == "verified"
