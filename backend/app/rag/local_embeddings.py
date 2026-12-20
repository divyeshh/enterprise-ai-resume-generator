from typing import Any

from app.rag.embeddings import EmbeddingProvider


class LocalEmbeddingProvider(EmbeddingProvider):
    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        device: str = "cpu",
    ) -> None:
        self.model_name = model_name
        self.device = device
        self._model: Any | None = None
        self._dimension: int | None = None

    def _load(self) -> Any:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(
                    self.model_name,
                    device=self.device,
                )
                if hasattr(self._model, "get_embedding_dimension"):
                    self._dimension = int(
                        self._model.get_embedding_dimension()
                    )
                else:
                    self._dimension = int(
                        self._model.get_sentence_embedding_dimension()
                    )
            except Exception as exc:
                raise RuntimeError("Unable to load local embedding model") from exc
        return self._model

    @property
    def model_id(self) -> str:
        return self.model_name

    @property
    def dimension(self) -> int:
        self._load()
        return int(self._dimension)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._load()
        vectors = model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [vector.tolist() for vector in vectors]

    def embed_query(self, text: str) -> list[float]:
        model = self._load()
        vector = model.encode(
            text,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vector.tolist()


class MockEmbeddingProvider(EmbeddingProvider):
    def __init__(self, dimension: int = 8) -> None:
        self._dimension = dimension

    @property
    def model_id(self) -> str:
        return "mock-embedding"

    @property
    def dimension(self) -> int:
        return self._dimension

    def _vector(self, text: str) -> list[float]:
        seed = sum((index + 1) * ord(char) for index, char in enumerate(text))
        values = [((seed + index * 17) % 100) / 100 for index in range(self._dimension)]
        norm = sum(value * value for value in values) ** 0.5 or 1
        return [value / norm for value in values]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)
