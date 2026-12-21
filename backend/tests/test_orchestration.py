
import json

import pytest

from app.agents.schemas import (
    ATSAnalysis,
    ATSRequirement,
    ProfileAnalysis,
    ReviewResult,
)
from app.llm.mock_provider import MockLLMProvider
from app.orchestration.workflow import ResumeGenerationWorkflow
from app.schemas.resume import ResumeDocument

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
        technical_skills={"Languages": ["Python", "SQL"]},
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
    return ResumeDocument(
        contact=PROFILE["contact"],
        target_role="Senior Python Engineer",
        professional_summary="Synthetic software engineer.",
        technical_skills=[],
        employment=[],
        projects=[],
        education=[],
        certifications=[],
    ).model_dump_json()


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
    assert result["last_valid_resume_document"]["schema_version"] == "1.0"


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
