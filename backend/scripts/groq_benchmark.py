import asyncio
import json
import time
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from groq import AsyncGroq
from pydantic import BaseModel, ConfigDict, Field


class SyntheticStructuredResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    target_role: str = Field(min_length=1, max_length=200)
    verified_status: Literal["synthetic", "verified"]


async def main() -> int:
    root = Path(__file__).resolve().parents[2]
    settings = dotenv_values(root / ".env")
    api_key = settings.get("GROQ_API_KEY")
    if not api_key:
        print("GROQ_API_KEY is not configured locally.")
        return 2

    client = AsyncGroq(api_key=api_key)
    try:
        models = await client.models.list()
        available = {model.id for model in models.data}
        candidates = [
            model
            for model in (
                "openai/gpt-oss-20b",
                "openai/gpt-oss-120b",
            )
            if model in available
        ]
        print(
            json.dumps(
                {
                    "available_models": sorted(available),
                    "benchmark_models": candidates,
                },
                indent=2,
            )
        )
        results = []
        for model in candidates:
            started = time.monotonic()
            try:
                response = await client.chat.completions.create(
                    model=model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "Return only JSON. Use synthetic data only."
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                "Return name Synthetic Candidate, target role "
                                "Senior Python Engineer, verified status synthetic."
                            ),
                        },
                    ],
                    response_format={
                        "type": "json_schema",
                        "json_schema": {
                            "name": "SyntheticStructuredResult",
                            "strict": True,
                            "schema": SyntheticStructuredResult.model_json_schema(),
                        },
                    },
                    max_completion_tokens=128,
                    temperature=0.2,
                )
                parsed = SyntheticStructuredResult.model_validate_json(
                    response.choices[0].message.content or "{}"
                )
                usage = response.usage
                results.append(
                    {
                        "model": model,
                        "status": "validated",
                        "duration_seconds": round(
                            time.monotonic() - started,
                            3,
                        ),
                        "input_tokens": (
                            usage.prompt_tokens if usage else None
                        ),
                        "output_tokens": (
                            usage.completion_tokens if usage else None
                        ),
                        "finish_reason": response.choices[0].finish_reason,
                        "structured": parsed.model_dump(),
                    }
                )
            except Exception as exc:
                results.append(
                    {
                        "model": model,
                        "status": "failed",
                        "duration_seconds": round(
                            time.monotonic() - started,
                            3,
                        ),
                        "error_category": exc.__class__.__name__,
                    }
                )
        print(json.dumps(results, indent=2))
        return 0
    finally:
        await client.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
