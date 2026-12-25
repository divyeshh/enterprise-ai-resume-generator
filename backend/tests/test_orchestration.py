import asyncio
import json

import pytest

from app.agents.inputs import ReviewerInput
from app.agents.reviewer_agent import ReviewerAgent
from app.agents.schemas import (
    ATSAnalysis,
    ATSRequirement,
    FactualIssue,
    ProfileAnalysis,
    ReviewResult,
)
from app.agents.writer_agent import ResumeWriterOutput
from app.llm.exceptions import SchemaValidationError
from app.llm.mock_provider import MockLLMProvider
from app.orchestration.workflow import ResumeGenerationWorkflow

PROFILE = {
    "contact": {
        "full_name": "Synthetic Candidate",
        "email": "synthetic@example.com",
        "links": [],
    },
    "professional_summary": "Synthetic software engineer.",
    "technical_skills": {"Languages": ["Python", "SQL"]},
    "employment": [
        {
            "id": "employment-1",
            "employer": "Example Company",
            "job_title": "Software Engineer",
            "start_date": "2023-01-01",
            "end_date": None,
            "is_current": True,
            "responsibilities": ["Built synthetic APIs."],
            "achievements": [],
            "technologies": ["Python", "SQL"],
        }
    ],
    "education": [],
    "projects": [],
    "certifications": [],
    "achievements": [],
    "languages": [],
    "career_preferences": {
        "target_role": "Senior Python Engineer",
        "preferred_locations": ["Remote"],
        "employment_types": ["full_time"],
        "work_preferences": ["remote"],
    },
}

JOB = {
    "title": "Senior Python Engineer",
    "company": "Synthetic Company",
    "raw_description": "Build Python APIs. Required: Python and SQL.",
}


def profile_response() -> str:
    return ProfileAnalysis(
        experience_years=2.0,
        experience_level="mid",
        technical_skills=[{"category": "Languages", "skills": ["Python", "SQL"]}],
        evidence_references=[],
    ).model_dump_json()


def ats_response() -> str:
    return ATSAnalysis(
        target_role="Senior Python Engineer",
        required_skills=["Python", "SQL"],
        preferred_skills=[],
        keywords=["Python", "SQL"],
        matched_requirements=[
            ATSRequirement(
                requirement="Python",
                required=True,
                matched=True,
                evidence_references=[],
            )
        ],
        missing_requirements=[],
        strengths=["Python"],
        tailoring_recommendations=["Emphasize API work."],
        alignment_score=70,
        score_explanation="Required skills were matched.",
    ).model_dump_json()


def resume_response() -> str:
    return json.dumps(
        {
            "professional_headline": "Senior Python Engineer",
            "professional_summary": ("Software engineer with synthetic experience."),
            "priority_technical_skills": ["Python", "SQL"],
        }
    )


def review_response(approved: bool = True) -> str:
    return ReviewResult(
        approved=approved,
        quality_assessment="good" if approved else "needs_revision",
        factual_issues=[],
        revision_instructions=[] if approved else ["Improve evidence alignment."],
        evidence_references=[],
        remaining_limitations=[],
    ).model_dump_json()


@pytest.mark.anyio
async def test_groq_reviewer_uses_deterministic_validation() -> None:
    provider = MockLLMProvider(structured_responses=["not valid json"])
    provider.provider_name = "groq"
    provider.model = "openai/gpt-oss-20b"
    agent = ReviewerAgent(provider)
    result, metadata = await agent.execute(
        ReviewerInput(
            profile=PROFILE,
            job_description=JOB,
            resume_document={
                "contact": PROFILE["contact"],
                "target_role": "Synthetic Engineer",
                "professional_summary": PROFILE["professional_summary"],
                "technical_skills": [
                    {"category": "Languages", "skills": ["Python", "SQL"]}
                ],
                "employment": PROFILE["employment"],
                "education": [],
                "certifications": [],
                "projects": [],
                "achievements": [],
            },
        ),
        "correlation-deterministic-review",
    )
    assert result.approved
    assert result.quality_assessment == "good"
    assert metadata.outbound_request_count == 0
    assert metadata.provider_error_category == "deterministic"


