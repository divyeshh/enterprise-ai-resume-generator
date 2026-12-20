import asyncio

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.llm.exceptions import LLMError
from app.llm.factory import create_llm_provider
from app.llm.schemas import StructuredRequest, TextRequest


class SyntheticCandidateExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    target_role: str = Field(min_length=1, max_length=300)
    skills: list[str] = Field(min_length=1, max_length=20)


async def main() -> int:
    settings = get_settings()
    if settings.llm_provider != "ollama":
        print("Live demo requires LLM_PROVIDER=ollama.")
        return 2

    provider = create_llm_provider(settings)
    try:
        if not await provider.provider_available():
            print("Ollama is unavailable.")
            return 1
        if not await provider.model_available():
            print(f"Configured model is unavailable: {settings.llm_model}")
            return 1

        text = await provider.generate_text(
            TextRequest(
                system_prompt="You are a concise technical assistant.",
                user_prompt=(
                    "In one sentence, describe why Python is useful "
                    "for API development."
                ),
            )
        )
        print(f"Provider: {text.provider}")
        print(f"Model: {text.model}")
        print(f"Duration: {text.duration_seconds:.3f}s")
        input_tokens = text.input_tokens
        output_tokens = text.output_tokens
        print(
            "Tokens:"
            f" input={input_tokens if input_tokens is not None else 'unknown'}"
            f" output={output_tokens if output_tokens is not None else 'unknown'}"
        )
        print(f"Text: {text.content}")

        structured = await provider.generate_structured(
            StructuredRequest(
                system_prompt=(
                    "Extract only factual fields present "
                    "in the synthetic text."
                ),
                user_prompt=(
                    "Synthetic Candidate is a software engineer targeting "
                    "Senior Python Engineer roles. Skills include Python, "
                    "FastAPI and PostgreSQL."
                ),
                output_model=SyntheticCandidateExtraction,
            )
        )
        print("Structured JSON:")
        print(structured.value.model_dump_json(indent=2))
        print(
            "Structured duration:"
            f" {structured.duration_seconds:.3f}s"
        )
        return 0
    except LLMError as exc:
        print(f"Live inference failed: {exc}")
        return 1
    finally:
        await provider.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
