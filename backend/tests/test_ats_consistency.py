import pytest

from app.agents.schemas import ATSAnalysis, ATSRequirement
from app.api.v1.resumes import response_from_resume
from app.models.domain import Resume, ResumeGenerationStatus
from app.services.ats_consistency import (
    add_three_score_assessment,
    build_deterministic_ats,
    normalize_requirement,
    validate_ats_analysis,
)


def requirement(
    name: str, *, required: bool = True, matched: bool = True
) -> ATSRequirement:
    return ATSRequirement(requirement=name, required=required, matched=matched)


def analysis(**updates: object) -> ATSAnalysis:
    value = {
        "target_role": "Synthetic engineer",
        "required_skills": [],
        "preferred_skills": [],
        "matched_requirements": [],
        "missing_requirements": [],
        "alignment_score": 99,
        "score_explanation": "Untrusted provider score",
    }
    value.update(updates)
    return ATSAnalysis.model_validate(value)


def test_observed_sql_conflict_is_resolved_without_changing_score() -> None:
    source = analysis(
        required_skills=["Python", "FastAPI", "SQL", "Redis"],
        preferred_skills=["Kubernetes", "distributed systems"],
        matched_requirements=[
            requirement("Python"),
            requirement("FastAPI"),
            requirement("SQL", matched=False),
        ],
        missing_requirements=[
            requirement("SQL", matched=False),
            requirement("Redis", matched=False),
        ],
    )
    result = validate_ats_analysis(
        source,
        {
            "technical_skills": {
                "Languages": ["Python", "SQL"],
                "Frameworks": ["FastAPI"],
            },
        },
    )
    assert result.alignment_score == 52.5
    assert result.required_coverage == {
        "matched": 3,
        "partial": 0,
        "missing": 1,
        "uncertain": 0,
        "total": 4,
    }
    assert [item.requirement for item in result.matched_requirements] == [
        "Python",
        "FastAPI",
        "SQL",
    ]
    assert [item.requirement for item in result.missing_requirements] == ["Redis"]
    assert len({item.identifier for item in result.requirements}) == len(
        result.requirements
    )
    assert source.missing_requirements[0].requirement == "SQL"


@pytest.mark.parametrize(
    ("left", "right"),
    [
        (" Postgres. ", "postgresql"),
        ("Amazon Web Services", "AWS"),
        ("k8s", "Kubernetes"),
        (" JS ", "JavaScript"),
    ],
)
def test_explicit_aliases(left: str, right: str) -> None:
    assert normalize_requirement(left) == normalize_requirement(right)


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("SQL", "MySQL"),
        ("Java", "JavaScript"),
        ("PyTorch", "TensorFlow"),
        ("Docker", "Kubernetes"),
        ("SQL fundamentals", "advanced SQL performance optimization"),
    ],
)
def test_related_requirements_remain_distinct(left: str, right: str) -> None:
    assert normalize_requirement(left) != normalize_requirement(right)


def test_duplicates_priority_and_uncertain_are_deterministic() -> None:
    source = analysis(
        required_skills=[" SQL ", "sql", "Postgres"],
        preferred_skills=["sQL", "PostgreSQL", "K8s"],
        matched_requirements=[requirement("SQL"), requirement("K8s", required=False)],
        missing_requirements=[requirement("sql", matched=False)],
    )
    profile = {"technical_skills": {"Languages": [" SQL ", "postgresql"]}}
    result = validate_ats_analysis(source, profile)
    assert result.model_dump() == validate_ats_analysis(source, profile).model_dump()
    assert result.required_coverage == {
        "matched": 2,
        "partial": 0,
        "missing": 0,
        "uncertain": 0,
        "total": 2,
    }
    assert result.preferred_coverage == {
        "matched": 0,
        "partial": 0,
        "missing": 0,
        "uncertain": 1,
        "total": 1,
    }
    assert result.alignment_score == 70
    assert result.requirements[-1].status == "uncertain"


