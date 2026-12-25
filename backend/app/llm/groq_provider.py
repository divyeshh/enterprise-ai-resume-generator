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
    ContextBudgetExceededError,
    InvalidJSONError,
    InvalidResponseError,
    ProviderRefusalError,
    RetryExhaustedError,
    SchemaValidationError,
    TruncatedOutputError,
)
from app.llm.schemas import (
    GenerationResponse,
    StructuredRequest,
    StructuredResponse,
    TextRequest,
)
from app.observability.metrics import (
    llm_failures_total,
    llm_input_tokens,
    llm_outbound_requests_total,
    llm_output_tokens,
    llm_rate_limit_events,
    llm_repair_attempts_total,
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
        self._semaphore = asyncio.Semaphore(settings.llm_max_concurrent_requests)
        key = (
            settings.groq_api_key.get_secret_value() if settings.groq_api_key else None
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
        max_output_tokens: int | None = None,
    ):
        if self.client is None:
            raise AuthenticationError("GROQ_API_KEY is not configured")
        async with self._semaphore:
            llm_outbound_requests_total.labels(
                "groq",
                "structured" if response_format is not None else "text",
                "attempted",
            ).inc()
            kwargs: dict = {
                "model": self.model,
                "messages": messages,
                "temperature": self.settings.llm_temperature,
                "max_completion_tokens": (
                    max_output_tokens or self.settings.llm_max_output_tokens
                ),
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
                llm_outbound_requests_total.labels(
                    "groq",
                    "text",
                    "success",
                ).inc()
                llm_request_duration_seconds.labels("groq", "text").observe(
                    response_value.duration_seconds or 0
                )
                if response_value.input_tokens is not None:
                    llm_input_tokens.labels("groq").inc(response_value.input_tokens)
                if response_value.output_tokens is not None:
                    llm_output_tokens.labels("groq").inc(response_value.output_tokens)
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
                    float(retry_after) if retry_after else 0.5 * (2**attempt)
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
        llm_outbound_requests_total.labels(
            "groq",
            "text",
            "failure",
        ).inc()
        raise RetryExhaustedError("Groq inference retries exhausted") from last_error

    async def generate_structured(
        self,
        request: StructuredRequest[T],
    ) -> StructuredResponse[T]:
        estimated_input_chars = len(request.system_prompt) + len(request.user_prompt)
        if estimated_input_chars > self.settings.llm_context_window * 4:
            raise ContextBudgetExceededError(
                "Structured request exceeds the configured context budget"
            )
        schema = request.output_model.model_json_schema()
        schema_name = request.output_model.__name__.lower().replace("_", "-")
        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": False,
                "schema": schema,
            },
        }
        started = time.monotonic()
        last_error: Exception | None = None
        repair_hint = ""
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                system_content = (
                    request.system_prompt
                    + "\nReturn only valid JSON matching this JSON Schema:\n"
                    f"{json.dumps(schema, ensure_ascii=True)}\n"
                    "Do not invent facts."
                )
                if repair_hint:
                    system_content += (
                        "\nPrevious response failed validation. "
                        f"{repair_hint} Regenerate the complete corrected JSON."
                    )
                response = await asyncio.wait_for(
                    self._create(
                        [
                            {
                                "role": "system",
                                "content": system_content,
                            },
                            {"role": "user", "content": request.user_prompt},
                        ],
                        response_format=response_format,
                        max_output_tokens=request.max_output_tokens,
                    ),
                    timeout=self.settings.llm_timeout,
                )
                content = response.choices[0].message.content
                refusal = getattr(response.choices[0].message, "refusal", None)
                if refusal:
                    raise ProviderRefusalError(
                        "Groq refused the structured generation request"
                    )
                if not content:
                    raise InvalidResponseError("Groq returned empty content")
                finish_reason = response.choices[0].finish_reason
                if finish_reason == "length":
                    raise TruncatedOutputError(
                        "Groq response was truncated before completion"
                    )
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
                reasoning_tokens = None
                input_tokens = None
                output_tokens = None
                if usage:
                    input_tokens = (
                        usage.prompt_tokens
                        if hasattr(usage, "prompt_tokens")
                        else usage.get("prompt_tokens")
                        if isinstance(usage, dict)
                        else None
                    )
                    output_tokens = (
                        usage.completion_tokens
                        if hasattr(usage, "completion_tokens")
                        else usage.get("completion_tokens")
                        if isinstance(usage, dict)
                        else None
                    )
                if usage:
                    completion_details = getattr(
                        usage,
                        "completion_tokens_details",
                        None,
                    )
                    if completion_details is not None:
                        reasoning_tokens = getattr(
                            completion_details,
                            "reasoning_tokens",
                            None,
                        )
                    elif isinstance(usage, dict):
                        details = usage.get("completion_tokens_details") or {}
                        reasoning_tokens = details.get("reasoning_tokens")
                response_value = StructuredResponse(
                    value=value,
                    model=response.model or self.model,
                    provider="groq",
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    duration_seconds=time.monotonic() - started,
                    completion_reason=finish_reason,
                    metadata={
                        "reasoning_tokens": reasoning_tokens,
                        "retry_count": attempt,
                        "finish_reason": finish_reason,
                        "response_format": "json_schema",
                        "schema_name": schema_name,
                        "outbound_request_count": attempt + 1,
                        "repair_attempt_count": attempt,
                        "http_status": 200,
                        "provider_error_category": "none",
                        "prompt_chars": (
                            len(request.system_prompt) + len(request.user_prompt)
                        ),
                        "schema_chars": len(json.dumps(schema, ensure_ascii=True)),
                        "configured_completion_budget": (
                            request.max_output_tokens
                            or self.settings.llm_max_output_tokens
                        ),
                    },
                )
                llm_outbound_requests_total.labels(
                    "groq",
                    "structured",
                    "success",
                ).inc()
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
                    llm_input_tokens.labels("groq").inc(response_value.input_tokens)
                if response_value.output_tokens is not None:
                    llm_output_tokens.labels("groq").inc(response_value.output_tokens)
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
                    float(retry_after) if retry_after else 0.5 * (2**attempt)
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
                llm_repair_attempts_total.labels(
                    "groq",
                    exc.__class__.__name__,
                ).inc()
                repair_hint = (
                    "Return valid JSON only."
                    if isinstance(exc, InvalidJSONError)
                    else (
                        "Return JSON that exactly matches the required Pydantic schema."
                    )
                )
                if attempt >= self.settings.llm_max_retries:
                    break
                llm_retries_total.labels("groq", exc.__class__.__name__).inc()
                await asyncio.sleep(0.5 * (2**attempt))
            except (AuthenticationError, NotFoundError) as exc:
                llm_requests_total.labels("groq", "structured", "failure").inc()
                llm_outbound_requests_total.labels(
                    "groq",
                    "structured",
                    "failure",
                ).inc()
                llm_failures_total.labels(
                    "groq",
                    "structured",
                    "authentication_or_model",
                ).inc()
                raise InvalidResponseError(
                    "Groq authentication or model configuration failed"
                ) from exc
            except TruncatedOutputError as exc:
                last_error = exc
                repair_hint = (
                    "Output was truncated. Reduce detail and return the complete JSON."
                )
                if attempt >= self.settings.llm_max_retries:
                    break
                llm_retries_total.labels("groq", "truncated").inc()
                await asyncio.sleep(0.5 * (2**attempt))
            except ProviderRefusalError as exc:
                llm_requests_total.labels("groq", "structured", "failure").inc()
                llm_failures_total.labels(
                    "groq",
                    "structured",
                    "provider_refusal",
                ).inc()
                raise exc
            except APIStatusError as exc:
                llm_requests_total.labels("groq", "structured", "failure").inc()
                status_code = getattr(exc, "status_code", None)
                body = getattr(exc, "body", None)
                provider_code = (
                    body.get("error", {}).get("code")
                    if isinstance(body, dict)
                    else None
                )
                category = (
                    "server_error"
                    if status_code and 500 <= status_code < 600
                    else "provider_status"
                )
                exc.http_status = status_code
                exc.provider_error_code = provider_code
                exc.provider_error_category = category
                llm_failures_total.labels(
                    "groq",
                    "structured",
                    category,
                ).inc()
                if status_code and 500 <= status_code < 600:
                    last_error = exc
                    if attempt >= self.settings.llm_max_retries:
                        break
                    llm_retries_total.labels("groq", "http_5xx").inc()
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                raised = InvalidResponseError(
                    "Groq rejected the structured request"
                    + (f" (HTTP {status_code})" if status_code else "")
                )
                raised.http_status = status_code
                raised.provider_error_code = provider_code
                raised.provider_error_category = category
                raise raised from exc
            except InvalidResponseError as exc:
                llm_requests_total.labels("groq", "structured", "failure").inc()
                llm_failures_total.labels(
                    "groq",
                    "structured",
                    "invalid_response",
                ).inc()
                raise exc
        llm_requests_total.labels("groq", "structured", "failure").inc()
        if isinstance(
            last_error,
            (InvalidJSONError, SchemaValidationError, TruncatedOutputError),
        ):
            last_error.outbound_request_count = attempt + 1
            last_error.retry_count = attempt
            llm_failures_total.labels(
                "groq",
                "structured",
                "schema_or_output",
            ).inc()
            raise last_error
        raise RetryExhaustedError(
            "Groq structured inference retries exhausted"
        ) from last_error
