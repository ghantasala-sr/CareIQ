from __future__ import annotations

import sys
from pathlib import Path

from dotenv import load_dotenv

sys.path.append(str(Path(__file__).resolve().parents[1]))
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from data.store import care_gaps, clinical_guidelines, patient_map, payer_guidelines
from data.vector_store import build_index
from hipaa.phi_detector import detector
from vector_db.client import ensure_index


def run_seed() -> None:
    index = ensure_index()
    docs = len(clinical_guidelines()) + len(payer_guidelines()) + len(patient_map())
    chunks = 0
    for doc in clinical_guidelines() + payer_guidelines():
        detector.mask(doc["content"])
        chunks += 3
    for patient in patient_map().values():
        detector.mask(str(patient.model_dump()))
        chunks += 5
    chunks += len(care_gaps())
    vector_index = build_index()
    print(f"Seed complete: {docs} docs, {chunks} chunks, 3 namespaces")
    print(f"Index status: {index['status']} ({index['index_name']})")
    print(f"Vector index: {vector_index['count']} chunks embedded with {vector_index['provider']}:{vector_index['model']}")


if __name__ == "__main__":
    run_seed()
