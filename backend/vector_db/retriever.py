from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from data.store import get_patient
from data.vector_store import search_index
from services.embeddings import embedding_service
from vector_db.client import get_index


ROLE_NAMESPACES = {
    "executive": ["clinical_knowledge", "payer_guidelines"],
    "clinician": ["clinical_knowledge", "payer_guidelines", "patient_context", "care_gaps"],
    "care_coordinator": ["clinical_knowledge", "payer_guidelines", "patient_context", "care_gaps"],
}


def query_clinical(
    query_text: str,
    query_embedding: List[float] | None = None,
    user_role: str = "clinician",
    patient_id: Optional[str] = None,
    top_k: int = 10,
) -> List[dict]:
    chunks = _query_pinecone(query_text, query_embedding, user_role, patient_id, top_k)
    if not chunks:
        chunks = search_index(query_text, user_role=user_role, patient_id=patient_id, top_k=top_k)

    if patient_id:
        patient = get_patient(patient_id)
        if patient and not any(chunk.get("doc_id") == patient.patient_id for chunk in chunks):
            chunks.insert(
                0,
                {
                    "namespace": "patient_context",
                    "content": patient.model_dump(),
                    "source": "patient_context",
                    "doc_id": patient.patient_id,
                    "access_level": 2,
                    "last_updated": datetime.now(timezone.utc).date().isoformat(),
                    "score": 1.0,
                }
            )
    return chunks[:top_k]


def query_care_gaps(user_role: str, priority_filter: Optional[str] = None) -> List[dict]:
    from data.store import care_gaps

    if user_role != "care_coordinator":
        return []
    records = care_gaps()
    if priority_filter:
        records = [gap for gap in records if gap.priority == priority_filter]
    return [gap.model_dump() for gap in records]


def _query_pinecone(
    query_text: str,
    query_embedding: List[float] | None,
    user_role: str,
    patient_id: Optional[str],
    top_k: int,
) -> List[Dict[str, Any]]:
    index = get_index()
    if index is None:
        return []

    vector = query_embedding or embedding_service.embed_query(query_text)
    results: List[Dict[str, Any]] = []
    for namespace in ROLE_NAMESPACES.get(user_role, ROLE_NAMESPACES["executive"]):
        metadata_filter = _metadata_filter(namespace, patient_id)
        try:
            response = index.query(
                vector=vector,
                namespace=namespace,
                top_k=top_k,
                include_metadata=True,
                filter=metadata_filter,
            )
        except Exception:
            return []
        for match in getattr(response, "matches", []) or []:
            metadata = dict(getattr(match, "metadata", {}) or {})
            metadata["namespace"] = namespace
            metadata["score"] = float(getattr(match, "score", 0.0) or 0.0)
            results.append(metadata)

    return sorted(results, key=lambda item: item.get("score", 0.0), reverse=True)[:top_k]


def _metadata_filter(namespace: str, patient_id: Optional[str]) -> Optional[Dict[str, Any]]:
    if patient_id and namespace in {"patient_context", "care_gaps"}:
        return {"patient_id": {"$eq": patient_id}}
    return None
