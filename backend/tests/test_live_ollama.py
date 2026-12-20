import os

import pytest

from app.core.config import get_settings
from app.llm.factory import create_llm_provider
from app.llm.schemas import TextRequest


@pytest.mark.live
@pytest.mark.anyio
async def test_live_local_ollama() -> None:
    if os.getenv("LIVE_OLLAMA_TEST") != "1":
        pytest.skip("Set LIVE_OLLAMA_TEST=1 to run local Ollama")

    os.environ["LLM_PROVIDER"] = "ollama"
    os.environ["LLM_MODEL"] = "qwen2.5:7b"
    get_settings.cache_clear()
    settings = get_settings()
    if settings.llm_provider != "ollama":
        pytest.skip("LLM_PROVIDER must be ollama")

    provider = create_llm_provider(settings)
    try:
        if not await provider.provider_available():
            pytest.skip("Ollama server is unavailable")
        if not await provider.model_available():
            pytest.skip("Configured Ollama model is unavailable")
        response = await provider.generate_text(
            TextRequest(
                system_prompt="You are a concise assistant.",
                user_prompt="Respond with exactly: synthetic ollama check",
            )
        )
        assert response.provider == "ollama"
        assert response.content
    finally:
        await provider.close()
