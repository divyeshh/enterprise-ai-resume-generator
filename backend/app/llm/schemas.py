from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class TextRequest:
    system_prompt: str
    user_prompt: str
    temperature: float | None = None
    correlation_id: str | None = None


@dataclass(frozen=True)
class StructuredRequest(Generic[T]):
    system_prompt: str
    user_prompt: str
    output_model: type[T]
    temperature: float | None = None
    correlation_id: str | None = None
    max_output_tokens: int | None = None


@dataclass(frozen=True)
class GenerationResponse:
    content: str
    model: str
    provider: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    duration_seconds: float | None = None
    completion_reason: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class StructuredResponse(Generic[T]):
    value: T
    model: str
    provider: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    duration_seconds: float | None = None
    completion_reason: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
