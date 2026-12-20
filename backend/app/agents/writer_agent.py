import json
import time

from app.agents.base import BaseAgent
from app.agents.inputs import ResumeWriterInput
from app.agents.prompts import WRITER_SYSTEM
from app.agents.schemas import AgentExecutionMetadata
from app.llm.schemas import StructuredRequest
from app.schemas.candidate import CandidateProfileData
from app.schemas.resume import ResumeDocument, SkillCategory


class ResumeWriterAgent(BaseAgent[ResumeWriterInput, ResumeDocument]):
    name = "resume_writer"

    async def execute(
        self,
        input_data: ResumeWriterInput,
        correlation_id: str,
    ) -> tuple[ResumeDocument, AgentExecutionMetadata]:
        profile = input_data.profile
        contact = profile.get("contact", {})
        career = profile.get("career_preferences", {})
        compact = {
            "contact": contact,
            "target_role": career.get("target_role"),
            "professional_summary": profile.get("professional_summary"),
            "technical_skills": profile.get("technical_skills", {}),
            "employment": profile.get("employment", []),
            "projects": profile.get("projects", []),
            "education": profile.get("education", []),
            "certifications": profile.get("certifications", []),
            "achievements": profile.get("achievements", []),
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
                output_model=ResumeDocument,
                correlation_id=correlation_id,
            )
        )
        document = response.value
        source_profile = CandidateProfileData.model_validate(profile)
        source_achievements = [
            achievement.description
            for achievement in source_profile.achievements
        ]
        source_skill_categories = [
            SkillCategory(category=category, skills=skills)
            for category, skills in source_profile.technical_skills.items()
        ]
        document = document.model_copy(
            update={
                "contact": contact,
                "target_role": career.get("target_role")
                or document.target_role,
                "professional_summary": source_profile.professional_summary,
                "technical_skills": source_skill_categories,
                "employment": source_profile.employment,
                "education": source_profile.education,
                "certifications": source_profile.certifications,
                "projects": source_profile.projects,
                "achievements": source_achievements,
                "additional_sections": {},
            }
        )
        return document, AgentExecutionMetadata(
            agent=self.name,
            provider=response.provider,
            model=response.model,
            duration_seconds=response.duration_seconds or time.monotonic() - started,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
        )
