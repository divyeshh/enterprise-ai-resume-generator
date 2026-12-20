from pydantic import BaseModel, ConfigDict, Field


class ResumeGenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_profile_id: str = Field(min_length=36, max_length=36)
    job_description_id: str = Field(min_length=36, max_length=36)
    resume_title: str | None = Field(default=None, min_length=2, max_length=300)
