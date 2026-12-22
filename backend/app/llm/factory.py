import json
import os

from fastapi import Request

from app.core.config import Settings
from app.llm.base import LLMProvider
from app.llm.groq_provider import GroqProvider
from app.llm.mock_provider import MockLLMProvider
from app.llm.ollama_provider import OllamaProvider


def create_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "mock":
        raw_responses = os.getenv("MOCK_LLM_STRUCTURED_RESPONSES")
        structured_responses = (
            json.loads(raw_responses) if raw_responses else []
        )
        return MockLLMProvider(
            model="mock-model",
            structured_responses=structured_responses,
        )
    if settings.llm_provider == "ollama":
        return OllamaProvider(settings)
    if settings.llm_provider == "groq":
        return GroqProvider(settings)
    raise ValueError("Unsupported LLM provider")


def get_llm_provider(request: Request) -> LLMProvider:
    return request.app.state.llm_provider
