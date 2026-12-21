from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume: dict = Field(min_length=1)
    format: Literal["pdf", "docx"]
    template_id: Literal["ats_professional"] = "ats_professional"
