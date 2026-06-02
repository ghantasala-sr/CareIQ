from __future__ import annotations

import json
import os
from typing import Dict, Iterator, List, Tuple


_ROLE_DIRECTIVES = {
    "clinician": (
        "Frame the answer as clinical decision support for a treating clinician: diagnosis, "
        "medication and dosing considerations, monitoring, and payer documentation needed to "
        "support the plan. You may discuss prescribing trade-offs grounded in the sources."
    ),
    "care_coordinator": (
        "Frame the answer for a non-prescribing care coordinator: outreach priorities, what to "
        "confirm or screen for on a call, scheduling, barriers to care, and when to escalate to "
        "the clinician. Do NOT recommend starting, stopping, or changing medications or doses; "
        "route any prescribing decision to the patient's clinician."
    ),
}

# Stable instruction block — identical across requests for a given role, so it's the
# natural prompt-caching prefix. Volatile per-query content (documents, the question,
# the draft) goes in the user turn after the cached system prefix.
_SYSTEM_BASE = (
    "You are CareIQ, a governed clinical intelligence assistant.\n"
    "Use only the attached source documents. Preserve patient-specific numbers exactly. "
    "Cite the supporting source for every clinical or payer claim. Include payer guidance "
    "when relevant. Calibrate uncertainty.\n\n"
    "Format the answer in clean Markdown: a short lead paragraph, then `##` section headings "
    "with bold labels and bullet lists where helpful. End with exactly three suggested follow-up queries."
)


def _chunk_text(chunk: Dict) -> str:
    content = chunk.get("content")
    if isinstance(content, (dict, list)):
        return json.dumps(content, default=str)
    return str(content) if content is not None else ""


def _citation_field(citation, key):
    # Citation entries come back as dicts (text-document char_location citations).
    if isinstance(citation, dict):
        return citation.get(key)
    return getattr(citation, key, None)


def _passage_from_citation(citation, doc_meta: List[Dict]) -> Dict | None:
    cited_text = (_citation_field(citation, "cited_text") or "").strip()
    if not cited_text:
        return None
    index = _citation_field(citation, "document_index")
    meta = doc_meta[index] if isinstance(index, int) and 0 <= index < len(doc_meta) else {}
    return {
        "source_name": meta.get("source_name") or _citation_field(citation, "document_title") or "Source",
        "doc_id": meta.get("doc_id") or "",
        "cited_text": cited_text[:600],
    }


def _extract_source_passages(message, doc_meta: List[Dict]) -> List[Dict]:
    """Pull the verbatim cited passages out of a (non-streamed) Citations-API response."""
    passages: List[Dict] = []
    seen = set()
    for block in getattr(message, "content", []) or []:
        if getattr(block, "type", "") != "text":
            continue
        for citation in getattr(block, "citations", None) or []:
            passage = _passage_from_citation(citation, doc_meta)
            if passage and (passage["doc_id"], passage["cited_text"]) not in seen:
                seen.add((passage["doc_id"], passage["cited_text"]))
                passages.append(passage)
    return passages


