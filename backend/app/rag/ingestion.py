import hashlib
from pathlib import Path

from app.rag.chunker import chunk_document
from app.rag.loader import discover_documents
from app.rag.schemas import KnowledgeChunk
from app.rag.vector_store import ChromaVectorStore


def ingest_knowledge(
    root: str | Path,
    vector_store: ChromaVectorStore,
) -> dict[str, int | str]:
    documents = discover_documents(Path(root))
    chunks: list[KnowledgeChunk] = []
    for document in documents:
        chunks.extend(chunk_document(document))

    for document in documents:
        vector_store.delete_for_document(document.document_id)
    current_ids = {document.document_id for document in documents}
    stored = vector_store.collection.get(include=["metadatas"])
    stale_ids: set[str] = set()
    for metadata in stored.get("metadatas", []):
        if isinstance(metadata, dict):
            document_id = metadata.get("document_id")
            if document_id and document_id not in current_ids:
                stale_ids.add(str(document_id))
    for document_id in stale_ids:
        vector_store.delete_for_document(document_id)
    upserted = vector_store.upsert(chunks)
    content_fingerprint = hashlib.sha256(
        "".join(document.content_hash for document in documents).encode(
            "utf-8"
        )
    ).hexdigest()
    return {
        "document_count": len(documents),
        "chunk_count": len(chunks),
        "upserted_count": upserted,
        "collection_fingerprint": content_fingerprint,
    }
