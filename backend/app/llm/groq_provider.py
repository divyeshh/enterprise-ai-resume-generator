import asyncio
import json
import time
from typing import Generic, TypeVar

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncGroq,
    AuthenticationError,
    NotFoundError,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.llm.base import LLMProvider
from app.llm.exceptions import (
    InvalidJSONError,
    InvalidResponseError,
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
    llm_rate_limit_events,
    llm_request_duration_seconds,
    llm_requests_total,
    llm_retries_total,
)

T = TypeVar("T", bound=BaseModel)


class GroqProvider(LLMProvider[T], Generic[T]):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model = settings.llm_model
        self.provider_name = "groq"
        self._semaphore = asyncio.Semaphore(
            settings.llm_max_concurrent_requests
        )
        key = (
            settings.groq_api_key.get_secret_value()
            if settings.groq_api_key
            else None
        )
        self.client = (
            AsyncGroq(
                api_key=key,
                base_url=settings.groq_base_url,
                timeout=settings.llm_timeout,
                max_retries=0,
            )
            if key
            else None
        )

    async def close(self) -> None:
        if self.client:
            await self.client.close()

    async def provider_available(self) -> bool:
        if self.client is None:
            return False
        try:
            await self.client.models.list()
            return True
        except (AuthenticationError, PermissionError, APIConnectionError):
            return False
        except Exception:
            return False

    async def model_available(self) -> bool:
        if self.client is None:
            return False
        try:
            models = await self.client.models.list()
        except Exception:
            return False
        ids = {model.id for model in models.data}
        return self.model in ids

    async def _create(
        self,
        messages: list[dict[str, str]],
        response_format: dict | None = None,
    ):
        if self.client is None:
            raise AuthenticationError("GROQ_API_KEY is not configured")
        async with self._semaphore:
            kwargs: dict = {
                "model": self.model,
                "messages": messages,
                "temperature": self.settings.llm_temperature,
                "max_completion_tokens": self.settings.llm_max_output_tokens,
            }
            if response_format is not None:
                kwargs["response_format"] = response_format
            return await self.client.chat.completions.create(**kwargs)

    async def generate_text(
        self,
        request: TextRequest,
    ) -> GenerationResponse:
        started = time.monotonic()
        last_error: Exception | None = None
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                response = await asyncio.wait_for(
                    self._create(
                        [
                            {"role": "system", "content": request.system_prompt},
                            {"role": "user", "content": request.user_prompt},
                        ],
                    ),
                    timeout=self.settings.llm_timeout,
                )
                message = response.choices[0].message
                content = message.content
                if not content:
                    raise InvalidResponseError("Groq returned empty content")
                usage = response.usage
                response_value = GenerationResponse(
                    content=content,
                    model=response.model or self.model,
                    provider="groq",
                    input_tokens=usage.prompt_tokens if usage else None,
                    output_tokens=usage.completion_tokens if usage else None,
                    duration_seconds=time.monotonic() - started,
                    completion_reason=response.choices[0].finish_reason,
                )
                llm_requests_total.labels("groq", "text", "success").inc()
                llm_request_duration_seconds.labels("groq", "text").observe(
                    response_value.duration_seconds or 0
                )
                if response_value.input_tokens is not None:
                    llm_input_tokens.labels("groq").inc(
                        response_value.input_tokens
                    )
                if response_value.output_tokens is not None:
                    llm_output_tokens.labels("groq").inc(
                        response_value.output_tokens
                    )
                return response_value
            except RateLimitError as exc:
                last_error = exc
                llm_rate_limit_events.labels("groq").inc()
                retry_after = getattr(
                    getattr(exc, "response", None),
                    "headers",
                    {},
                ).get("retry-after")
                if attempt >= self.settings.llm_max_retries:
                    break
                llm_retries_total.labels("groq", "rate_limit").inc()
                await asyncio.sleep(
                    float(retry_after)
                    if retry_after
                    else 0.5 * (2**attempt)
                )
            except (APITimeoutError, asyncio.TimeoutError) as exc:
                last_error = exc
                if attempt >= self.settings.llm_max_retries:
                    break
                llm_retries_total.labels("groq", exc.__class__.__name__).inc()
                await asyncio.sleep(0.5 * (2**attempt))
            except (AuthenticationError, NotFoundError) as exc:
                llm_requests_total.labels("groq", "text", "failure").inc()
                raise InvalidResponseError(
                    "Groq authentication or model configuration failed"
                ) from exc
            except (APIConnectionError, APIStatusError) as exc:
                last_error = exc
                if attempt >= self.settings.llm_max_retries:
                    break
                llm_retries_total.labels("groq", exc.__class__.__name__).inc()
                await asyncio.sleep(0.5 * (2**attempt))
            except InvalidResponseError:
                llm_requests_total.labels("groq", "text", "failure").inc()
                raise
        llm_requests_total.labels("groq", "text", "failure").inc()
        raise RetryExhaustedError("Groq inference retries exhausted") from last_error

    async def generate_structured(
        self,
        request: StructuredRequest[T],
    ) -> StructuredResponse[T]:
        schema = request.output_model.model_json_schema()
        response_format = {"type": "json_object"}
        started = time.monotonic()
        last_error: Exception | None = None
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                response = await asyncio.wait_for(
                    self._create(
                        [
                            {
                                "role": "system",
                                "content": (
                                    request.system_prompt
                                    + "\nReturn only valid JSON matching "
                                    "this JSON Schema:\n"
                                    f"{json.dumps(schema, ensure_ascii=True)}\n"
                                    "Do not invent facts."
                                ),
                            },
                            {"role": "user", "content": request.user_prompt},
                        ],
                        response_format=response_format,
                    ),
                    timeout=self.settings.llm_timeout,
                )
                content = response.choices[0].message.content
                if not content:
                    raise InvalidResponseError("Groq returned empty content")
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
                usage = response.usage
                response_value = StructuredResponse(
                    value=value,
                    model=response.model or self.model,
                    provider="groq",
                    input_tokens=usage.prompt_tokens if usage else None,
                    output_tokens=usage.completion_tokens if usage else None,
                    duration_seconds=time.monotonic() - started,
                    completion_reason=response.choices[0].finish_reason,
                )
                llm_requests_total.labels(
                    "groq",
                    "structured",
                    "success",
                ).inc()
                llm_request_duration_seconds.labels(
                    "groq",
                    "structured",
                ).observe(response_value.duration_seconds or 0)
                if response_value.input_tokens is not None:
                    llm_input_tokens.labels("groq").inc(
                        response_value.input_tokens
                    )
                if response_value.output_tokens is not None:
                    llm_output_tokens.labels("groq").inc(
                        response_value.output_tokens
                    )
                return response_value
            except RateLimitError as exc:
                last_error = exc
                llm_rate_limit_events.labels("groq").inc()
                if attempt >= self.settings.llm_max_retries:
                    break
                llm_retries_total.labels("groq", "rate_limit").inc()
                retry_after = getattr(
                    getattr(exc, "response", None),
                    "headers",
                    {},
                ).get("retry-after")
                await asyncio.sleep(
                    float(retry_after)
                    if retry_after
                    else 0.5 * (2**attempt)
                )
            except (
                APITimeoutError,
                asyncio.TimeoutError,
                APIConnectionError,
            ) as exc:
                last_error = exc
                if attempt >= self.settings.llm_max_retries:
                    break
                llm_retries_total.labels("groq", exc.__class__.__name__).inc()
                await asyncio.sleep(0.5 * (2**attempt))
            except (InvalidJSONError, SchemaValidationError) as exc:
                last_error = exc
                if attempt >= self.settings.llm_max_retries:
                    break
                llm_retries_total.labels("groq", exc.__class__.__name__).inc()
                await asyncio.sleep(0.5 * (2**attempt))
            except (AuthenticationError, NotFoundError) as exc:
                llm_requests_total.labels("groq", "structured", "failure").inc()
                raise InvalidResponseError(
                    "Groq authentication or model configuration failed"
                ) from exc
            except (APIStatusError, InvalidResponseError):
                llm_requests_total.labels("groq", "structured", "failure").inc()
                raise
        llm_requests_total.labels("groq", "structured", "failure").inc()
        raise RetryExhaustedError(
            "Groq structured inference retries exhausted"
        ) from last_error