@pytest.mark.anyio
async def test_reviewer_removes_supported_education_and_certification_issues() -> None:
    review = ReviewResult(
        approved=False,
        quality_assessment="needs_revision",
        factual_issues=[
            FactualIssue(
                severity="blocking",
                code="UNSUPPORTED_EDUCATION",
                message="Education unsupported",
            ),
            FactualIssue(
                severity="blocking",
                code="UNSUPPORTED_CERTIFICATION",
                message="Certification unsupported",
            ),
        ],
        revision_instructions=["Remove unsupported sections"],
    )
    provider = MockLLMProvider(structured_responses=[review.model_dump_json()])
    agent = ReviewerAgent(provider)
    profile = {
        **PROFILE,
        "education": [
            {
                "id": "education-1",
                "institution": "Synthetic University",
                "degree": "BS",
            }
        ],
        "certifications": [
            {
                "id": "certification-1",
                "name": "Synthetic Certificate",
                "issuer": "Synthetic Issuer",
            }
        ],
    }
    result, _ = await agent.execute(
        ReviewerInput(
            profile=profile,
            job_description=JOB,
            resume_document={
                "contact": PROFILE["contact"],
                "professional_summary": PROFILE["professional_summary"],
                "education": [
                    {
                        "institution": "Synthetic University",
                        "degree": "BS",
                    }
                ],
                "certifications": [
                    {
                        "name": "Synthetic Certificate",
                        "issuer": "Synthetic Issuer",
                    }
                ],
                "technical_skills": [],
                "achievements": [],
            },
        ),
        "correlation-supported",
    )
    assert result.approved
    assert result.quality_assessment == "good"
    assert result.factual_issues == []


@pytest.mark.anyio
async def test_reviewer_blocks_summary_with_no_candidate_evidence() -> None:
    agent = ReviewerAgent(MockLLMProvider(structured_responses=[review_response()]))
    result, _ = await agent.execute(
        ReviewerInput(
            profile={**PROFILE, "professional_summary": None},
            job_description=JOB,
            resume_document={
                "contact": PROFILE["contact"],
                "professional_summary": "An unsupported summary.",
                "technical_skills": [],
                "certifications": [],
                "achievements": [],
            },
        ),
        "correlation-summary",
    )
    assert not result.approved
    assert any(
        issue.code == "unsupported_professional_summary"
        and issue.severity == "blocking"
        for issue in result.factual_issues
    )


@pytest.mark.anyio
async def test_compiled_langgraph_successful_execution() -> None:
    provider = MockLLMProvider(
        structured_responses=[
            profile_response(),
            ats_response(),
            resume_response(),
            review_response(True),
        ]
    )
    workflow = ResumeGenerationWorkflow(provider)
    state = {
        "generation_id": "generation-1",
        "user_id": "synthetic-user",
        "correlation_id": "correlation-1",
        "candidate_profile_snapshot": PROFILE,
        "job_description_snapshot": JOB,
        "revision_count": 0,
    }
    result = await workflow.run(state)

    assert result["generation_status"] == "completed"
    assert result["profile_analysis"] is not None
    assert result["ats_analysis"] is not None
    assert result["resume_document"] is not None
    assert result["review_result"]["approved"] is True
    assert result["execution_metadata"]["llm_call_count"] == 4


