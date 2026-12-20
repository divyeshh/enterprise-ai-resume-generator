from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from pydantic import BaseModel

from app.llm.schemas import (
    GenerationResponse,
    StructuredRequest,
    StructuredResponse,
    TextRequest,
)

T = TypeVar("T", bound=BaseModel)


class LLMProvider(ABC, Generic[T]):
    @abstractmethod
    async def generate_text(self, request: TextRequest) -> GenerationResponse:
        raise NotImplementedError

    @abstractmethod
    async def generate_structured(
        self,
        request: StructuredRequest[T],
    ) -> StructuredResponse[T]:
        raise NotImplementedError

    @abstractmethod
    async def provider_available(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def model_available(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def close(self) -> None:
        raise NotImplementedError
