from hipaa.phi_detector import detector


def test_masks_structured_identifiers():
    result = detector.mask("patient SSN 123-45-6789 phone 617-555-0123 email a@b.com")
    assert result.detected is True
    assert "[SSN]" in result.text
    assert "[PHONE]" in result.text
    assert "[EMAIL]" in result.text
    assert "123-45-6789" not in result.text


def test_preserves_clinical_values():
    text = "Should I continue metformin given eGFR 58 and HbA1c 8.2?"
    result = detector.mask(text)
    assert result.detected is False
    assert "58" in result.text and "8.2" in result.text
    assert result.text == text


def test_masks_person_name_if_presidio_available():
    result = detector.mask("Look up patient John Smith in the chart")
    # Presidio (spaCy) should mask the name; if unavailable, at least nothing crashes.
    if detector._analyzer is not None:
        assert "John Smith" not in result.text
