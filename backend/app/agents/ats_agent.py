import json
import time

from app.agents.base import BaseAgent
from app.agents.inputs import ATSOptimizerInput
from app.agents.privacy import minimize_profile_for_external_provider
from app.agents.prompts import ATS_SYSTEM
from app.agents.schemas import AgentExecutionMetadata, ATSAnalysis
from app.llm.schemas import StructuredRequest
from app.observability.metrics import (
    agent_duration_seconds,
    agent_invocations_total,
)
from app.services.ats_scoring import keyword_alignment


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
        response = await self.provider.generate_structured(
            StructuredRequest(
                system_prompt=ATS_SYSTEM,
                user_prompt=json.dumps(compact, ensure_ascii=False),
                output_model=ATSAnalysis,
                correlation_id=correlation_id,
            )
        )
        analysis = response.value
        supported = set(
            skill.lower()
            for skills in input_data.profile.get("technical_skills", {}).values()
            for skill in skills
        )
        cleaned_matched = [
            item
            for item in analysis.matched_requirements
            if item.requirement.lower() in supported
            or any(
                reference.source_id
                in {
                    str(entry.get("id"))
                    for entry in input_data.profile.get("employment", [])
                    + input_data.profile.get("projects", [])
                }
                for reference in item.evidence_references
            )
        ]
        matched_names = [item.requirement for item in cleaned_matched]
        score, explanation = keyword_alignment(
            analysis.required_skills,
            analysis.preferred_skills,
            matched_names,
        )
        analysis = analysis.model_copy(
            update={
                "matched_requirements": cleaned_matched,
                "alignment_score": score,
                "score_explanation": explanation,
            }
        )
        result_metadata = AgentExecutionMetadata(
            agent=self.name,
            provider=response.provider,
            model=response.model,
            duration_seconds=response.duration_seconds or time.monotonic() - started,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
        )
        agent_duration_seconds.labels(self.name).observe(
            result_metadata.duration_seconds
        )
        agent_invocations_total.labels(self.name, "success").inc()
        return analysis, result_metadata
