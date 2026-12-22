
import pytest

from app.core.config import Settings
from app.llm.factory import create_llm_provider


@pytest.mark.anyio
async def test_groq_provider_factory_without_key_is_unavailable() -> None:
    provider = create_llm_provider(
        Settings(
            llm_provider="groq",
            groq_api_key=None,
            llm_model="openai/gpt-oss-20b",
        )
    )
    assert provider.provider_name == "groq"
    assert await provider.provider_available() is False


def test_groq_provider_factory_with_explicit_key() -> None:
    provider = create_llm_provider(
        Settings(
            llm_provider="groq",
            groq_api_key="synthetic-not-a-real-key",
            llm_model="openai/gpt-oss-20b",
        )
    )
    assert provider.provider_name == "groq"
