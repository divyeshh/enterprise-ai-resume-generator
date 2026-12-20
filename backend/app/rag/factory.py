from app.core.config import Settings
from app.rag.embeddings import EmbeddingProvider
from app.rag.local_embeddings import LocalEmbeddingProvider, MockEmbeddingProvider


def create_embedding_provider(
    settings: Settings,
    *,
    explicit_mock: bool = False,
) -> EmbeddingProvider:
    if explicit_mock:
        return MockEmbeddingProvider()
    if settings.embedding_model == "mock":
        if not explicit_mock:
            raise ValueError(
                "Mock embeddings require explicit test configuration"
            )
        return MockEmbeddingProvider()
    return LocalEmbeddingProvider(
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )
