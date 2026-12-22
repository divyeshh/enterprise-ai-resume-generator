import os
from pathlib import Path

import pytest
from dotenv import dotenv_values
from groq import AsyncGroq
from pydantic import BaseModel, ConfigDict


class SyntheticLiveResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    status: str


@pytest.mark.live
@pytest.mark.anyio
async def test_live_groq_structured_output() -> None:
    if os.getenv("LIVE_GROQ_TEST") != "1":
        pytest.skip("Set LIVE_GROQ_TEST=1 to run live Groq")
    key = dotenv_values(
        Path(__file__).resolve().parents[2] / ".env"
    ).get("GROQ_API_KEY")
    if not key:
        pytest.skip("GROQ_API_KEY is not configured locally")
    client = AsyncGroq(api_key=key)
    try:
        models = await client.models.list()
        ids = {model.id for model in models.data}
        assert "openai/gpt-oss-20b" in ids
        response = await client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {"role": "system", "content": "Return only JSON."},
                {
                    "role": "user",
                    "content": (
                        "Synthetic name is Synthetic Candidate "
                        "and status is verified."
                    ),
                },
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "SyntheticLiveResult",
                    "strict": True,
                    "schema": SyntheticLiveResult.model_json_schema(),
                },
            },
            max_completion_tokens=64,
            temperature=0.2,
        )
        parsed = SyntheticLiveResult.model_validate_json(
            response.choices[0].message.content or "{}"
        )
        assert parsed.name == "Synthetic Candidate"
        assert parsed.status == "verified"
    finally:
        await client.close()
