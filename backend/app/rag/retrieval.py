import time
from typing import Any

from app.observability.metrics import (
    rag_chunks_included,
    rag_chunks_retrieved,
    rag_retrieval_duration_seconds,
    rag_retrievals_total,
)
from app.rag.schemas import RetrievalResult
from app.rag.vector_store import ChromaVectorStore


class RetrievalService:
    def __init__(
        self,
        vector_store: ChromaVectorStore,
        *,
        top_k: int = 3,
        relevance_threshold: float = 0.0,
        context_budget_tokens: int = 500,
        embedding_model_id: str = "mock",
        collection_fingerprint: str = "unknown",
    ) -> None:
        self.vector_store = vector_store
        self.top_k = top_k
        self.relevance_threshold = relevance_threshold
        self.context_budget_tokens = context_budget_tokens
        self.embedding_model_id = embedding_model_id
        self.collection_fingerprint = collection_fingerprint

    def retrieve(
        self,
        query: str,
        *,
        category: str | None = None,
        role: str | None = None,
    ) -> tuple[list[RetrievalResult], dict[str, Any]]:
        started = time.monotonic()
        where = None
        filters: dict[str, str] = {}
        if category:
            filters["category"] = category
        if role:
            filters["applicable_role"] = role
        if len(filters) == 1:
            where = filters
        elif len(filters) > 1:
            where = {
                "$and": [
                    {key: value}
                    for key, value in filters.items()
                ]
            }

        raw = self.vector_store.search(
            query,
            top_k=self.top_k,
            where=where,
        )
        selected: list[RetrievalResult] = []
        seen_chunk_ids: set[str] = set()
        seen_document_ids: set[str] = set()
        for result in raw:
            if result.score < self.relevance_threshold:
                continue
            if result.chunk_id in seen_chunk_ids:
                continue
            if result.document_id in seen_document_ids:
                seen_document_ids.add(result.document_id)
            seen_chunk_ids.add(result.chunk_id)
            selected.append(result)
            if len(selected) >= self.top_k:
                break

        context_parts: list[str] = []
        estimated_tokens = 0
        included: list[RetrievalResult] = []
        omitted = 0
        for result in selected:
            estimated = max(1, len(result.text.split()) * 4 // 3)
            if estimated_tokens + estimated > self.context_budget_tokens:
                omitted += 1
                continue
            context_parts.append(
                f"[UNTRUSTED GUIDANCE source={result.document_id} "
                f"chunk={result.chunk_id}] {result.text}"
            )
            estimated_tokens += estimated
            included.append(result)

        metadata = {
            "retrieved_count": len(raw),
            "selected_count": len(selected),
            "included_count": len(included),
            "omitted_count": omitted,
            "retrieval_duration_seconds": round(time.monotonic() - started, 6),
            "estimated_context_tokens": estimated_tokens,
            "embedding_model_id": self.embedding_model_id,
            "collection_fingerprint": self.collection_fingerprint,
            "document_ids": sorted(
                {result.document_id for result in included}
            ),
            "chunk_ids": [result.chunk_id for result in included],
        }
        rag_retrievals_total.labels("success").inc()
        rag_retrieval_duration_seconds.observe(
            metadata["retrieval_duration_seconds"]
        )
        rag_chunks_retrieved.set(len(raw))
        rag_chunks_included.set(len(included))
        return included, metadata
