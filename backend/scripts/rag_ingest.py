import json
from pathlib import Path

from app.core.config import get_settings
from app.rag.factory import create_embedding_provider
from app.rag.ingestion import ingest_knowledge
from app.rag.vector_store import ChromaVectorStore


def main() -> int:
    settings = get_settings()
    if not settings.rag_enabled:
        print("RAG_ENABLED must be true for ingestion.")
        return 2
    provider = create_embedding_provider(settings)
    store = ChromaVectorStore(
        persist_directory=settings.chroma_persist_directory,
        collection_name=settings.chroma_collection_name,
        embedding_provider=provider,
    )
    summary = ingest_knowledge(
        Path(__file__).resolve().parents[2] / "knowledge_base",
        store,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
