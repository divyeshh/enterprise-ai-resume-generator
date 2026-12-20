from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from pydantic import BaseModel

from app.agents.schemas import AgentExecutionMetadata
from app.llm.base import LLMProvider

TInput = TypeVar("TInput", bound=BaseModel)
TOutput = TypeVar("TOutput", bound=BaseModel)


class BaseAgent(ABC, Generic[TInput, TOutput]):
    name: str

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    @abstractmethod
    async def execute(
        self,
        input_data: TInput,
        correlation_id: str,
    ) -> tuple[TOutput, AgentExecutionMetadata]:
        raise NotImplementedError
