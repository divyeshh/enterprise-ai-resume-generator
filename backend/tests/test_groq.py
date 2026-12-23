
from unittest.mock import AsyncMock

import httpx
import pytest
from groq import RateLimitError
from pydantic import BaseModel

from app.core.config import Settings
from app.llm.exceptions import RetryExhaustedError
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
    mode: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SyntheticOutput(BaseModel):
        answer: str

    provider = create_llm_provider(Settings(
        llm_provider="groq",
        groq_api_key="synthetic-not-a-real-key",
        llm_model="openai/gpt-oss-20b",
        llm_max_retries=1,
    ))
    request = httpx.Request("POST", "http://synthetic.invalid")
    response = httpx.Response(429, request=request, headers={"retry-after": "0"})
    error = RateLimitError("synthetic", response=response, body={})
    monkeypatch.setattr(provider, "_create", AsyncMock(side_effect=error))

    def metric(name: str, labels: dict[str, str]) -> float:
        return registry.get_sample_value(name, labels) or 0

    events_before = metric(
        "resumeforge_llm_rate_limit_events_total", {"provider": "groq"},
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
    assert metric(
        "resumeforge_llm_rate_limit_events_total", {"provider": "groq"},
    ) - events_before == 2
    assert metric(
        "resumeforge_llm_retries_total",
        {"provider": "groq", "failure_category": "rate_limit"},
    ) - retries_before == 1
    assert metric(
        "resumeforge_llm_requests_total",
        {"provider": "groq", "mode": mode, "outcome": "failure"},
    ) - failures_before == 1
    await provider.close()
