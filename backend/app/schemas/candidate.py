from datetime import date as DateType
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, model_validator

MAX_ITEMS = 50
NonEmptyString = Annotated[str, Field(min_length=1, max_length=300)]
ShortText = Annotated[str, Field(max_length=2000)]


class ContactInformation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: Annotated[str, Field(min_length=2, max_length=200)]
    email: EmailStr
    phone: Annotated[str | None, Field(max_length=50)] = None
    location: Annotated[str | None, Field(max_length=200)] = None
    links: list["ProfessionalLink"] = Field(default_factory=list, max_length=20)


class ProfessionalLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: NonEmptyString
    url: HttpUrl


class EmploymentEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str | None, Field(max_length=36)] = None
    employer: NonEmptyString
    job_title: NonEmptyString
    location: Annotated[str | None, Field(max_length=200)] = None
    start_date: DateType
    end_date: DateType | None = None
    is_current: bool = False
    responsibilities: list[ShortText] = Field(
        default_factory=list,
        max_length=MAX_ITEMS,
    )
    achievements: list[ShortText] = Field(default_factory=list, max_length=MAX_ITEMS)
    technologies: list[NonEmptyString] = Field(
        default_factory=list,
        max_length=MAX_ITEMS,
    )

    @model_validator(mode="after")
    def validate_dates(self) -> "EmploymentEntry":
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("End date cannot precede start date")
        if self.is_current and self.end_date is not None:
            raise ValueError("Current employment cannot have an end date")
        if not self.is_current and self.end_date is None:
            raise ValueError("Past employment requires an end date")
        return self


class EducationEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str | None, Field(max_length=36)] = None
    institution: NonEmptyString
    degree: Annotated[str | None, Field(max_length=300)] = None
    field_of_study: Annotated[str | None, Field(max_length=300)] = None
    start_date: DateType | None = None
    end_date: DateType | None = None
    description: ShortText | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "EducationEntry":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("Education end date cannot precede start date")
        return self


class ProjectEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str | None, Field(max_length=36)] = None
    name: NonEmptyString
    description: ShortText
    business_problem: ShortText | None = None
    responsibilities: list[ShortText] = Field(
        default_factory=list,
        max_length=MAX_ITEMS,
    )
    technologies: list[NonEmptyString] = Field(
        default_factory=list,
        max_length=MAX_ITEMS,
    )
    results: list[ShortText] = Field(default_factory=list, max_length=MAX_ITEMS)
    url: HttpUrl | None = None


class CertificationEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str | None, Field(max_length=36)] = None
    name: NonEmptyString
    issuer: NonEmptyString
    issue_date: DateType | None = None
    expiration_date: DateType | None = None
    credential_id: Annotated[str | None, Field(max_length=200)] = None
    url: HttpUrl | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "CertificationEntry":
        if (
            self.issue_date
            and self.expiration_date
            and self.expiration_date < self.issue_date
        ):
            raise ValueError("Certification expiration cannot precede issue date")
        return self


class AchievementEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str | None, Field(max_length=36)] = None
    title: NonEmptyString
    description: ShortText
    date: DateType | None = None


class LanguageEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: NonEmptyString
    proficiency: Literal["beginner", "intermediate", "advanced", "native"]


class CareerPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: NonEmptyString
    preferred_locations: list[NonEmptyString] = Field(
        default_factory=list,
        max_length=20,
    )
    employment_types: list[
        Literal["full_time", "part_time", "contract", "internship", "temporary"]
    ] = Field(default_factory=list, max_length=10)
    work_preferences: list[NonEmptyString] = Field(
        default_factory=list,
        max_length=20,
    )


class CandidateProfileData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact: ContactInformation
    professional_summary: Annotated[
        str | None,
        Field(max_length=4000),
    ] = None
    technical_skills: dict[
        Annotated[str, Field(min_length=1, max_length=100)],
        Annotated[list[NonEmptyString], Field(max_length=MAX_ITEMS)],
    ] = Field(default_factory=dict, max_length=30)
    employment: list[EmploymentEntry] = Field(
        default_factory=list,
        max_length=MAX_ITEMS,
    )
    education: list[EducationEntry] = Field(
        default_factory=list,
        max_length=MAX_ITEMS,
    )
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=MAX_ITEMS)
    certifications: list[CertificationEntry] = Field(
        default_factory=list,
        max_length=MAX_ITEMS,
    )
    achievements: list[AchievementEntry] = Field(
        default_factory=list,
        max_length=MAX_ITEMS,
    )
    languages: list[LanguageEntry] = Field(
        default_factory=list,
        max_length=20,
    )
    career_preferences: CareerPreferences


class CandidateProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, Field(min_length=2, max_length=300)]
    profile: CandidateProfileData


class CandidateProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str | None, Field(min_length=2, max_length=300)] = None
    profile: dict | None = None

