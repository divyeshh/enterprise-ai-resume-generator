import os

import pytest

from app.core.config import get_settings
from app.rag.factory import create_embedding_provider


@pytest.mark.live
@pytest.mark.anyio
async def test_live_local_embedding_and_rag() -> None:
    if os.getenv("LIVE_RAG_TEST") != "1":
        pytest.skip("Set LIVE_RAG_TEST=1 to run live RAG")

    settings = get_settings()
    provider = create_embedding_provider(settings)
    assert provider.dimension > 0
    vector = provider.embed_query("python backend resume guidance")
    assert len(vector) == provider.dimension