def test_unresolved_contradiction_is_uncertain_not_missing_or_matched() -> None:
    source = analysis(
        required_skills=[" SQL . "],
        matched_requirements=[requirement("sql")],
        missing_requirements=[requirement("SQL", matched=False)],
    )
    result = validate_ats_analysis(source, {"technical_skills": {}})
    assert len(result.requirements) == 1
    assert result.requirements[0].status == "uncertain"
    assert not result.matched_requirements
    assert not result.missing_requirements
    assert result.alignment_score == 0


def test_empty_categories_and_boundaries() -> None:
    empty = validate_ats_analysis(analysis(), {})
    assert empty.alignment_score == 0
    assert empty.required_coverage["total"] == empty.preferred_coverage["total"] == 0
    complete = validate_ats_analysis(
        analysis(required_skills=["Python"], preferred_skills=["SQL"]),
        {"technical_skills": {"Languages": ["python", "sql"]}},
    )
    assert complete.alignment_score == 100
    required_only = validate_ats_analysis(
        analysis(required_skills=["Python"]),
        {"technical_skills": {"Languages": ["Python"]}},
    )
    assert required_only.alignment_score == 70


def test_three_scores_are_versioned_bounded_and_explainable() -> None:
    source = validate_ats_analysis(
        analysis(
            required_skills=["Python", "SQL"],
            preferred_skills=["Kubernetes"],
        ),
        {
            "technical_skills": {"Languages": ["Python", "SQL"]},
            "employment": [],
            "projects": [{"name": "Synthetic API"}],
            "education": [{"institution": "Synthetic University"}],
        },
    )
    result = add_three_score_assessment(
        source,
        {
            "technical_skills": {"Languages": ["Python", "SQL"]},
            "employment": [],
            "projects": [{"name": "Synthetic API"}],
            "education": [{"institution": "Synthetic University"}],
        },
        {"experience_years": 3.0, "experience_level": "mid"},
        {"title": "Python Engineer", "raw_description": "Python SQL"},
    )
    assert result.assessment_version == "evidence-v2"
    assert 0 <= result.candidate_suitability_score <= 100
    assert 0 <= result.resume_optimization_score <= 100
    assert 0 <= result.resume_quality_score <= 100
    assert "professional_experience" in result.score_categories
    assert "resume_quality" in result.score_categories


def test_deterministic_ats_fallback_is_consistent() -> None:
    result = build_deterministic_ats(
        {
            "technical_skills": {
                "Languages": ["Python", "SQL"],
                "Frameworks": ["FastAPI"],
            }
        },
        {
            "title": "Synthetic Python Engineer",
            "raw_description": (
                "Required: Python, FastAPI, SQL, Redis. Preferred: Kubernetes."
            ),
        },
    )
    assert result.assessment_version == "evidence-v2"
    assert result.required_coverage["matched"] == 3
    assert result.required_coverage["missing"] == 0
    assert result.required_coverage["uncertain"] == 1
    assert result.preferred_coverage["uncertain"] == 1
    assert len({item.identifier for item in result.requirements}) == len(
        result.requirements
    )


def test_historical_result_is_derived_without_changing_original() -> None:
    from datetime import UTC, datetime

    original = analysis(
        required_skills=["SQL", "Redis"],
        matched_requirements=[requirement("SQL", matched=False)],
        missing_requirements=[
            requirement("SQL", matched=False),
            requirement("Redis", matched=False),
        ],
    ).model_dump(mode="json")
    resume = Resume(
        id="synthetic-resume",
        candidate_profile_id="synthetic-profile",
        job_description_id="synthetic-job",
        title="Synthetic",
        generation_status=ResumeGenerationStatus.NEEDS_REVIEW,
        ats_evaluation=original,
        profile_snapshot={"technical_skills": {"Languages": ["SQL"]}},
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    result = response_from_resume(resume).ats_evaluation
    assert result is not None
    assert result["historical_derived"] is True
    assert [item["requirement"] for item in result["matched_requirements"]] == ["SQL"]
    assert [item["requirement"] for item in result["missing_requirements"]] == ["Redis"]
    assert len(original["missing_requirements"]) == 2
    assert resume.ats_evaluation == original