class LLMService:
    def __init__(self) -> None:
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        self.max_tokens = int(os.getenv("ANTHROPIC_MAX_TOKENS", "900"))
        self._client = None
        if os.getenv("ANTHROPIC_API_KEY"):
            try:
                from anthropic import Anthropic

                self._client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
            except Exception:
                self._client = None

    @property
    def available(self) -> bool:
        return self._client is not None

    def _build_request(
        self, query: str, context_chunks: List[Dict], draft: Dict, user_role: str
    ) -> Tuple[list, list, List[Dict]]:
        """Return (system, messages, doc_meta). Retrieved chunks become citeable `document`
        content blocks; doc_meta maps each document index back to its source for citations."""
        role_directive = _ROLE_DIRECTIVES.get(user_role, _ROLE_DIRECTIVES["clinician"])
        system = [
            {
                "type": "text",
                "text": f"{_SYSTEM_BASE}\n\nAudience role: {user_role}.\n{role_directive}",
                # Cache the stable prefix (won't actually cache until it exceeds the model's
                # ~1024-token minimum, but it's correct and future-proof).
                "cache_control": {"type": "ephemeral"},
            }
        ]

        documents = []
        doc_meta: List[Dict] = []
        for chunk in context_chunks[:8]:
            text = _chunk_text(chunk)
            if not text:
                continue
            source = chunk.get("source") or chunk.get("namespace") or "source"
            doc_id = chunk.get("doc_id") or source
            documents.append(
                {
                    "type": "document",
                    "source": {"type": "text", "media_type": "text/plain", "data": text},
                    "title": f"{source} ({doc_id})",
                    "citations": {"enabled": True},
                }
            )
            doc_meta.append({"source_name": source, "doc_id": doc_id})

        # Tool/MCP results (FDA label, calculators) are first-class, citeable sources — not
        # just card decorations. Without this the model is told to "use only the documents"
        # and will ignore (or contradict) its own tool output.
        for calc in draft.get("calculations", []):
            body = calc.get("result", "")
            if calc.get("detail"):
                body += "\n" + calc["detail"]
            if not body.strip():
                continue
            source = calc.get("source") or "CareIQ calculator"
            doc_id = calc.get("name", "tool")
            documents.append(
                {
                    "type": "document",
                    "source": {"type": "text", "media_type": "text/plain", "data": body},
                    "title": f"Tool result: {doc_id} ({source})",
                    "citations": {"enabled": True},
                }
            )
            doc_meta.append({"source_name": source, "doc_id": doc_id})

        # Exclude bulky/duplicated keys from the echoed draft (chunks and calcs are now documents).
        draft_shape = {k: v for k, v in draft.items() if k not in ("retrieved_chunks", "calculations", "answer_segments")}
        user_text = (
            f"Question:\n{query}\n\n"
            "Tool results (FDA label, calculators) are included above as sources — use and "
            "cite them; do not claim data is unavailable when a tool provided it.\n\n"
            f"Draft response shape (use its viz/citations; rewrite final_response):\n{draft_shape}"
        )
        messages = [{"role": "user", "content": [*documents, {"type": "text", "text": user_text}]}]
        return system, messages, doc_meta

    def generate_clinical_answer(
        self, query: str, context_chunks: List[Dict], draft: Dict, user_role: str = "clinician"
    ) -> Dict:
        if not self._client:
            draft["generation_provider"] = "deterministic_fallback"
            return draft

        system, messages, doc_meta = self._build_request(query, context_chunks, draft, user_role)
        message = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=0.2,
            system=system,
            messages=messages,
        )
        text = "".join(block.text for block in message.content if getattr(block, "type", "") == "text").strip()
        if text:
            draft["final_response"] = text
            draft["clinical_answer"] = text
            draft["generation_provider"] = "anthropic"
        draft["source_passages"] = _extract_source_passages(message, doc_meta)
        draft["answer_segments"] = [
            {"text": block.text, "cited": bool(getattr(block, "citations", None))}
            for block in message.content
            if getattr(block, "type", "") == "text" and getattr(block, "text", "")
        ]
        return draft

    def stream_clinical_answer(
        self, query: str, context_chunks: List[Dict], draft: Dict, user_role: str = "clinician"
    ) -> Iterator[str]:
        """Yield text deltas as Claude generates, then (after the stream completes) populate
        draft['source_passages'] from the final message's citations. Falls back to emitting
        the deterministic draft text once when no API client is configured."""
        if not self._client:
            yield draft.get("final_response", "")
            return

        system, messages, doc_meta = self._build_request(query, context_chunks, draft, user_role)
        passages: List[Dict] = []
        seen = set()
        segments: List[Dict] = []
        current: Dict | None = None
        with self._client.messages.stream(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=0.2,
            system=system,
            messages=messages,
        ) as stream:
            # Iterate raw events so we can capture citation deltas and per-block cited/uncited
            # state (get_final_message does NOT reconstruct citations when streaming).
            for event in stream:
                etype = getattr(event, "type", "")
                if etype == "content_block_start":
                    block = getattr(event, "content_block", None)
                    current = {"text": "", "cited": False, "type": getattr(block, "type", "")}
                elif etype == "content_block_delta":
                    delta = getattr(event, "delta", None)
                    delta_type = getattr(delta, "type", "")
                    if delta_type == "text_delta":
                        if current is not None:
                            current["text"] += delta.text
                        yield delta.text
                    elif delta_type == "citations_delta":
                        if current is not None:
                            current["cited"] = True
                        passage = _passage_from_citation(getattr(delta, "citation", None), doc_meta)
                        if passage and (passage["doc_id"], passage["cited_text"]) not in seen:
                            seen.add((passage["doc_id"], passage["cited_text"]))
                            passages.append(passage)
                elif etype == "content_block_stop":
                    if current is not None and current.get("type") == "text" and current["text"]:
                        segments.append({"text": current["text"], "cited": current["cited"]})
                    current = None
        if current is not None and current.get("type") == "text" and current["text"]:
            segments.append({"text": current["text"], "cited": current["cited"]})
        draft["source_passages"] = passages
        draft["answer_segments"] = segments


llm_service = LLMService()
