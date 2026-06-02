from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import List, Tuple


SPACY_MODEL = os.getenv("PRESIDIO_SPACY_MODEL", "en_core_web_sm")

# NER-only entities. Structured identifiers (SSN/phone/email) are handled by the
# deterministic regex pass below, which is more reliable than the model for them.
# We intentionally exclude DATE_TIME and numeric-leaning entities so clinical
# values (e.g. "eGFR 58", "HbA1c 8.2") are never masked before retrieval.
NER_ENTITIES = ["PERSON"]


@dataclass
class PhiResult:
    text: str
    detected: bool
    entity_types: List[str]


class PhiDetector:
    def __init__(self) -> None:
        self._analyzer = None
        try:
            from presidio_analyzer import AnalyzerEngine
            from presidio_analyzer.nlp_engine import NlpEngineProvider

            # Presidio defaults to en_core_web_lg; bind it to the model that is
            # actually installed so PERSON NER runs instead of silently falling
            # back to regex-only (which cannot detect patient names).
            provider = NlpEngineProvider(
                nlp_configuration={
                    "nlp_engine_name": "spacy",
                    "models": [{"lang_code": "en", "model_name": SPACY_MODEL}],
                }
            )
            self._analyzer = AnalyzerEngine(
                nlp_engine=provider.create_engine(),
                supported_languages=["en"],
            )
        except Exception:
            self._analyzer = None

    def mask(self, text: str) -> PhiResult:
        # 1) Deterministic structured PII (reliable, no clinical-value collisions).
        masked, found = self._regex_mask(text)

        # 2) Model-based names on top of the regex-masked text.
        if self._analyzer is not None:
            try:
                results = self._analyzer.analyze(
                    text=masked, entities=NER_ENTITIES, language="en", score_threshold=0.5
                )
                for result in sorted(results, key=lambda r: r.start, reverse=True):
                    masked = masked[: result.start] + "[NAME]" + masked[result.end :]
                    found.append(result.entity_type)
            except Exception:
                pass

        return PhiResult(text=masked, detected=bool(found), entity_types=sorted(set(found)))

    def _regex_mask(self, text: str) -> Tuple[str, List[str]]:
        found: List[str] = []
        patterns = [
            ("EMAIL_ADDRESS", r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[EMAIL]"),
            ("US_SSN", r"\b\d{3}-\d{2}-\d{4}\b", "[SSN]"),
            ("PHONE_NUMBER", r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", "[PHONE]"),
            ("MRN", r"\bMRN[:#\s-]*\d{5,}\b", "[MRN]"),
        ]
        masked = text
        for entity, pattern, replacement in patterns:
            masked, count = re.subn(pattern, replacement, masked, flags=re.IGNORECASE)
            if count:
                found.append(entity)
        return masked, found


detector = PhiDetector()
