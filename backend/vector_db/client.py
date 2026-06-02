from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


DEFAULT_INDEX_NAME = "careiq"
DEFAULT_DIMENSION = 512
DEFAULT_METRIC = "cosine"
DEFAULT_CLOUD = "aws"
DEFAULT_REGION = "us-east-1"


def pinecone_config() -> Dict[str, Any]:
    return {
        "index_name": os.getenv("PINECONE_INDEX_NAME", DEFAULT_INDEX_NAME),
        "dimension": int(os.getenv("PINECONE_DIMENSION", str(DEFAULT_DIMENSION))),
        "metric": os.getenv("PINECONE_METRIC", DEFAULT_METRIC),
        "cloud": os.getenv("PINECONE_CLOUD", DEFAULT_CLOUD),
        "region": os.getenv("PINECONE_REGION", DEFAULT_REGION),
        "namespaces": ["clinical_knowledge", "payer_guidelines", "patient_context", "care_gaps"],
        "status": "configured" if os.getenv("PINECONE_API_KEY") else "demo-mode",
    }


def get_pinecone_client() -> Optional[Any]:
    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        return None
    try:
        from pinecone import Pinecone
    except Exception:
        return None
    return Pinecone(api_key=api_key)


def get_index() -> Optional[Any]:
    client = get_pinecone_client()
    if client is None:
        return None
    return client.Index(pinecone_config()["index_name"])


def ensure_index(wait_seconds: int = 60) -> Dict[str, Any]:
    config = pinecone_config()
    client = get_pinecone_client()
    if client is None:
        return config

    try:
        indexes = client.list_indexes()
        existing = set(indexes.names()) if hasattr(indexes, "names") else {item["name"] for item in indexes}
        if config["index_name"] not in existing:
            from pinecone import ServerlessSpec

            client.create_index(
                name=config["index_name"],
                dimension=config["dimension"],
                metric=config["metric"],
                spec=ServerlessSpec(cloud=config["cloud"], region=config["region"]),
            )

        deadline = time.time() + wait_seconds
        while time.time() < deadline:
            description = client.describe_index(config["index_name"])
            if getattr(description, "status", {}).get("ready"):
                break
            time.sleep(2)

        description = client.describe_index(config["index_name"])
        status = getattr(description, "status", {})
        config["status"] = "ready" if status.get("ready") else "creating"
    except Exception as exc:
        config["status"] = "error"
        config["error"] = str(exc)
    return config


def upsert_records(records: Iterable[Dict[str, Any]], batch_size: int = 100) -> Dict[str, Any]:
    index = get_index()
    if index is None:
        return {"status": "skipped", "reason": "Pinecone is not configured"}

    total = 0
    batches = 0
    current_batch: List[Dict[str, Any]] = []
    current_namespace: Optional[str] = None

    def flush() -> None:
        nonlocal batches, current_batch, current_namespace
        if current_batch and current_namespace:
            index.upsert(vectors=current_batch, namespace=current_namespace)
            batches += 1
        current_batch = []
        current_namespace = None

    for record in records:
        namespace = record["namespace"]
        if current_namespace and namespace != current_namespace:
            flush()
        current_namespace = namespace
        current_batch.append(_to_vector(record))
        total += 1
        if len(current_batch) >= batch_size:
            flush()
    flush()
    return {"status": "upserted", "count": total, "batches": batches}


def _to_vector(record: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": _record_id(record),
        "values": record["embedding"],
        "metadata": _metadata(record),
    }


def _record_id(record: Dict[str, Any]) -> str:
    doc_id = str(record.get("doc_id", "record")).replace(" ", "-")
    namespace = str(record.get("namespace", "default")).replace(" ", "-")
    return f"{namespace}:{doc_id}"


def _metadata(record: Dict[str, Any]) -> Dict[str, Any]:
    metadata: Dict[str, Any] = {}
    for key, value in record.items():
        if key == "embedding" or value is None:
            continue
        if isinstance(value, (str, int, float, bool)):
            metadata[key] = value
        elif isinstance(value, list) and all(isinstance(item, str) for item in value):
            metadata[key] = value
        else:
            metadata[key] = str(value)
    return metadata
