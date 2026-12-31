"""Pydantic schemas for profile, employment, education and skill endpoints."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from app.models.profile import PROFICIENCY_LEVELS, SKILL_CATEGORIES, WORK_ARRANGEMENTS

SkillCategory = Literal[
    "programming_languages",
    "databases",
    "cloud_platforms",
    "data_engineering",
    "data_analytics",
    "frameworks",
    "tools",
    "soft_skills",
    "other",
]
ProficiencyLevel = Literal["beginner", "intermediate", "advanced", "expert"]
WorkArrangement = Literal["remote", "hybrid", "onsite", "flexible"]


def _clean_optional_str(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return value


def _clean_string_list(value: Any) -> Any:
    if value is None:
        return None
    if not isinstance(value, list):
        return value
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise ValueError("List items must be text.")
        text = item.strip()
        if not text:
            continue
        if len(text) > 150:
            raise ValueError("List items must be 150 characters or fewer.")
        key = text.casefold()
        if key not in seen:
            seen.add(key)
            cleaned.append(text)
    if len(cleaned) > 50:
        raise ValueError("At most 50 items are allowed.")
    return cleaned


class ProfileUpdate(BaseModel):
    """Create or partially update the local professional profile.

    Only supplied fields are applied. Explicit null clears a field.
    Unknown values remain null; nothing is invented.
    """

    model_config = ConfigDict(extra="forbid")

    # Personal and contact information
    full_name: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=120)
    linkedin_url: HttpUrl | None = Field(default=None, max_length=2048)
    portfolio_url: HttpUrl | None = Field(default=None, max_length=2048)
    github_url: HttpUrl | None = Field(default=None, max_length=2048)

    # Professional information
    headline: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=10000)
    current_job_title: str | None = Field(default=None, max_length=200)
    current_company: str | None = Field(default=None, max_length=200)
    total_years_experience: float | None = Field(default=None, ge=0, le=80)
    primary_industry: str | None = Field(default=None, max_length=120)

    # Job preferences
    preferred_job_titles: list[str] | None = None
    preferred_employment_types: list[str] | None = None
    preferred_work_locations: list[str] | None = None
    work_arrangement: WorkArrangement | None = None
    expected_salary: float | None = Field(default=None, ge=0, le=10**10)
    current_salary: float | None = Field(default=None, ge=0, le=10**10)
    salary_currency: str | None = Field(default=None, min_length=3, max_length=3)
    notice_period_days: int | None = Field(default=None, ge=0, le=365)

    # Additional information
    certifications: list[str] | None = None
    languages: list[str] | None = None
    work_authorization: str | None = Field(default=None, max_length=200)

    @field_validator(
        "full_name",
        "phone",
        "city",
        "state",
        "country",
        "headline",
        "current_job_title",
        "current_company",
        "primary_industry",
        "work_authorization",
        mode="before",
    )
    @classmethod
    def normalize_optional_strings(cls, value: Any) -> Any:
        return _clean_optional_str(value)

    @field_validator("summary", mode="before")
    @classmethod
    def normalize_summary(cls, value: Any) -> Any:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @field_validator("salary_currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().upper()

    @field_validator(
        "preferred_job_titles",
        "preferred_employment_types",
        "preferred_work_locations",
        "certifications",
        "languages",
        mode="before",
    )
    @classmethod
    def normalize_lists(cls, value: Any) -> Any:
        return _clean_string_list(value)


class ProfileResponse(BaseModel):
    """Stored professional profile."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str | None
    email: str | None
    phone: str | None
    city: str | None
    state: str | None
    country: str | None
    linkedin_url: str | None
    portfolio_url: str | None
    github_url: str | None
    headline: str | None
    summary: str | None
    current_job_title: str | None
    current_company: str | None
    total_years_experience: float | None
    primary_industry: str | None
    preferred_job_titles: list[str] | None
    preferred_employment_types: list[str] | None
    preferred_work_locations: list[str] | None
    work_arrangement: str | None
    expected_salary: float | None
    current_salary: float | None
    salary_currency: str | None
    notice_period_days: int | None
    certifications: list[str] | None
    languages: list[str] | None
    work_authorization: str | None
    created_at: datetime
    updated_at: datetime


# --- Employment history ---


class ExperienceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str = Field(min_length=1, max_length=200)
    job_title: str = Field(min_length=1, max_length=200)
    employment_type: str | None = Field(default=None, max_length=100)
    location: str | None = Field(default=None, max_length=200)
    start_date: date
    end_date: date | None = None
    is_current: bool = False
    responsibilities: str | None = Field(default=None, max_length=10000)
    achievements: str | None = Field(default=None, max_length=10000)
    technologies: list[str] = Field(default_factory=list)

    @field_validator("company_name", "job_title", mode="before")
    @classmethod
    def normalize_required_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator(
        "employment_type", "location", "responsibilities", "achievements", mode="before"
    )
    @classmethod
    def normalize_optional_strings(cls, value: Any) -> Any:
        return _clean_optional_str(value)

    @field_validator("technologies", mode="before")
    @classmethod
    def normalize_technologies(cls, value: Any) -> Any:
        return _clean_string_list(value) or []

    @model_validator(mode="after")
    def validate_dates(self) -> ExperienceCreate:
        if self.is_current and self.end_date is not None:
            raise ValueError("End date must be empty when currently working here.")
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("End date cannot be earlier than start date.")
        return self


class ExperienceUpdate(BaseModel):
    """Partial update. Only supplied fields are changed."""

    model_config = ConfigDict(extra="forbid")

    company_name: str | None = Field(default=None, min_length=1, max_length=200)
    job_title: str | None = Field(default=None, min_length=1, max_length=200)
    employment_type: str | None = Field(default=None, max_length=100)
    location: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool | None = None
    responsibilities: str | None = Field(default=None, max_length=10000)
    achievements: str | None = Field(default=None, max_length=10000)
    technologies: list[str] | None = None

    @field_validator("company_name", "job_title", mode="before")
    @classmethod
    def normalize_required_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator(
        "employment_type", "location", "responsibilities", "achievements", mode="before"
    )
    @classmethod
    def normalize_optional_strings(cls, value: Any) -> Any:
        return _clean_optional_str(value)

    @field_validator("technologies", mode="before")
    @classmethod
    def normalize_technologies(cls, value: Any) -> Any:
        if value is None:
            return None
        return _clean_string_list(value) or []


class ExperienceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_name: str
    job_title: str
    employment_type: str | None
    location: str | None
    start_date: date
    end_date: date | None
    is_current: bool
    responsibilities: str | None
    achievements: str | None
    technologies: list[str]
    created_at: datetime
    updated_at: datetime


# --- Education history ---


class EducationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    institution_name: str = Field(min_length=1, max_length=200)
    degree: str | None = Field(default=None, max_length=200)
    field_of_study: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool = False
    grade: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=10000)

    @field_validator("institution_name", mode="before")
    @classmethod
    def normalize_required_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("degree", "field_of_study", "grade", "description", mode="before")
    @classmethod
    def normalize_optional_strings(cls, value: Any) -> Any:
        return _clean_optional_str(value)

    @model_validator(mode="after")
    def validate_dates(self) -> EducationCreate:
        if self.is_current and self.end_date is not None:
            raise ValueError("End date must be empty when currently studying.")
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("End date cannot be earlier than start date.")
        return self


class EducationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    institution_name: str | None = Field(default=None, min_length=1, max_length=200)
    degree: str | None = Field(default=None, max_length=200)
    field_of_study: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool | None = None
    grade: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=10000)

    @field_validator("institution_name", mode="before")
    @classmethod
    def normalize_required_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("degree", "field_of_study", "grade", "description", mode="before")
    @classmethod
    def normalize_optional_strings(cls, value: Any) -> Any:
        return _clean_optional_str(value)


class EducationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    institution_name: str
    degree: str | None
    field_of_study: str | None
    start_date: date | None
    end_date: date | None
    is_current: bool
    grade: str | None
    description: str | None
    created_at: datetime
    updated_at: datetime


# --- Skills ---


def normalize_skill_name(name: str) -> str:
    return " ".join(name.split()).casefold()


class SkillCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    category: SkillCategory = "other"
    proficiency_level: ProficiencyLevel | None = None
    years_of_experience: float | None = Field(default=None, ge=0, le=80)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: Any) -> Any:
        if isinstance(value, str):
            return " ".join(value.split())
        return value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: Any) -> Any:
        return _clean_optional_str(value)


class SkillUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: SkillCategory | None = None
    proficiency_level: ProficiencyLevel | None = None
    years_of_experience: float | None = Field(default=None, ge=0, le=80)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: Any) -> Any:
        if isinstance(value, str):
            return " ".join(value.split())
        return value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: Any) -> Any:
        return _clean_optional_str(value)


class SkillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    proficiency_level: str | None
    years_of_experience: float | None
    description: str | None
    created_at: datetime
    updated_at: datetime


__all__ = [
    "EducationCreate",
    "EducationResponse",
    "EducationUpdate",
    "ExperienceCreate",
    "ExperienceResponse",
    "ExperienceUpdate",
    "PROFICIENCY_LEVELS",
    "ProfileResponse",
    "ProfileUpdate",
    "SKILL_CATEGORIES",
    "SkillCreate",
    "SkillResponse",
    "SkillUpdate",
    "WORK_ARRANGEMENTS",
    "normalize_skill_name",
]
