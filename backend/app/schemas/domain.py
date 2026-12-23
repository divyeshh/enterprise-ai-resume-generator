from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.candidate import CandidateProfileData


class CandidateProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    profile: CandidateProfileData
    is_master: bool = False
    is_archived: bool = False
    created_at: datetime
    updated_at: datetime


class JobDescriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    company: str | None = None
    location: str | None = None
    raw_description: str
    employment_type: str | None = None
    seniority_level: str | None = None
    source_url: str | None = None
    created_at: datetime
    updated_at: datetime


class ResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    candidate_profile_id: str
    job_description_id: str
    title: str
    template_id: str = "ats_professional"
    generation_status: str
    resume_json: dict | None = None
    ats_evaluation: dict | None = None
    review_results: dict | None = None
    failure_info: dict | None = None
    current_stage: str | None = None
    execution_metadata: dict | None = None
    created_at: datetime
    updated_at: datetime


class ResumeVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    resume_id: str
    change_type: str
    resume_json: dict
    ats_evaluation: dict | None = None
    review_results: dict | None = None
    template_id: str
    created_at: datetime
