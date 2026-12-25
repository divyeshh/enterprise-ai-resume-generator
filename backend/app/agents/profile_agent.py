import json
import time

from app.agents.base import BaseAgent
from app.agents.inputs import ProfileAnalyzerInput
from app.agents.privacy import minimize_profile_for_external_provider
from app.agents.prompts import PROFILE_SYSTEM
from app.agents.schemas import AgentExecutionMetadata, ProfileAnalysis
from app.llm.exceptions import SchemaValidationError
from app.llm.schemas import StructuredRequest
from app.observability.metrics import (
    agent_duration_seconds,
    agent_invocations_total,
)
from app.services.evidence import (
    build_evidence_manifest,
    calculate_experience_years,
)


class ProfileAnalyzerAgent(BaseAgent[ProfileAnalyzerInput, ProfileAnalysis]):
    name = "profile_analyzer"

    async def execute(
        self,
        input_data: ProfileAnalyzerInput,
        correlation_id: str,
    ) -> tuple[ProfileAnalysis, AgentExecutionMetadata]:
        agent_duration_seconds.labels(self.name)
        profile = minimize_profile_for_external_provider(input_data.profile)
        employment = profile.get("employment", [])
        experience_years = calculate_experience_years(employment)
        compact = {
            "evidence_manifest": build_evidence_manifest(input_data.profile),
            "languages": profile.get("languages", []),
            "deterministic_experience_years": experience_years,
        }
        started = time.monotonic()
        try:
            response = await self.provider.generate_structured(
                StructuredRequest(
                    system_prompt=PROFILE_SYSTEM,
                    user_prompt=json.dumps(compact, ensure_ascii=False),
                    output_model=ProfileAnalysis,
                    correlation_id=correlation_id,
                    max_output_tokens=2048,
                )
            )
        except SchemaValidationError as exc:
            level = "senior" if experience_years >= 7 else (
                "mid" if experience_years >= 3 else "entry"
            )
            result = ProfileAnalysis(
                technical_skills=[
                    {"category": category, "skills": skills}
                    for category, skills in profile.get("technical_skills", {}).items()
                ],
                experience_years=experience_years,
                experience_level=level,
                missing_or_inconsistent=[
                    "Profile analysis used a years-based seniority estimate after "
                    "the provider response failed validation."
                ],
            )
            metadata = AgentExecutionMetadata(
                agent=self.name,
                provider=getattr(self.provider, "provider_name", "unknown"),
                model=getattr(self.provider, "model", "unknown"),
                duration_seconds=time.monotonic() - started,
                finish_reason="deterministic_fallback",
                provider_error_category="schema_validation",
                outbound_request_count=exc.outbound_request_count,
                retry_count=exc.retry_count,
            )
            agent_duration_seconds.labels(self.name).observe(metadata.duration_seconds)
            agent_invocations_total.labels(self.name, "fallback").inc()
            return result, metadata
        result_metadata = AgentExecutionMetadata(
            agent=self.name,
            provider=response.provider,
            model=response.model,
            duration_seconds=response.duration_seconds or time.monotonic() - started,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            retry_count=int(response.metadata.get("retry_count", 0)),
            finish_reason=response.completion_reason,
            reasoning_tokens=response.metadata.get("reasoning_tokens"),
            outbound_request_count=int(
                response.metadata.get("outbound_request_count", 1)
            ),
            repair_attempt_count=int(response.metadata.get("repair_attempt_count", 0)),
            http_status=response.metadata.get("http_status"),
            provider_error_code=response.metadata.get("provider_error_code"),
            provider_error_category=response.metadata.get("provider_error_category"),
        )
        agent_duration_seconds.labels(self.name).observe(
            result_metadata.duration_seconds
        )
        agent_invocations_total.labels(self.name, "success").inc()
        return response.value, result_metadata
