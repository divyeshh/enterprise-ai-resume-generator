import asyncio
import json
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from app.llm.base import LLMProvider
from app.llm.exceptions import (
    InferenceTimeoutError,
    InvalidJSONError,
    InvalidResponseError,
)
from app.llm.schemas import (
    GenerationResponse,
    StructuredRequest,
    StructuredResponse,
    TextRequest,
)

T = TypeVar("T", bound=BaseModel)


class MockLLMProvider(LLMProvider[T], Generic[T]):
    """Explicit deterministic provider for tests and no-network demos."""

    def __init__(
        self,
        *,
        text_response: str = "Deterministic mock response.",
        structured_responses: list[str] | None = None,
        model: str = "mock-model",
        timeout: bool = False,
        failure: bool = False,
    ) -> None:
        self.text_response = text_response
        self.structured_responses = structured_responses or []
        self.model = model
        self.provider_name = "mock"
        self.timeout = timeout
        self.failure = failure

    async def generate_text(self, request: TextRequest) -> GenerationResponse:
        await asyncio.sleep(0)
        if self.timeout:
            raise InferenceTimeoutError("Mock inference timed out")
        if self.failure:
            raise InvalidResponseError("Mock provider failure")
        return GenerationResponse(
            content=self.text_response,
            model=self.model,
            provider="mock",
            duration_seconds=0.0,
            completion_reason="stop",
            metadata={"mock": True},
        )

    async def generate_structured(
        self,
        request: StructuredRequest[T],
    ) -> StructuredResponse[T]:
        await asyncio.sleep(0)
        if self.timeout:
            raise InferenceTimeoutError("Mock inference timed out")
        if self.failure:
            raise InvalidResponseError("Mock provider failure")
        if not self.structured_responses:
            raise InvalidJSONError("Mock structured response is missing")
        raw = self.structured_responses.pop(0)
        try:
            data: Any = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InvalidJSONError("Mock response is not valid JSON") from exc
        try:
            value = request.output_model.model_validate(data)
        except Exception as exc:
            raise InvalidResponseError(
                "Mock response failed schema validation"
            ) from exc
        return StructuredResponse(
            value=value,
            model=self.model,
            provider="mock",
            duration_seconds=0.0,
            completion_reason="stop",
            metadata={"mock": True},
        )

    async def provider_available(self) -> bool:
        return True

    async def model_available(self) -> bool:
        return True

    async def close(self) -> None:
        return None