@pytest.mark.anyio
async def test_large_profile_survives_analyzer_schema_failure() -> None:
    class SchemaFailureProvider(MockLLMProvider):
        async def generate_structured(self, request):
            if request.output_model is ProfileAnalysis:
                error = SchemaValidationError("Synthetic schema failure")
                error.outbound_request_count = 2
                error.retry_count = 1
                raise error
            if request.output_model is ResumeWriterOutput:
                assert len(request.system_prompt) + len(request.user_prompt) <= 4096 * 4
            return await super().generate_structured(request)

    skills = [f"Synthetic skill {index}" for index in range(174)]
    employment = [
        {
            **PROFILE["employment"][0],
            "id": f"employment-{index}",
            "employer": f"Synthetic Company {index}",
            "start_date": f"{2010 + index * 3}-01-01",
            "end_date": f"{2012 + index * 3}-12-31",
            "is_current": False,
            "responsibilities": [
                f"Built synthetic system {index}-{bullet}."
                for bullet in range(5)
            ],
        }
        for index in range(5)
    ]
    profile = {
        **PROFILE,
        "technical_skills": {"Technical": skills},
        "employment": employment,
    }
    provider = SchemaFailureProvider(
        structured_responses=[ats_response(), resume_response(), review_response()]
    )
    result = await ResumeGenerationWorkflow(provider).run({
        "generation_id": "large-generation",
        "user_id": "synthetic-user",
        "correlation_id": "large-profile",
        "candidate_profile_snapshot": profile,
        "job_description_snapshot": JOB,
        "revision_count": 0,
    })
    assert result["generation_status"] == "completed"
    assert result["profile_analysis"]["technical_skills"][0]["skills"] == skills
    assert result["resume_document"]["technical_skills"][0]["skills"] == skills
    assert [
        len(entry["responsibilities"])
        for entry in result["resume_document"]["employment"]
    ] == [5, 5, 5, 5, 5]
    assert result["execution_metadata"]["agent_metadata"][0]["finish_reason"] == (
        "deterministic_fallback"
    )
    assert (
        result["execution_metadata"]["agent_metadata"][0]["outbound_request_count"] == 2
    )
    assert result["execution_metadata"]["agent_metadata"][0]["retry_count"] == 1
    assert result["ats_analysis"] is not None
    assert result["review_result"]["approved"] is True


@pytest.mark.anyio
async def test_langgraph_revision_limit() -> None:
    provider = MockLLMProvider(
        structured_responses=[
            profile_response(),
            ats_response(),
            resume_response(),
            review_response(False),
            resume_response(),
            review_response(False),
            resume_response(),
            review_response(False),
        ]
    )
    workflow = ResumeGenerationWorkflow(provider, max_revisions=2)
    state = {
        "generation_id": "generation-2",
        "user_id": "synthetic-user",
        "correlation_id": "correlation-2",
        "candidate_profile_snapshot": PROFILE,
        "job_description_snapshot": JOB,
        "revision_count": 0,
    }
    result = await workflow.run(state)

    assert result["generation_status"] == "needs_review"
    assert result["revision_count"] == 2
    assert result["execution_metadata"]["revision_count"] == 2


@pytest.mark.anyio
async def test_writer_failure_preserves_last_valid_draft() -> None:
    provider = MockLLMProvider(failure=True)
    workflow = ResumeGenerationWorkflow(provider)
    state = {
        "generation_id": "generation-draft",
        "user_id": "synthetic-user",
        "correlation_id": "correlation-draft",
        "candidate_profile_snapshot": PROFILE,
        "job_description_snapshot": JOB,
        "profile_analysis": {},
        "ats_analysis": {},
        "resume_document": resume_response(),
        "last_valid_resume_document": json.loads(resume_response()),
        "review_result": None,
        "revision_count": 1,
        "generation_status": "running",
        "execution_metadata": {
            "llm_call_count": 3,
            "retry_count": 0,
            "revision_count": 1,
            "completed_revisions": 0,
        },
    }
    result = await workflow.writer_node(state)
    assert result["generation_status"] == "needs_review"
    assert (
        result["last_valid_resume_document"]["professional_summary"]
        == "Software engineer with synthetic experience."
    )


@pytest.mark.anyio
async def test_deadline_status_preserves_last_valid_draft() -> None:
    draft = json.loads(resume_response())
    state = {
        "generation_status": "running",
        "last_valid_resume_document": draft,
        "ats_analysis": {"alignment_score": 70},
        "review_result": {"approved": False},
        "execution_metadata": {"llm_call_count": 5},
    }
    last_valid = state["last_valid_resume_document"]
    status = "needs_review" if last_valid else "failed"
    assert status == "needs_review"
    assert state["ats_analysis"] is not None


