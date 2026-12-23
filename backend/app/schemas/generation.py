from pydantic import BaseModel, ConfigDict, Field


class ResumeGenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_profile_id: str | None = Field(default=None, min_length=36, max_length=36)
    job_description_id: str | None = Field(default=None, min_length=36, max_length=36)
    job_title: str | None = Field(default=None, min_length=2, max_length=300)
    company: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=300)
    raw_job_description: str | None = Field(
        default=None, min_length=10, max_length=50_000
    )
    template_id: str = Field(default="ats_professional", max_length=50)
    resume_title: str | None = Field(default=None, min_length=2, max_length=300)
