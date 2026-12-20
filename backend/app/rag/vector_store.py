from pathlib import Path
from typing import Any

from app.rag.embeddings import EmbeddingProvider
from app.rag.schemas import KnowledgeChunk, RetrievalResult


class ChromaVectorStore:
    def __init__(
        self,
        persist_directory: str,
        collection_name: str,
        embedding_provider: EmbeddingProvider,
        in_memory: bool = False,
    ) -> None:
        persist_path = Path(persist_directory).resolve()
        persist_path.mkdir(parents=True, exist_ok=True)
        try:
            import chromadb

            if in_memory:
                self.client = chromadb.EphemeralClient()
            else:
                self.client = chromadb.PersistentClient(path=str(persist_path))
            self.collection = self.client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as exc:
            raise RuntimeError("Unable to initialize local vector store") from exc
        self.embedding_provider = embedding_provider
        self.persist_directory = persist_path
        self.collection_name = collection_name

    def close(self) -> None:
        self.collection = None
        try:
            from chromadb.api.client import SharedSystemClient

            SharedSystemClient.clear_system_cache()
        except Exception:
            pass

    def upsert(self, chunks: list[KnowledgeChunk]) -> int:
        if not chunks:
            return 0
        embeddings = self.embedding_provider.embed_documents(
            [chunk.text for chunk in chunks]
        )
        if len(embeddings) != len(chunks):
            raise RuntimeError("Embedding count does not match chunk count")
        if any(
            len(vector) != self.embedding_provider.dimension
            for vector in embeddings
        ):
            raise RuntimeError("Embedding dimension mismatch")
        self.collection.upsert(
            ids=[chunk.chunk_id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            embeddings=embeddings,
            metadatas=[chunk.metadata for chunk in chunks],
        )
        return len(chunks)

    def delete_for_document(self, document_id: str) -> int:
        existing = self.collection.get(
            where={"document_id": document_id},
            include=[],
        )
        ids = existing.get("ids", [])
        if ids:
            self.collection.delete(ids=ids)
        return len(ids)

    def count(self) -> int:
        return int(self.collection.count())

    def search(
        self,
        query: str,
        *,
        top_k: int = 3,
        where: dict[str, Any] | None = None,
    ) -> list[RetrievalResult]:
        query_embedding = self.embedding_provider.embed_query(query)
        if len(query_embedding) != self.embedding_provider.dimension:
            raise RuntimeError("Query embedding dimension mismatch")
        response = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=max(1, top_k),
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        ids = response.get("ids", [[]])[0]
        documents = response.get("documents", [[]])[0]
        metadatas = response.get("metadatas", [[]])[0]
        distances = response.get("distances", [[]])[0]
        results: list[RetrievalResult] = []
        for chunk_id, text, metadata, distance in zip(
            ids,
            documents,
            metadatas,
            distances,
            strict=True,
        ):
            distance_value = float(distance)
            similarity = 1.0 - distance_value
            results.append(
                RetrievalResult(
                    chunk_id=str(chunk_id),
                    document_id=str(metadata.get("document_id", "")),
                    title=str(metadata.get("document_title", "")),
                    text=str(text),
                    score=max(-1.0, min(1.0, similarity)),
                    distance=distance_value,
                    metadata=metadata,
                )
            )
        return results
