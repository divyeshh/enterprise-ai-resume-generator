import json
import time

from pydantic import BaseModel, ConfigDict, Field

from app.agents.base import BaseAgent
from app.agents.inputs import ResumeWriterInput
from app.agents.privacy import minimize_profile_for_external_provider
from app.agents.prompts import WRITER_SYSTEM
from app.agents.schemas import AgentExecutionMetadata
from app.llm.schemas import StructuredRequest
from app.observability.metrics import (
    agent_duration_seconds,
    agent_invocations_total,
)
from app.schemas.candidate import CandidateProfileData
from app.schemas.resume import ResumeDocument, SkillCategory


class SummaryOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    professional_summary: str = Field(min_length=1, max_length=4000)


class ResumeWriterAgent(BaseAgent[ResumeWriterInput, ResumeDocument]):
    name = "resume_writer"

    async def execute(
        self,
        input_data: ResumeWriterInput,
        correlation_id: str,
    ) -> tuple[ResumeDocument, AgentExecutionMetadata]:
        profile = minimize_profile_for_external_provider(input_data.profile)
        source_profile = CandidateProfileData.model_validate(input_data.profile)
        career = profile.get("career_preferences", {})
        compact = {
            "target_role": career.get("target_role"),
            "supported_summary": source_profile.professional_summary,
            "technical_skills": source_profile.technical_skills,
            "profile_analysis": input_data.profile_analysis,
            "ats_analysis": input_data.ats_analysis,
            "reviewer_feedback": input_data.reviewer_feedback,
            "retrieved_guidance": input_data.retrieved_guidance or {},
        }
        started = time.monotonic()
        response = await self.provider.generate_structured(
            StructuredRequest(
                system_prompt=WRITER_SYSTEM,
                user_prompt=json.dumps(compact, ensure_ascii=False),
                output_model=SummaryOutput,
                correlation_id=correlation_id,
                max_output_tokens=2048,
            )
        )
        source_achievements = [
            achievement.description for achievement in source_profile.achievements
        ]
        source_skill_categories = [
            SkillCategory(category=category, skills=skills)
            for category, skills in source_profile.technical_skills.items()
        ]
        document = ResumeDocument(
            contact=source_profile.contact,
            target_role=(career.get("target_role") or "General Professional"),
            professional_summary=source_profile.professional_summary,
            technical_skills=source_skill_categories,
            employment=source_profile.employment,
            education=source_profile.education,
            certifications=source_profile.certifications,
            projects=source_profile.projects,
            achievements=source_achievements,
            additional_sections=[],
        )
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
        )
        agent_duration_seconds.labels(self.name).observe(
            result_metadata.duration_seconds
        )
        agent_invocations_total.labels(self.name, "success").inc()
        return document, result_metadata
