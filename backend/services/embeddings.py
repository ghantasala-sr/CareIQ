from __future__ import annotations

import hashlib
import math
import os
from typing import Iterable, List


FALLBACK_DIMENSION = 512


class EmbeddingService:
    def __init__(self) -> None:
        self.provider = "voyage" if os.getenv("VOYAGE_API_KEY") else "local_fallback"
        self.model = os.getenv("EMBEDDING_MODEL", "voyage-3-lite")
        self._client = None
        if self.provider == "voyage":
            try:
                import voyageai

                self._client = voyageai.Client(api_key=os.getenv("VOYAGE_API_KEY"))
            except Exception:
                self.provider = "local_fallback"
                self._client = None

    def embed_documents(self, texts: Iterable[str]) -> List[List[float]]:
        text_list = list(texts)
        if not text_list:
            return []
        if self._client:
            result = self._client.embed(text_list, model=self.model, input_type="document")
            return [list(vector) for vector in result.embeddings]
        return [_fallback_embedding(text) for text in text_list]

    def embed_query(self, text: str) -> List[float]:
        if self._client:
            result = self._client.embed([text], model=self.model, input_type="query")
            return list(result.embeddings[0])
        return _fallback_embedding(text)


def cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)


def _fallback_embedding(text: str) -> List[float]:
    vector = [0.0] * FALLBACK_DIMENSION
    tokens = [token.strip(".,:;!?()[]{}").lower() for token in text.split()]
    for token in tokens:
        if not token:
            continue
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % FALLBACK_DIMENSION
        sign = -1.0 if digest[4] % 2 else 1.0
        vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector))
    return [value / norm for value in vector] if norm else vector


embedding_service = EmbeddingService()
