import json
import time
from pathlib import Path

from app.core.config import get_settings
from app.rag.factory import create_embedding_provider
from app.rag.ingestion import ingest_knowledge
from app.rag.retrieval import RetrievalService
from app.rag.vector_store import ChromaVectorStore

EVAL_DATASET = [
    ("python fastapi sqlalchemy resume", "role_guidelines/python_backend.md"),
    (
        "AI ML engineer professional resume structure",
        "resume_templates/ai_ml_engineer.md",
    ),
    (
        "python backend engineer resume structure",
        "resume_templates/python_backend_engineer.md",
    ),
    ("required preferred ats keywords", "ats_guidelines/keyword_alignment.md"),
    ("ATS friendly resume formatting sections", "ats_guidelines/standard_sections.md"),
    ("professional summary writing", "writing_guidelines/professional_summaries.md"),
    ("technical skills categorization", "writing_guidelines/technical_skills.md"),
    ("experience bullet construction", "writing_guidelines/achievement_bullets.md"),
    (
        "achievement bullets quantified results",
        "writing_guidelines/quantified_results.md",
    ),
    (
        "project descriptions evidence grounded",
        "writing_guidelines/project_descriptions.md",
    ),
    (
        "reviewer factual validation quality",
        "writing_guidelines/achievement_bullets.md",
    ),
]


def main() -> int:
    settings = get_settings()
    if not settings.rag_enabled:
        print("Set RAG_ENABLED=true for live RAG demonstration.")
        return 2

    provider = create_embedding_provider(settings)
    store = ChromaVectorStore(
        persist_directory=settings.chroma_persist_directory,
        collection_name=settings.chroma_collection_name,
        embedding_provider=provider,
    )
    started = time.monotonic()
    ingestion = ingest_knowledge(
        Path(__file__).resolve().parents[2] / "knowledge_base",
        store,
    )
    ingestion_duration = time.monotonic() - started

    second_started = time.monotonic()
    repeated = ingest_knowledge(
        Path(__file__).resolve().parents[2] / "knowledge_base",
        store,
    )
    repeated_duration = time.monotonic() - second_started

    retrieval = RetrievalService(
        store,
        top_k=3,
        relevance_threshold=0.0,
        context_budget_tokens=settings.rag_context_budget,
        embedding_model_id=provider.model_id,
        collection_fingerprint=ingestion["collection_fingerprint"],
    )

    hits = 0
    query_results = []
    for query, expected_document_id in EVAL_DATASET:
        query_started = time.monotonic()
        results, metadata = retrieval.retrieve(query)
        sources = {result.metadata.get("source") for result in results}
        matched = expected_document_id in sources
        hits += int(matched)
        query_results.append(
            {
                "query": query,
                "expected_document_id": expected_document_id,
                "hit": matched,
                "duration_seconds": round(
                    time.monotonic() - query_started,
                    6,
                ),
                "results": [
                    {
                        "title": result.title,
                        "document_id": result.document_id,
                        "chunk_id": result.chunk_id,
                        "distance": result.distance,
                        "similarity": result.score,
                    }
                    for result in results
                ],
            }
        )

    print(
        json.dumps(
            {
                "embedding_model": provider.model_id,
                "embedding_dimension": provider.dimension,
                "device": settings.embedding_device,
                "ingestion": ingestion,
                "ingestion_duration_seconds": round(
                    ingestion_duration,
                    3,
                ),
                "repeated_ingestion": repeated,
                "repeated_ingestion_duration_seconds": round(
                    repeated_duration,
                    3,
                ),
                "vector_store_chunk_count": store.count(),
                "retrieval": query_results,
                "hit_at_3": round(hits / len(EVAL_DATASET), 3),
                "evaluation_sample_count": len(EVAL_DATASET),
            },
            indent=2,
        )
    )
    store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
