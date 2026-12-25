from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.candidate import (
    CertificationEntry,
    ContactInformation,
    EducationEntry,
    EmploymentEntry,
    ProjectEntry,
)


class AdditionalSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=100)
    items: list[str] = Field(default_factory=list, max_length=100)


class SkillCategory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(min_length=1, max_length=100)
    skills: list[str] = Field(min_length=1, max_length=300)


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_type: Literal[
        "employment",
        "project",
        "education",
        "certification",
        "achievement",
    ]
    source_id: str = Field(min_length=1, max_length=36)
    note: str = Field(min_length=1, max_length=500)


class ValidationIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=1000)
    source_reference: EvidenceReference | None = None


class MatchedKeyword(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keyword: str = Field(min_length=1, max_length=200)
    required: bool
    evidence_references: list[EvidenceReference] = Field(
        default_factory=list,
        max_length=20,
    )


class ATSEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    matched_keywords: list[MatchedKeyword] = Field(default_factory=list, max_length=500)
    missing_required_skills: list[str] = Field(default_factory=list, max_length=500)
    missing_preferred_skills: list[str] = Field(default_factory=list, max_length=500)
    coverage: dict[str, float] = Field(default_factory=dict, max_length=20)
    explanation: str = Field(max_length=3000)
    disclaimer: str = (
        "This is an explainable analysis, not a guarantee of employer ATS results."
    )


class ResumeReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    feedback: list[str] = Field(default_factory=list, max_length=100)
    validation_issues: list[ValidationIssue] = Field(
        default_factory=list,
        max_length=100,
    )
    revision_count: int = Field(default=0, ge=0, le=2)


class ResumeDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    contact: ContactInformation
    target_role: str = Field(min_length=1, max_length=300)
    professional_summary: str | None = Field(default=None, max_length=4000)
    technical_skills: list[SkillCategory] = Field(default_factory=list, max_length=30)
    employment: list[EmploymentEntry] = Field(default_factory=list, max_length=50)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=50)
    education: list[EducationEntry] = Field(default_factory=list, max_length=50)
    certifications: list[CertificationEntry] = Field(
        default_factory=list,
        max_length=50,
    )
    achievements: list[str] = Field(default_factory=list, max_length=50)
    additional_sections: list[AdditionalSection] = Field(
        default_factory=dict,
        max_length=30,
    )


class ImprovementProposalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sections: list[
        Literal[
            "professional_summary",
            "technical_skills",
            "experience",
            "projects",
            "overall_relevance",
        ]
    ] = Field(default_factory=list, max_length=5)


class ResumeImprovement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section: Literal[
        "professional_summary",
        "technical_skills",
        "experience",
        "projects",
        "overall_relevance",
    ]
    proposed_content: dict = Field(default_factory=dict)
    rationale: str = Field(min_length=1, max_length=1000)
    evidence_references: list[EvidenceReference] = Field(
        default_factory=list,
        max_length=20,
    )


class ImprovementProposalResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str
    improvements: list[ResumeImprovement] = Field(
        default_factory=list,
        max_length=20,
    )
    provider: str
    model: str


class TargetedImprovementOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    professional_summary: str | None = Field(default=None, max_length=4000)
    technical_skills: list[str] = Field(default_factory=list, max_length=100)
    experience_guidance: str | None = Field(default=None, max_length=2000)
    project_guidance: str | None = Field(default=None, max_length=2000)
    experience_bullets: list[str] = Field(default_factory=list, max_length=50)
    project_descriptions: list[str] = Field(default_factory=list, max_length=50)


class ResumeStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["pending", "running", "completed", "failed", "needs_review"]
    failure: dict[str, str] | None = None
