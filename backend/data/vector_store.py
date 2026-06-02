from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from data.store import care_gaps, clinical_guidelines, patient_map, payer_guidelines
from services.embeddings import cosine_similarity, embedding_service
from vector_db.client import upsert_records


INDEX_PATH = Path(__file__).resolve().parent / "synthetic" / "vector_index.json"


def build_index() -> Dict[str, Any]:
    chunks = _source_chunks()
    vectors = embedding_service.embed_documents([chunk["content"] for chunk in chunks])
    records = [{**chunk, "embedding": vector} for chunk, vector in zip(chunks, vectors)]
    payload = {
        "provider": embedding_service.provider,
        "model": embedding_service.model,
        "count": len(records),
        "pinecone": upsert_records(records),
        "records": records,
    }
    INDEX_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def search_index(query: str, user_role: str, patient_id: Optional[str], top_k: int = 8) -> List[Dict]:
    payload = _load_or_build()
    query_vector = embedding_service.embed_query(query)
    allowed_namespaces = _allowed_namespaces(user_role)
    scored: List[Dict] = []
    for record in payload["records"]:
        if record["namespace"] not in allowed_namespaces:
            continue
        if record["namespace"] == "patient_context" and patient_id and record.get("patient_id") not in {patient_id, None}:
            continue
        score = cosine_similarity(query_vector, record["embedding"])
        scored.append({key: value for key, value in record.items() if key != "embedding"} | {"score": score})
    return sorted(scored, key=lambda item: item["score"], reverse=True)[:top_k]


def _load_or_build() -> Dict[str, Any]:
    if not INDEX_PATH.exists():
        return build_index()
    return json.loads(INDEX_PATH.read_text(encoding="utf-8"))


def _allowed_namespaces(user_role: str) -> List[str]:
    if user_role in {"clinician", "care_coordinator"}:
        return ["clinical_knowledge", "payer_guidelines", "patient_context", "care_gaps"]
    return ["clinical_knowledge", "payer_guidelines"]


def _source_chunks() -> List[Dict]:
    chunks: List[Dict] = []
    for doc in clinical_guidelines():
        chunks.append(
            {
                "namespace": "clinical_knowledge",
                "source": doc["source"],
                "doc_id": doc["doc_id"],
                "content": doc["content"],
                "access_level": 3,
                "specialty": doc.get("specialty", "general"),
                "last_updated": "2026-05-30",
            }
        )
    for doc in payer_guidelines():
        chunks.append(
            {
                "namespace": "payer_guidelines",
                "source": doc["source"],
                "doc_id": doc["doc_id"],
                "content": doc["content"],
                "access_level": 3,
                "payer": doc.get("payer", "all"),
                "last_updated": doc.get("last_updated", "2026-05-30"),
            }
        )
    for patient in patient_map().values():
        content = (
            f"{patient.patient_id}: {patient.age}{patient.gender}, conditions {', '.join(patient.conditions)}, "
            f"medications {', '.join(med.name + ' ' + med.dose for med in patient.current_medications)}, "
            f"labs {patient.recent_labs}, insurance {patient.insurance_type}, risk {patient.risk_score}."
        )
        chunks.append(
            {
                "namespace": "patient_context",
                "source": "patient_context",
                "doc_id": patient.patient_id,
                "patient_id": patient.patient_id,
                "content": content,
                "access_level": 2,
                "last_updated": "2026-05-30",
            }
        )
    for gap in care_gaps():
        chunks.append(
            {
                "namespace": "care_gaps",
                "source": "care_gaps",
                "doc_id": gap.gap_id,
                "patient_id": gap.patient_id,
                "content": f"{gap.gap_id}: {gap.patient_id} {gap.gap_type} priority {gap.priority}, risk {gap.risk_score}, days overdue {gap.days_overdue}. {gap.suggested_action}",
                "access_level": 2,
                "last_updated": "2026-05-30",
            }
        )
    return chunks
