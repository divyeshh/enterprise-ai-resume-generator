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


class ResumeWriterOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    professional_headline: str = Field(min_length=1, max_length=300)
    professional_summary: str = Field(min_length=1, max_length=4000)
    priority_technical_skills: list[str] = Field(
        default_factory=list,
        max_length=100,
    )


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
            "employment": [
                entry.model_dump(mode="json") for entry in source_profile.employment
            ],
            "projects": [
                entry.model_dump(mode="json") for entry in source_profile.projects
            ],
            "education": [
                entry.model_dump(mode="json") for entry in source_profile.education
            ],
            "certifications": [
                entry.model_dump(mode="json") for entry in source_profile.certifications
            ],
            "achievements": [
                achievement.description for achievement in source_profile.achievements
            ],
            "ats_analysis": {
                key: input_data.ats_analysis.get(key)
                for key in (
                    "target_role",
                    "required_skills",
                    "preferred_skills",
                    "tailoring_recommendations",
                )
            },
            "reviewer_feedback": input_data.reviewer_feedback,
            "retrieved_guidance": input_data.retrieved_guidance or {},
        }
        started = time.monotonic()
        response = await self.provider.generate_structured(
            StructuredRequest(
                system_prompt=WRITER_SYSTEM,
                user_prompt=json.dumps(
                    compact, ensure_ascii=False, separators=(",", ":")
                ),
                output_model=ResumeWriterOutput,
                correlation_id=correlation_id,
                max_output_tokens=8192,
            )
        )
        source_achievements = [
            achievement.description for achievement in source_profile.achievements
        ]
        unsupported_certifications = any(
            isinstance(issue, dict)
            and str(issue.get("code", "")).casefold() == "unsupported_certification"
            for issue in (input_data.reviewer_feedback or {}).get("factual_issues", [])
        )
        source_certifications = (
            [] if unsupported_certifications else source_profile.certifications
        )
        source_skills = {
            str(skill).strip().casefold()
            for skills in source_profile.technical_skills.values()
            for skill in skills
        }
        priority_lookup = {
            str(skill).strip().casefold()
            for skill in response.value.priority_technical_skills
            if str(skill).strip().casefold() in source_skills
        }
        source_skill_categories: list[SkillCategory] = []
        for category, skills in source_profile.technical_skills.items():
            ordered = sorted(
                skills,
                key=lambda skill: str(skill).strip().casefold() not in priority_lookup,
            )
            if ordered:
                source_skill_categories.append(
                    SkillCategory(category=category, skills=ordered)
                )
        document = ResumeDocument(
            contact=source_profile.contact,
            target_role=(
                response.value.professional_headline
                or career.get("target_role")
                or "General Professional"
            ),
            professional_summary=(
                response.value.professional_summary
                or source_profile.professional_summary
                or ""
            ),
            technical_skills=source_skill_categories,
            employment=source_profile.employment,
            education=source_profile.education,
            certifications=source_certifications,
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
            outbound_request_count=int(
                response.metadata.get("outbound_request_count", 1)
            ),
            repair_attempt_count=int(response.metadata.get("repair_attempt_count", 0)),
        )
        agent_duration_seconds.labels(self.name).observe(
            result_metadata.duration_seconds
        )
        agent_invocations_total.labels(self.name, "success").inc()
        return document, result_metadata
