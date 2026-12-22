import json

import httpx
import pytest
from pydantic import BaseModel, Field

from app.core.config import Settings
from app.llm.exceptions import (
    ContextBudgetExceededError,
    InferenceTimeoutError,
    InvalidJSONError,
)
from app.llm.factory import create_llm_provider
from app.llm.mock_provider import MockLLMProvider
from app.llm.ollama_provider import OllamaProvider
from app.llm.schemas import StructuredRequest, TextRequest


class Extraction(BaseModel):
    name: str = Field(min_length=1)
    skills: list[str]


def test_llm_configuration_defaults() -> None:
    settings = Settings(
        llm_provider="ollama",
        llm_model="qwen2.5:7b",
        ollama_base_url="http://localhost:11434",
        jwt_secret="0123456789abcdef0123456789abcdef",
        environment="development",
    )

    assert settings.llm_temperature == 0.2
    assert settings.llm_context_window == 4096
    assert settings.llm_max_retries == 2
    assert settings.llm_keep_alive == "10m"


def test_llm_configuration_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        Settings(llm_provider="paid-provider")
    with pytest.raises(ValueError):
        Settings(llm_temperature=3)
    with pytest.raises(ValueError):
        Settings(llm_context_window=64)


@pytest.mark.anyio
async def test_mock_provider_text_and_structured() -> None:
    provider = MockLLMProvider(
        text_response="Mocked text",
        structured_responses=[json.dumps({"name": "Synthetic", "skills": ["Python"]})],
    )

    text = await provider.generate_text(
        TextRequest(system_prompt="system", user_prompt="user")
    )
    structured = await provider.generate_structured(
        StructuredRequest(
            system_prompt="system",
            user_prompt="synthetic",
            output_model=Extraction,
        )
    )

    assert text.content == "Mocked text"
    assert text.provider == "mock"
    assert structured.value.name == "Synthetic"
    assert structured.provider == "mock"
    await provider.close()


@pytest.mark.anyio
async def test_mock_provider_malformed_and_timeout() -> None:
    malformed = MockLLMProvider(
        structured_responses=["not-json"],
    )
    with pytest.raises(InvalidJSONError):
        await malformed.generate_structured(
            StructuredRequest(
                system_prompt="system",
                user_prompt="user",
                output_model=Extraction,
            )
        )

    timeout = MockLLMProvider(timeout=True)
    with pytest.raises(InferenceTimeoutError):
        await timeout.generate_text(
            TextRequest(system_prompt="system", user_prompt="user")
        )


def test_provider_factory_is_explicit() -> None:
    mock_settings = Settings(llm_provider="mock")
    provider = create_llm_provider(mock_settings)
    assert provider.__class__.__name__ == "MockLLMProvider"

    ollama_settings = Settings(llm_provider="ollama")
    provider = create_llm_provider(ollama_settings)
    assert provider.__class__.__name__ == "OllamaProvider"


@pytest.mark.anyio
async def test_ollama_request_construction_and_text_parsing() -> None:
    settings = Settings(
        llm_provider="ollama",
        llm_model="qwen2.5:7b",
    )

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        body = json.loads(request.content)
        assert body["model"] == "qwen2.5:7b"
        assert body["stream"] is False
        assert body["options"]["num_ctx"] == 4096
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:7b",
                "message": {"role": "assistant", "content": "Synthetic output"},
                "done_reason": "stop",
                "prompt_eval_count": 12,
                "eval_count": 4,
            },
        )

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    provider = OllamaProvider(settings, client=client)
    response = await provider.generate_text(
        TextRequest(system_prompt="System", user_prompt="User")
    )

    assert response.content == "Synthetic output"
    assert response.provider == "ollama"
    assert response.input_tokens == 12
    assert response.output_tokens == 4
    await provider.close()


@pytest.mark.anyio
async def test_ollama_structured_generation_and_schema() -> None:
    settings = Settings(llm_provider="ollama")

    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert "format" in body
        assert body["format"]["title"] == "Extraction"
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:7b",
                "message": {
                    "role": "assistant",
                    "content": '{"name":"Synthetic","skills":["Python"]}',
                },
                "done_reason": "stop",
            },
        )

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    provider = OllamaProvider(settings, client=client)
    response = await provider.generate_structured(
        StructuredRequest(
            system_prompt="Extract",
            user_prompt="Synthetic text",
            output_model=Extraction,
        )
    )

    assert response.value.name == "Synthetic"
    assert response.value.skills == ["Python"]
    await provider.close()


@pytest.mark.anyio
async def test_ollama_malformed_json_and_schema_retries() -> None:
    settings = Settings(llm_provider="ollama", llm_max_retries=1)
    calls = 0

    async def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        content = (
            "not-json"
            if calls == 1
            else '{"name":"Synthetic","skills":["Python"]}'
        )
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:7b",
                "message": {"content": content},
                "done_reason": "stop",
            },
        )

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(handler),
    )
    provider = OllamaProvider(settings, client=client)
    response = await provider.generate_structured(
        StructuredRequest(
            system_prompt="Extract",
            user_prompt="Synthetic text",
            output_model=Extraction,
        )
    )

    assert response.value.name == "Synthetic"
    assert calls == 2
    await provider.close()


@pytest.mark.anyio
async def test_ollama_missing_model_and_unavailable_server() -> None:
    settings = Settings(llm_provider="ollama")

    async def tags_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "other-model:latest"}]})

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(tags_handler),
    )
    provider = OllamaProvider(settings, client=client)
    assert await provider.model_available() is False
    await provider.close()

    async def unavailable_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    client = httpx.AsyncClient(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(unavailable_handler),
    )
    provider = OllamaProvider(settings, client=client)
    from app.llm.exceptions import OllamaUnavailableError

    with pytest.raises(OllamaUnavailableError):
        await provider.provider_available()
    await provider.close()


@pytest.mark.anyio
async def test_ollama_context_budget_and_timeout() -> None:
    settings = Settings(
        llm_provider="ollama",
        llm_context_window=512,
        llm_max_output_tokens=128,
    )
    provider = OllamaProvider(settings)
    with pytest.raises(ContextBudgetExceededError):
        await provider.generate_text(
            TextRequest(
                system_prompt="x" * 3000,
                user_prompt="x" * 3000,
            )
        )
    await provider.close()


def test_llm_readiness_endpoint(client) -> None:
    response = client.get("/api/v1/health/llm")
    assert response.status_code == 200
    body = response.json()
    assert body["configured_provider"] == "mock"
    assert body["provider_available"] is True
    assert body["model_available"] is True
    assert body["ready"] is True

