import asyncio
import json
import time
from typing import Any, Generic, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.audit import audit_logger
from app.core.config import Settings
from app.llm.base import LLMProvider
from app.llm.exceptions import (
    ConnectionFailureError,
    ContextBudgetExceededError,
    InferenceTimeoutError,
    InvalidJSONError,
    InvalidResponseError,
    ModelUnavailableError,
    OllamaUnavailableError,
    RetryExhaustedError,
    SchemaValidationError,
)
from app.llm.schemas import (
    GenerationResponse,
    StructuredRequest,
    StructuredResponse,
    TextRequest,
)
from app.observability.metrics import (
    llm_input_tokens,
    llm_output_tokens,
    llm_request_duration_seconds,
    llm_requests_total,
    llm_retries_total,
)

T = TypeVar("T", bound=BaseModel)


class OllamaProvider(LLMProvider[T], Generic[T]):
    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.model = settings.llm_model
        self.provider_name = "ollama"
        self._owns_client = client is None
        timeout = httpx.Timeout(
            settings.llm_timeout,
            connect=settings.llm_connect_timeout,
        )
        self.client = client or httpx.AsyncClient(
            base_url=settings.ollama_base_url,
            timeout=timeout,
        )
        self._semaphore = asyncio.Semaphore(
            settings.llm_max_concurrent_requests
        )

    def _estimate_tokens(self, text: str) -> int:
        return max(1, (len(text) + 3) // 4)

    def _check_context(self, system_prompt: str, user_prompt: str) -> None:
        estimated = (
            self._estimate_tokens(system_prompt)
            + self._estimate_tokens(user_prompt)
            + self.settings.llm_max_output_tokens
        )
        if estimated > self.settings.llm_context_window:
            raise ContextBudgetExceededError(
                "The request exceeds the configured context budget"
            )

    async def provider_available(self) -> bool:
        try:
            response = await self.client.get("/api/tags")
        except httpx.TimeoutException as exc:
            raise OllamaUnavailableError("Ollama is unavailable") from exc
        except httpx.RequestError as exc:
            raise OllamaUnavailableError("Ollama is unavailable") from exc
        if response.status_code != 200:
            return False
        return True

    async def model_available(self) -> bool:
        try:
            response = await self.client.get("/api/tags")
        except httpx.TimeoutException as exc:
            raise OllamaUnavailableError("Ollama is unavailable") from exc
        except httpx.RequestError as exc:
            raise OllamaUnavailableError("Ollama is unavailable") from exc
        if response.status_code != 200:
            return False
        try:
            models = response.json().get("models", [])
        except ValueError:
            return False
        names = {
            str(model.get("name", ""))
            for model in models
            if isinstance(model, dict)
        }
        if self.model in names:
            return True
        return any(name.split(":", 1)[0] == self.model for name in names)

    def _chat_body(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None,
        json_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "keep_alive": self.settings.llm_keep_alive,
            "options": {
                "temperature": (
                    self.settings.llm_temperature
                    if temperature is None
                    else temperature
                ),
                "num_ctx": self.settings.llm_context_window,
                "num_predict": self.settings.llm_max_output_tokens,
            },
        }
        if json_schema is not None:
            body["format"] = json_schema
        return body

    async def _chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None,
        json_schema: dict[str, Any] | None = None,
    ) -> httpx.Response:
        self._check_context(system_prompt, user_prompt)
        async with self._semaphore:
            try:
                return await self.client.post(
                    "/api/chat",
                    json=self._chat_body(
                        system_prompt,
                        user_prompt,
                        temperature,
                        json_schema,
                    ),
                )
            except httpx.TimeoutException as exc:
                raise InferenceTimeoutError("Ollama inference timed out") from exc
            except httpx.RequestError as exc:
                raise ConnectionFailureError(
                    "Unable to connect to Ollama"
                ) from exc

    def _parse_chat_response(
        self,
        response: httpx.Response,
    ) -> dict[str, Any]:
        if response.status_code == 404:
            raise ModelUnavailableError("Configured model is unavailable")
        if response.status_code in {401, 403}:
            raise OllamaUnavailableError("Ollama rejected the request")
        if response.status_code >= 500:
            raise OllamaUnavailableError("Ollama service error")
        if response.status_code >= 400:
            raise InvalidResponseError("Ollama returned an invalid request")
        try:
            data = response.json()
        except ValueError as exc:
            raise InvalidJSONError("Ollama returned invalid JSON") from exc
        if not isinstance(data, dict):
            raise InvalidResponseError("Ollama returned an invalid response")
        return data

    async def generate_text(self, request: TextRequest) -> GenerationResponse:
        started = time.monotonic()
        last_error: Exception | None = None
        audit_logger.info(
            "llm_inference_started",
            provider="ollama",
            model=self.model,
            mode="text",
            correlation_id=request.correlation_id,
        )
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                response = await self._chat(
                    request.system_prompt,
                    request.user_prompt,
                    request.temperature,
                )
                data = self._parse_chat_response(response)
                message = data.get("message")
                content = message.get("content") if isinstance(message, dict) else None
                if not isinstance(content, str) or not content.strip():
                    raise InvalidResponseError("Ollama returned empty content")
                if data.get("done_reason") == "length":
                    raise InvalidResponseError("Ollama response was truncated")
                response_value = GenerationResponse(
                    content=content,
                    model=str(data.get("model") or self.model),
                    provider="ollama",
                    input_tokens=data.get("prompt_eval_count"),
                    output_tokens=data.get("eval_count"),
                    duration_seconds=time.monotonic() - started,
                    completion_reason=data.get("done_reason"),
                )
                llm_requests_total.labels("ollama", "text", "success").inc()
                llm_request_duration_seconds.labels("ollama", "text").observe(
                    response_value.duration_seconds or 0
                )
                if response_value.input_tokens is not None:
                    llm_input_tokens.labels("ollama").inc(
                        response_value.input_tokens
                    )
                if response_value.output_tokens is not None:
                    llm_output_tokens.labels("ollama").inc(
                        response_value.output_tokens
                    )
                audit_logger.info(
                    "llm_inference_completed",
                    provider="ollama",
                    model=response_value.model,
                    mode="text",
                    correlation_id=request.correlation_id,
                    duration_seconds=response_value.duration_seconds,
                    input_tokens=response_value.input_tokens,
                    output_tokens=response_value.output_tokens,
                    retry_attempt=attempt,
                    status="success",
                )
                return response_value
            except (
                OllamaUnavailableError,
                ConnectionFailureError,
                InferenceTimeoutError,
            ) as exc:
                last_error = exc
                llm_retries_total.labels("ollama", exc.__class__.__name__).inc()
                audit_logger.info(
                    "llm_inference_retry",
                    provider="ollama",
                    model=self.model,
                    retry_attempt=attempt + 1,
                    failure_category=exc.__class__.__name__,
                    correlation_id=request.correlation_id,
                )
                if attempt >= self.settings.llm_max_retries:
                    break
                await asyncio.sleep(0.1 * (2**attempt))
            except (InvalidResponseError, InvalidJSONError, ModelUnavailableError):
                raise
        raise RetryExhaustedError("Ollama inference retries exhausted") from last_error

    async def generate_structured(
        self,
        request: StructuredRequest[T],
    ) -> StructuredResponse[T]:
        schema = request.output_model.model_json_schema()
        started = time.monotonic()
        last_error: Exception | None = None
        audit_logger.info(
            "llm_inference_started",
            provider="ollama",
            model=self.model,
            mode="structured",
            correlation_id=request.correlation_id,
        )
        corrective_system = (
            request.system_prompt
            + "\nReturn only valid JSON matching the supplied schema. "
            "Do not invent missing facts."
        )
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                response = await self._chat(
                    corrective_system,
                    request.user_prompt,
                    request.temperature,
                    schema,
                )
                data = self._parse_chat_response(response)
                message = data.get("message")
                content = message.get("content") if isinstance(message, dict) else None
                if not isinstance(content, str) or not content.strip():
                    raise InvalidResponseError("Ollama returned empty content")
                if data.get("done_reason") == "length":
                    raise InvalidResponseError("Ollama response was truncated")
                try:
                    parsed = json.loads(content)
                except json.JSONDecodeError as exc:
                    raise InvalidJSONError(
                        "Generated content is not valid JSON"
                    ) from exc
                try:
                    value = request.output_model.model_validate(parsed)
                except ValidationError as exc:
                    raise SchemaValidationError(
                        "Generated content failed schema validation"
                    ) from exc
                response_value = StructuredResponse(
                    value=value,
                    model=str(data.get("model") or self.model),
                    provider="ollama",
                    input_tokens=data.get("prompt_eval_count"),
                    output_tokens=data.get("eval_count"),
                    duration_seconds=time.monotonic() - started,
                    completion_reason=data.get("done_reason"),
                )
                llm_requests_total.labels("ollama", "structured", "success").inc()
                llm_request_duration_seconds.labels(
                    "ollama",
                    "structured",
                ).observe(response_value.duration_seconds or 0)
                if response_value.input_tokens is not None:
                    llm_input_tokens.labels("ollama").inc(
                        response_value.input_tokens
                    )
                if response_value.output_tokens is not None:
                    llm_output_tokens.labels("ollama").inc(
                        response_value.output_tokens
                    )
                audit_logger.info(
                    "llm_inference_completed",
                    provider="ollama",
                    model=response_value.model,
                    mode="structured",
                    correlation_id=request.correlation_id,
                    duration_seconds=response_value.duration_seconds,
                    input_tokens=response_value.input_tokens,
                    output_tokens=response_value.output_tokens,
                    retry_attempt=attempt,
                    status="success",
                )
                return response_value
            except (
                OllamaUnavailableError,
                ConnectionFailureError,
                InferenceTimeoutError,
            ) as exc:
                last_error = exc
                audit_logger.info(
                    "llm_inference_retry",
                    provider="ollama",
                    model=self.model,
                    retry_attempt=attempt + 1,
                    failure_category=exc.__class__.__name__,
                    correlation_id=request.correlation_id,
                )
                if attempt >= self.settings.llm_max_retries:
                    break
                await asyncio.sleep(0.1 * (2**attempt))
            except (InvalidJSONError, SchemaValidationError) as exc:
                last_error = exc
                audit_logger.info(
                    "llm_inference_retry",
                    provider="ollama",
                    model=self.model,
                    retry_attempt=attempt + 1,
                    failure_category=exc.__class__.__name__,
                    correlation_id=request.correlation_id,
                )
                if attempt >= self.settings.llm_max_retries:
                    break
                await asyncio.sleep(0.1 * (2**attempt))
            except (InvalidResponseError, ModelUnavailableError):
                raise
        raise RetryExhaustedError(
            "Structured inference retries exhausted"
        ) from last_error

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()
