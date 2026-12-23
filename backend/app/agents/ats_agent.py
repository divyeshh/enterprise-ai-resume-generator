import json
import time

from app.agents.base import BaseAgent
from app.agents.inputs import ATSOptimizerInput
from app.agents.privacy import minimize_profile_for_external_provider
from app.agents.prompts import ATS_SYSTEM
from app.agents.schemas import AgentExecutionMetadata, ATSAnalysis
from app.llm.exceptions import LLMError
from app.llm.schemas import StructuredRequest
from app.observability.metrics import (
    agent_duration_seconds,
    agent_invocations_total,
)
from app.services.ats_consistency import (
    add_three_score_assessment,
    build_deterministic_ats,
    validate_ats_analysis,
)


class ATSOptimizerAgent(BaseAgent[ATSOptimizerInput, ATSAnalysis]):
    name = "ats_optimizer"

    async def execute(
        self,
        input_data: ATSOptimizerInput,
        correlation_id: str,
    ) -> tuple[ATSAnalysis, AgentExecutionMetadata]:
        compact = {
            "profile": minimize_profile_for_external_provider(input_data.profile),
            "profile_analysis": input_data.profile_analysis,
            "job_description": input_data.job_description,
            "retrieved_guidance": input_data.retrieved_guidance or {},
        }
        started = time.monotonic()
        try:
            response = await self.provider.generate_structured(
                StructuredRequest(
                    system_prompt=ATS_SYSTEM,
                    user_prompt=json.dumps(compact, ensure_ascii=False),
                    output_model=ATSAnalysis,
                    correlation_id=correlation_id,
                    max_output_tokens=2048,
                )
            )
            analysis = validate_ats_analysis(response.value, input_data.profile)
            provider = response.provider
            model = response.model
            duration = response.duration_seconds or time.monotonic() - started
            input_tokens = response.input_tokens
            output_tokens = response.output_tokens
            retry_count = int(response.metadata.get("retry_count", 0))
            finish_reason = response.completion_reason
            reasoning_tokens = response.metadata.get("reasoning_tokens")
        except LLMError:
            analysis = build_deterministic_ats(
                input_data.profile,
                input_data.job_description,
            )
            provider = getattr(self.provider, "provider_name", "groq")
            model = getattr(self.provider, "model", "openai/gpt-oss-20b")
            duration = time.monotonic() - started
            input_tokens = None
            output_tokens = None
            retry_count = 0
            finish_reason = "deterministic_fallback"
            reasoning_tokens = None
        analysis = add_three_score_assessment(
            analysis,
            input_data.profile,
            input_data.profile_analysis,
            input_data.job_description,
        )
        result_metadata = AgentExecutionMetadata(
            agent=self.name,
            provider=provider,
            model=model,
            duration_seconds=duration,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            retry_count=retry_count,
            finish_reason=finish_reason,
            reasoning_tokens=reasoning_tokens,
            outbound_request_count=(
                int(response.metadata.get("outbound_request_count", 1))
                if "response" in locals()
                else 0
            ),
            repair_attempt_count=(
                int(response.metadata.get("repair_attempt_count", 0))
                if "response" in locals()
                else 0
            ),
        )
        agent_duration_seconds.labels(self.name).observe(
            result_metadata.duration_seconds
        )
        agent_invocations_total.labels(self.name, "success").inc()
        return analysis, result_metadata
