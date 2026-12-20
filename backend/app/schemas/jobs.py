from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class JobDescriptionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=300)
    company: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=300)
    raw_description: str = Field(min_length=10, max_length=50_000)
    employment_type: str | None = Field(default=None, max_length=100)
    seniority_level: str | None = Field(default=None, max_length=100)
    source_url: HttpUrl | None = None


class JobDescriptionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=300)
    company: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=300)
    raw_description: str | None = Field(default=None, min_length=10, max_length=50_000)
    employment_type: str | None = Field(default=None, max_length=100)
    seniority_level: str | None = Field(default=None, max_length=100)
    source_url: HttpUrl | None = None
