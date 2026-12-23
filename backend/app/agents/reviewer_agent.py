import json
import time

from app.agents.base import BaseAgent
from app.agents.inputs import ReviewerInput
from app.agents.privacy import minimize_profile_for_external_provider
from app.agents.prompts import REVIEWER_SYSTEM
from app.agents.schemas import AgentExecutionMetadata, FactualIssue, ReviewResult
from app.llm.schemas import StructuredRequest
from app.observability.metrics import (
    agent_duration_seconds,
    agent_invocations_total,
)


class ReviewerAgent(BaseAgent[ReviewerInput, ReviewResult]):
    name = "reviewer"

    async def execute(
        self,
        input_data: ReviewerInput,
        correlation_id: str,
    ) -> tuple[ReviewResult, AgentExecutionMetadata]:
        compact = {
            "candidate_profile": minimize_profile_for_external_provider(
                input_data.profile
            ),
            "job_description": input_data.job_description,
            "resume_document": input_data.resume_document,
            "retrieved_guidance": input_data.retrieved_guidance or {},
        }
        started = time.monotonic()
        response = await self.provider.generate_structured(
            StructuredRequest(
                system_prompt=REVIEWER_SYSTEM,
                user_prompt=json.dumps(compact, ensure_ascii=False),
                output_model=ReviewResult,
                correlation_id=correlation_id,
                max_output_tokens=2048,
            )
        )
        result = response.value
        valid_ids = {
            str(entry.get("id"))
            for section in (
                "employment",
                "projects",
                "education",
                "certifications",
                "achievements",
            )
            for entry in input_data.profile.get(section, [])
            if entry.get("id")
        }
        for issue in result.factual_issues:
            for reference in issue.evidence_references:
                if reference.source_id not in valid_ids:
                    issue.severity = "blocking"
        if any(issue.severity == "blocking" for issue in result.factual_issues):
            result = result.model_copy(update={"approved": False})

        profile_contact = input_data.profile.get("contact", {})
        resume_contact = input_data.resume_document.get("contact", {})
        if (
            profile_contact.get("email")
            and resume_contact.get("email") != profile_contact["email"]
        ):
            result.factual_issues.append(
                FactualIssue(
                    severity="blocking",
                    code="immutable_contact_changed",
                    message="The resume changed the candidate email.",
                )
            )
            result = result.model_copy(
                update={
                    "approved": False,
                    "quality_assessment": "needs_revision",
                }
            )
        profile_summary = input_data.profile.get("professional_summary")
        resume_summary = input_data.resume_document.get("professional_summary")
        if profile_summary is not None and resume_summary != profile_summary:
            result.factual_issues.append(
                FactualIssue(
                    severity="blocking",
                    code="unsupported_professional_summary",
                    message="The resume changed the candidate professional summary.",
                )
            )
            result = result.model_copy(
                update={"approved": False, "quality_assessment": "needs_revision"}
            )
        elif profile_summary is None and resume_summary:
            evidence_words = [
                str(item).casefold()
                for skills in input_data.profile.get("technical_skills", {}).values()
                for item in skills
            ]
            evidence_words.extend(
                str(entry.get("job_title", "")).casefold()
                for entry in input_data.profile.get("employment", [])
            )
            summary_text = str(resume_summary).casefold()
            if evidence_words and not any(
                evidence in summary_text for evidence in evidence_words if evidence
            ):
                result.factual_issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="unsupported_professional_summary",
                        message=(
                            "The generated professional summary has no clear "
                            "support in candidate skills or employment evidence."
                        ),
                    )
                )
                result = result.model_copy(
                    update={
                        "approved": False,
                        "quality_assessment": "needs_revision",
                    }
                )

        source_skills = {
            str(skill).lower()
            for skills in input_data.profile.get("technical_skills", {}).values()
            for skill in skills
        }
        resume_skills = {
            str(skill).lower()
            for category in input_data.resume_document.get("technical_skills", [])
            for skill in category.get("skills", [])
        }
        if not resume_skills.issubset(source_skills):
            result.factual_issues.append(
                FactualIssue(
                    severity="blocking",
                    code="unsupported_technical_skill",
                    message=(
                        "The resume contains a technical skill absent "
                        "from candidate evidence."
                    ),
                )
            )
            result = result.model_copy(
                update={"approved": False, "quality_assessment": "needs_revision"}
            )

        source_certifications = {
            (
                str(item.get("name", "")).strip().casefold(),
                str(item.get("issuer", "")).strip().casefold(),
            )
            for item in input_data.profile.get("certifications", [])
        }
        resume_certifications = {
            (
                str(item.get("name", "")).strip().casefold(),
                str(item.get("issuer", "")).strip().casefold(),
            )
            for item in input_data.resume_document.get("certifications", [])
        }
        if not resume_certifications.issubset(source_certifications):
            result.factual_issues.append(
                FactualIssue(
                    severity="blocking",
                    code="unsupported_certification",
                    message=(
                        "The resume contains a certification absent "
                        "from candidate evidence."
                    ),
                )
            )

        source_achievements = {
            str(item.get("description", "")).strip()
            for item in input_data.profile.get("achievements", [])
        }
        for achievement in input_data.resume_document.get("achievements", []):
            if achievement not in source_achievements:
                result.factual_issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="unsupported_achievement",
                        message=(
                            "The resume contains an achievement absent "
                            "from candidate evidence."
                        ),
                    )
                )
                result = result.model_copy(
                    update={
                        "approved": False,
                        "quality_assessment": "needs_revision",
                    }
                )
        blocking = any(issue.severity == "blocking" for issue in result.factual_issues)
        if (
            blocking
            or not result.approved
            or result.quality_assessment == "needs_revision"
        ):
            instructions = list(result.revision_instructions)
            for issue in result.factual_issues:
                if issue.severity == "blocking":
                    instruction = (
                        "Resolve the following using candidate evidence: "
                        f"{issue.message}"
                    )
                    if instruction not in instructions and len(instructions) < 100:
                        instructions.append(instruction)
            if not instructions:
                instructions.append(
                    "Resolve the reviewer findings using only candidate evidence."
                )
            result = result.model_copy(
                update={
                    "approved": False,
                    "quality_assessment": "needs_revision",
                    "revision_instructions": instructions,
                }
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
        return result, result_metadata
