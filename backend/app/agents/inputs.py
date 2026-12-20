from typing import Any

from pydantic import BaseModel, ConfigDict


class ProfileAnalyzerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: dict[str, Any]


class ATSOptimizerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: dict[str, Any]
    profile_analysis: dict[str, Any]
    job_description: dict[str, Any]
    retrieved_guidance: dict[str, Any] | None = None


class ResumeWriterInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: dict[str, Any]
    profile_analysis: dict[str, Any]
    ats_analysis: dict[str, Any]
    reviewer_feedback: dict[str, Any] | None = None
    retrieved_guidance: dict[str, Any] | None = None


class ReviewerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: dict[str, Any]
    job_description: dict[str, Any]
    resume_document: dict[str, Any]
    retrieved_guidance: dict[str, Any] | None = None