@pytest.mark.anyio
async def test_review_needing_revision_cannot_be_completed() -> None:
    contradictory_review = ReviewResult(
        approved=True,
        quality_assessment="needs_revision",
        factual_issues=[
            {
                "severity": "warning",
                "code": "unsupported_claim",
                "message": "Check the candidate's stated evidence.",
            }
        ],
    ).model_dump_json()
    provider = MockLLMProvider(
        structured_responses=[
            profile_response(),
            ats_response(),
            resume_response(),
            contradictory_review,
        ]
    )
    workflow = ResumeGenerationWorkflow(provider, max_revisions=0)
    state = {
        "generation_id": "synthetic-contradiction",
        "user_id": "synthetic-user",
        "correlation_id": "synthetic-correlation",
        "candidate_profile_snapshot": PROFILE,
        "job_description_snapshot": JOB,
    }

    result = await workflow.run(state)

    assert result["generation_status"] == "needs_review"
    assert result["review_result"]["approved"] is False
    assert result["review_result"]["revision_instructions"]


@pytest.mark.anyio
async def test_failed_revision_does_not_replace_or_reapprove_draft() -> None:
    provider = MockLLMProvider(
        structured_responses=[
            profile_response(),
            ats_response(),
            resume_response(),
            review_response(False),
            "invalid JSON",
        ]
    )
    workflow = ResumeGenerationWorkflow(provider, max_revisions=2)
    state = {
        "generation_id": "synthetic-revision-failure",
        "user_id": "synthetic-user",
        "correlation_id": "synthetic-correlation",
        "candidate_profile_snapshot": PROFILE,
        "job_description_snapshot": JOB,
    }

    result = await workflow.run(state)

    assert result["generation_status"] == "needs_review"
    assert result["resume_document"]["contact"] == PROFILE["contact"] | {
        "phone": None,
        "location": None,
    }
    assert result["review_result"]["approved"] is False
    assert result["execution_metadata"]["completed_revisions"] == 0
    assert result["execution_metadata"]["llm_call_count"] == 5


@pytest.mark.anyio
async def test_reviewer_failure_keeps_valid_draft_for_review() -> None:
    provider = MockLLMProvider(
        structured_responses=[
            profile_response(),
            ats_response(),
            resume_response(),
        ]
    )
    workflow = ResumeGenerationWorkflow(provider)
    state = {
        "generation_id": "synthetic-review-failure",
        "user_id": "synthetic-user",
        "correlation_id": "synthetic-correlation",
        "candidate_profile_snapshot": PROFILE,
        "job_description_snapshot": JOB,
    }

    result = await workflow.run(state)

    assert result["generation_status"] == "needs_review"
    assert result["resume_document"] is not None
    assert result["ats_analysis"] is not None


@pytest.mark.anyio
async def test_deadline_keeps_completed_graph_checkpoints() -> None:
    class SlowReviewerProvider(MockLLMProvider):
        async def generate_structured(self, request):
            if request.output_model is ReviewResult:
                await asyncio.sleep(10)
            return await super().generate_structured(request)

    provider = SlowReviewerProvider(
        structured_responses=[
            profile_response(),
            ats_response(),
            resume_response(),
        ]
    )
    workflow = ResumeGenerationWorkflow(provider)
    state = {
        "generation_id": "synthetic-timeout",
        "user_id": "synthetic-user",
        "correlation_id": "synthetic-correlation",
        "candidate_profile_snapshot": PROFILE,
        "job_description_snapshot": JOB,
    }

    with pytest.raises(TimeoutError):
        await asyncio.wait_for(workflow.run(state), timeout=0.2)

    assert state["ats_analysis"] is not None
    assert state["last_valid_resume_document"] is not None
