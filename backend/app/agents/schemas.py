from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.resume import EvidenceReference


class AgentExecutionMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent: str
    provider: str
    model: str
    duration_seconds: float = Field(ge=0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    retry_count: int = Field(default=0, ge=0)
    finish_reason: str | None = None
    reasoning_tokens: int | None = Field(default=None, ge=0)
    outbound_request_count: int = Field(default=0, ge=0)
    repair_attempt_count: int = Field(default=0, ge=0)
    http_status: int | None = Field(default=None, ge=100, le=599)
    provider_error_code: str | None = None
    provider_error_category: str | None = None


class ProfileSkillCategory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(min_length=1, max_length=100)
    skills: list[str] = Field(default_factory=list, max_length=300)


class ProfileAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    technical_skills: list[ProfileSkillCategory] = Field(
        default_factory=list,
        max_length=30,
    )
    experience_years: float = Field(default=0, ge=0, le=100)
    experience_level: Literal["entry", "mid", "senior", "lead", "executive"]
    relevant_domains: list[str] = Field(default_factory=list, max_length=50)
    professional_strengths: list[str] = Field(default_factory=list, max_length=50)
    missing_or_inconsistent: list[str] = Field(default_factory=list, max_length=100)
    evidence_references: list[EvidenceReference] = Field(
        default_factory=list,
        max_length=200,
    )


class ATSRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirement: str = Field(min_length=1, max_length=300)
    required: bool
    matched: bool
    evidence_references: list[EvidenceReference] = Field(
        default_factory=list,
        max_length=20,
    )


class ATSAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: str = Field(min_length=1, max_length=300)
    required_skills: list[str] = Field(default_factory=list, max_length=100)
    preferred_skills: list[str] = Field(default_factory=list, max_length=100)
    responsibilities: list[str] = Field(default_factory=list, max_length=100)
    required_experience_years: float | None = Field(default=None, ge=0, le=100)
    seniority_level: str | None = Field(default=None, max_length=100)
    domain_requirements: list[str] = Field(default_factory=list, max_length=100)
    education_requirements: list[str] = Field(default_factory=list, max_length=100)
    certification_requirements: list[str] = Field(
        default_factory=list,
        max_length=100,
    )
    keywords: list[str] = Field(default_factory=list, max_length=300)
    matched_requirements: list[ATSRequirement] = Field(
        default_factory=list,
        max_length=300,
    )
    missing_requirements: list[ATSRequirement] = Field(
        default_factory=list,
        max_length=300,
    )
    strengths: list[str] = Field(default_factory=list, max_length=100)
    tailoring_recommendations: list[str] = Field(default_factory=list, max_length=100)
    alignment_score: float = Field(ge=0, le=100)
    score_explanation: str = Field(max_length=3000)


class CanonicalRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identifier: str
    requirement: str
    normalized_name: str
    priority: Literal["required", "preferred"]
    status: Literal["matched", "partially_matched", "missing", "uncertain"]
    evidence: list[str] = Field(default_factory=list)
    explanation: str


class ValidatedATSAnalysis(ATSAnalysis):
    assessment_version: Literal["evidence-v2"] = "evidence-v2"
    requirements: list[CanonicalRequirement]
    required_coverage: dict[str, int]
    preferred_coverage: dict[str, int]
    historical_derived: bool = False
    candidate_suitability_score: float = Field(default=0, ge=0, le=100)
    resume_optimization_score: float = Field(default=0, ge=0, le=100)
    resume_quality_score: float | None = Field(default=None, ge=0, le=100)
    score_categories: dict[str, dict[str, float | str | int]] = Field(
        default_factory=dict,
        max_length=30,
    )


class FactualIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    severity: Literal["blocking", "warning"]
    code: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=1000)
    evidence_references: list[EvidenceReference] = Field(
        default_factory=list,
        max_length=20,
    )


class ReviewResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    quality_assessment: Literal["excellent", "good", "acceptable", "needs_revision"]
    factual_issues: list[FactualIssue] = Field(default_factory=list, max_length=100)
    formatting_issues: list[str] = Field(default_factory=list, max_length=100)
    revision_instructions: list[str] = Field(default_factory=list, max_length=100)
    evidence_references: list[EvidenceReference] = Field(
        default_factory=list,
        max_length=200,
    )
    remaining_limitations: list[str] = Field(default_factory=list, max_length=100)

    @property
    def approved_for_completion(self) -> bool:
        return (
            self.approved
            and self.quality_assessment != "needs_revision"
            and not any(issue.severity == "blocking" for issue in self.factual_issues)
        )
