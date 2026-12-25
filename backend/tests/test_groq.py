from unittest.mock import AsyncMock

import httpx
import pytest
from groq import RateLimitError
from pydantic import BaseModel

from app.core.config import Settings
from app.llm.exceptions import (
    ContextBudgetExceededError,
    InvalidJSONError,
    RetryExhaustedError,
    SchemaValidationError,
)
from app.llm.factory import create_llm_provider
from app.llm.schemas import StructuredRequest, TextRequest
from app.observability.metrics import registry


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


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["text", "structured"])
async def test_rate_limit_metrics_count_events_and_actual_retries(
    mode: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SyntheticOutput(BaseModel):
        answer: str

    provider = create_llm_provider(
        Settings(
            llm_provider="groq",
            groq_api_key="synthetic-not-a-real-key",
            llm_model="openai/gpt-oss-20b",
            llm_max_retries=1,
        )
    )
    request = httpx.Request("POST", "http://synthetic.invalid")
    response = httpx.Response(429, request=request, headers={"retry-after": "0"})
    error = RateLimitError("synthetic", response=response, body={})
    monkeypatch.setattr(provider, "_create", AsyncMock(side_effect=error))

    def metric(name: str, labels: dict[str, str]) -> float:
        return registry.get_sample_value(name, labels) or 0

    events_before = metric(
        "resumeforge_llm_rate_limit_events_total",
        {"provider": "groq"},
    )
    retries_before = metric(
        "resumeforge_llm_retries_total",
        {"provider": "groq", "failure_category": "rate_limit"},
    )
    failures_before = metric(
        "resumeforge_llm_requests_total",
        {"provider": "groq", "mode": mode, "outcome": "failure"},
    )
    with pytest.raises(RetryExhaustedError):
        if mode == "text":
            await provider.generate_text(TextRequest("synthetic", "synthetic"))
        else:
            await provider.generate_structured(
                StructuredRequest("synthetic", "synthetic", SyntheticOutput)
            )
    assert (
        metric(
            "resumeforge_llm_rate_limit_events_total",
            {"provider": "groq"},
        )
        - events_before
        == 2
    )
    assert (
        metric(
            "resumeforge_llm_retries_total",
            {"provider": "groq", "failure_category": "rate_limit"},
        )
        - retries_before
        == 1
    )
    assert (
        metric(
            "resumeforge_llm_requests_total",
            {"provider": "groq", "mode": mode, "outcome": "failure"},
        )
        - failures_before
        == 1
    )
    await provider.close()


class _SyntheticChoice:
    def __init__(
        self,
        content: str | None,
        *,
        finish_reason: str = "stop",
        refusal: str | None = None,
    ) -> None:
        self.message = type(
            "Message",
            (),
            {"content": content, "refusal": refusal},
        )()
        self.finish_reason = finish_reason


class _SyntheticUsage:
    prompt_tokens = 12
    completion_tokens = 4
    completion_tokens_details = type(
        "CompletionDetails",
        (),
        {"reasoning_tokens": 2},
    )()


class _SyntheticResponse:
    def __init__(self, content: str | None, *, finish_reason: str = "stop") -> None:
        self.choices = [_SyntheticChoice(content, finish_reason=finish_reason)]
        self.usage = _SyntheticUsage()
        self.model = "openai/gpt-oss-20b"


@pytest.mark.anyio
async def test_structured_response_uses_json_schema_and_reports_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SyntheticOutput(BaseModel):
        answer: str

    provider = create_llm_provider(
        Settings(
            llm_provider="groq",
            groq_api_key="synthetic-not-a-real-key",
            llm_model="openai/gpt-oss-20b",
        )
    )
    captured: dict = {}

    async def create(messages, response_format=None, max_output_tokens=None):
        captured["response_format"] = response_format
        captured["max_output_tokens"] = max_output_tokens
        return _SyntheticResponse('{"answer":"synthetic"}')

    monkeypatch.setattr(provider, "_create", create)
    response = await provider.generate_structured(
        StructuredRequest(
            "system",
            "user",
            SyntheticOutput,
            max_output_tokens=512,
        )
    )
    assert response.value.answer == "synthetic"
    assert captured["response_format"]["type"] == "json_schema"
    assert captured["response_format"]["json_schema"]["strict"] is False
    assert captured["max_output_tokens"] == 512
    assert response.metadata["reasoning_tokens"] == 2
    assert response.metadata["finish_reason"] == "stop"
    await provider.close()


@pytest.mark.anyio
async def test_malformed_json_and_schema_errors_are_distinct(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SyntheticOutput(BaseModel):
        answer: str

    provider = create_llm_provider(
        Settings(
            llm_provider="groq",
            groq_api_key="synthetic-not-a-real-key",
            llm_model="openai/gpt-oss-20b",
            llm_max_retries=1,
        )
    )
    monkeypatch.setattr(
        provider,
        "_create",
        AsyncMock(return_value=_SyntheticResponse("{not-json")),
    )
    with pytest.raises(InvalidJSONError):
        await provider.generate_structured(
            StructuredRequest("system", "user", SyntheticOutput)
        )

    monkeypatch.setattr(
        provider,
        "_create",
        AsyncMock(return_value=_SyntheticResponse('{"wrong":1}')),
    )
    with pytest.raises(SchemaValidationError) as error:
        await provider.generate_structured(
            StructuredRequest("system", "user", SyntheticOutput)
        )
    assert error.value.outbound_request_count == 2
    assert error.value.retry_count == 1
    await provider.close()


@pytest.mark.anyio
async def test_empty_truncated_and_context_budget_fail_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SyntheticOutput(BaseModel):
        answer: str

    provider = create_llm_provider(
        Settings(
            llm_provider="groq",
            groq_api_key="synthetic-not-a-real-key",
            llm_model="openai/gpt-oss-20b",
            llm_context_window=512,
            llm_max_retries=1,
        )
    )
    monkeypatch.setattr(
        provider,
        "_create",
        AsyncMock(return_value=_SyntheticResponse(None)),
    )
    with pytest.raises(Exception):
        await provider.generate_structured(
            StructuredRequest("system", "user", SyntheticOutput)
        )

    monkeypatch.setattr(
        provider,
        "_create",
        AsyncMock(
            return_value=_SyntheticResponse('{"answer":"x"}', finish_reason="length")
        ),
    )
    with pytest.raises(Exception):
        await provider.generate_structured(
            StructuredRequest("system", "user", SyntheticOutput)
        )

    with pytest.raises(ContextBudgetExceededError):
        await provider.generate_structured(
            StructuredRequest("system", "x" * 3000, SyntheticOutput)
        )
    await provider.close()
