import json
import re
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
from app.services.evidence import calculate_experience_years


class ReviewerAgent(BaseAgent[ReviewerInput, ReviewResult]):
    name = "reviewer"

    async def execute(
        self,
        input_data: ReviewerInput,
        correlation_id: str,
    ) -> tuple[ReviewResult, AgentExecutionMetadata]:
        if getattr(self.provider, "provider_name", "") == "groq":
            started = time.monotonic()
            issues: list[FactualIssue] = []
            profile = input_data.profile
            resume = input_data.resume_document

            profile_contact = profile.get("contact", {})
            resume_contact = resume.get("contact", {})
            if (
                profile_contact.get("email")
                and resume_contact.get("email") != profile_contact["email"]
            ):
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="immutable_contact_changed",
                        message="The resume changed the candidate email.",
                    )
                )

            source_skills = {
                str(skill).strip().casefold()
                for skills in profile.get("technical_skills", {}).values()
                for skill in skills
            }
            resume_skills = {
                str(skill).strip().casefold()
                for category in resume.get("technical_skills", [])
                for skill in category.get("skills", [])
            }
            unsupported = sorted(resume_skills - source_skills)
            if unsupported:
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="unsupported_technical_skill",
                        message=(
                            "Unsupported technical skills: "
                            + ", ".join(unsupported[:20])
                            + "."
                        ),
                    )
                )

            source_certs = {
                (
                    str(item.get("name", "")).strip().casefold(),
                    str(item.get("issuer", "")).strip().casefold(),
                )
                for item in profile.get("certifications", [])
            }
            resume_certs = {
                (
                    str(item.get("name", "")).strip().casefold(),
                    str(item.get("issuer", "")).strip().casefold(),
                )
                for item in resume.get("certifications", [])
            }
            if not resume_certs.issubset(source_certs):
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="unsupported_certification",
                        message=(
                            "The resume contains a certification absent "
                            "from candidate evidence."
                        ),
                    )
                )

            source_employment = {
                (
                    str(item.get("employer", "")).strip().casefold(),
                    str(item.get("job_title", "")).strip().casefold(),
                    str(item.get("start_date", "")),
                    str(item.get("end_date", "") or ""),
                )
                for item in profile.get("employment", [])
            }
            resume_employment = {
                (
                    str(item.get("employer", "")).strip().casefold(),
                    str(item.get("job_title", "")).strip().casefold(),
                    str(item.get("start_date", "")),
                    str(item.get("end_date", "") or ""),
                )
                for item in resume.get("employment", [])
            }
            if resume_employment - source_employment:
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="unsupported_employment",
                        message=(
                            "The resume contains employment information "
                            "absent from candidate evidence."
                        ),
                    )
                )

            resume_employment_entries = resume.get("employment", [])
            if profile.get("employment") and not resume_employment_entries:
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="missing_employment_section",
                        message=(
                            "The resume omitted employment entries present "
                            "in candidate evidence."
                        ),
                    )
                )
            for resume_entry in resume_employment_entries:
                responsibilities = resume_entry.get("responsibilities", [])
                achievements = resume_entry.get("achievements", [])
                if not responsibilities and not achievements:
                    issues.append(
                        FactualIssue(
                            severity="blocking",
                            code="missing_employment_bullets",
                            message=(
                                "An employment entry is missing substantive "
                                "responsibilities or achievements."
                            ),
                        )
                    )

            for section_name, profile_key in (
                ("projects", "projects"),
                ("education", "education"),
                ("certifications", "certifications"),
            ):
                if profile.get(profile_key) and not resume.get(section_name):
                    issues.append(
                        FactualIssue(
                            severity="blocking",
                            code=f"missing_{section_name}",
                            message=(
                                f"The resume omitted {section_name} present "
                                "in candidate evidence."
                            ),
                        )
                    )

            if not resume.get("target_role") or not resume.get("professional_summary"):
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="missing_required_resume_section",
                        message=(
                            "The resume is missing its target role "
                            "or professional summary."
                        ),
                    )
                )

            approved = not issues
            result = ReviewResult(
                approved=approved,
                quality_assessment="good" if approved else "needs_revision",
                factual_issues=issues,
                formatting_issues=[],
                revision_instructions=[
                    "Remove or correct: " + issue.message for issue in issues
                ],
                evidence_references=[],
                remaining_limitations=[],
            )
            metadata = AgentExecutionMetadata(
                agent=self.name,
                provider="groq",
                model=getattr(self.provider, "model", "openai/gpt-oss-20b"),
                duration_seconds=time.monotonic() - started,
                input_tokens=None,
                output_tokens=None,
                retry_count=0,
                finish_reason="deterministic",
                reasoning_tokens=None,
                outbound_request_count=0,
                repair_attempt_count=0,
                http_status=None,
                provider_error_code=None,
                provider_error_category="deterministic",
            )
            return result, metadata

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
        source_education = {
            (
                str(entry.get("institution", "")).strip().casefold(),
                str(entry.get("degree", "")).strip().casefold(),
            )
            for entry in input_data.profile.get("education", [])
        }
        resume_education = {
            (
                str(entry.get("institution", "")).strip().casefold(),
                str(entry.get("degree", "")).strip().casefold(),
            )
            for entry in input_data.resume_document.get("education", [])
        }
        source_certifications = {
            (
                str(entry.get("name", "")).strip().casefold(),
                str(entry.get("issuer", "")).strip().casefold(),
            )
            for entry in input_data.profile.get("certifications", [])
        }
        resume_certifications = {
            (
                str(entry.get("name", "")).strip().casefold(),
                str(entry.get("issuer", "")).strip().casefold(),
            )
            for entry in input_data.resume_document.get("certifications", [])
        }
        source_experience = calculate_experience_years(
            input_data.profile.get("employment", [])
        )
        original_issue_count = len(result.factual_issues)
        filtered_issues = []
        for issue in result.factual_issues:
            code = issue.code.upper()
            if code == "UNSUPPORTED_EDUCATION" and (
                not resume_education or resume_education.issubset(source_education)
            ):
                continue
            if code == "UNSUPPORTED_CERTIFICATION" and (
                not resume_certifications
                or resume_certifications.issubset(source_certifications)
            ):
                continue
            if code == "EXPERIENCE_YEARS_MISMATCH":
                resume_text = json.dumps(
                    input_data.resume_document,
                    ensure_ascii=False,
                ).casefold()
                claimed_numbers = [
                    int(match)
                    for match in re.findall(
                        r"(\d+)\s*\+\s*years?",
                        resume_text,
                    )
                ]
                if source_experience >= 5.0 and (
                    not claimed_numbers or max(claimed_numbers) <= 8
                ):
                    continue
            filtered_issues.append(issue)
        correction_applied = len(filtered_issues) < original_issue_count
        result = result.model_copy(
            update={
                "factual_issues": filtered_issues,
                "approved": (
                    True
                    if correction_applied and not filtered_issues
                    else result.approved
                ),
                "quality_assessment": (
                    "good"
                    if correction_applied and not filtered_issues
                    else result.quality_assessment
                ),
            }
        )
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
        resume_summary = input_data.resume_document.get("professional_summary")
        profile_summary = input_data.profile.get("professional_summary")
        if profile_summary is None and resume_summary:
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
            outbound_request_count=int(
                response.metadata.get("outbound_request_count", 1)
            ),
            repair_attempt_count=int(response.metadata.get("repair_attempt_count", 0)),
        )
        agent_duration_seconds.labels(self.name).observe(
            result_metadata.duration_seconds
        )
        agent_invocations_total.labels(self.name, "success").inc()
        return result, result_metadata
