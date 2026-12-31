"""Pydantic schemas for job discovery endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.job_normalization import (
    normalize_currency,
    normalize_datetime,
    normalize_employment_type,
    normalize_location,
    normalize_multiline,
    normalize_salary_period,
    normalize_title,
    normalize_url,
    normalize_whitespace,
    normalize_workplace_type,
)

JobStatus = Literal["NEW", "SAVED", "DISMISSED", "ARCHIVED", "REVIEW_LATER"]
WorkplaceType = Literal["remote", "hybrid", "onsite", "unknown"]
SalaryPeriod = Literal["year", "month", "week", "day", "hour"]
EmploymentType = Literal[
    "full_time", "part_time", "contract", "internship", "temporary", "freelance", "other"
]


def _clean_optional_str(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return value


def _validate_http_url(value: Any, *, label: str) -> Any:
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    normalized = normalize_url(value)
    if normalized is None:
        raise ValueError(f"{label} must be a valid HTTP or HTTPS URL.")
    return normalized


def _validate_date(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    normalized = normalize_datetime(value)
    if normalized is None:
        raise ValueError("Enter a valid date and time.")
    return normalized


class JobCreate(BaseModel):
    """Manual job entry or confirmed imported job data."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=250)
    company_name: str = Field(min_length=1, max_length=250)
    company_website: str | None = Field(default=None, max_length=2048)
    company_location: str | None = Field(default=None, max_length=250)
    job_location: str | None = Field(default=None, max_length=250)
    country: str | None = Field(default=None, max_length=120)
    employment_type: EmploymentType | None = None
    workplace_type: WorkplaceType = "unknown"
    experience_level: str | None = Field(default=None, max_length=100)
    minimum_experience_years: float | None = Field(default=None, ge=0, le=80)
    maximum_experience_years: float | None = Field(default=None, ge=0, le=80)
    salary_min: float | None = Field(default=None, ge=0, le=10**12)
    salary_max: float | None = Field(default=None, ge=0, le=10**12)
    salary_currency: str | None = Field(default=None, min_length=3, max_length=3)
    salary_period: SalaryPeriod | None = None
    description: str | None = Field(default=None, max_length=100_000)
    requirements: str | None = Field(default=None, max_length=50_000)
    responsibilities: str | None = Field(default=None, max_length=50_000)
    qualifications: str | None = Field(default=None, max_length=50_000)
    benefits: str | None = Field(default=None, max_length=50_000)
    application_url: str | None = Field(default=None, max_length=2048)
    source_job_id: str | None = Field(default=None, max_length=255)
    external_job_id: str | None = Field(default=None, max_length=255)
    posted_at: datetime | None = None
    expires_at: datetime | None = None

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title_field(cls, value: Any) -> Any:
        cleaned = normalize_title(value)
        if not cleaned:
            raise ValueError("Job title is required.")
        return cleaned

    @field_validator("company_name", mode="before")
    @classmethod
    def normalize_company_field(cls, value: Any) -> Any:
        if isinstance(value, str):
            cleaned = " ".join(value.split())
            if not cleaned:
                raise ValueError("Company name is required.")
            return cleaned
        return value

    @field_validator("company_website", mode="before")
    @classmethod
    def validate_company_website(cls, value: Any) -> Any:
        return _validate_http_url(value, label="Company website")

    @field_validator("application_url", mode="before")
    @classmethod
    def validate_application_url(cls, value: Any) -> Any:
        return _validate_http_url(value, label="Application URL")

    @field_validator("company_location", "job_location", mode="before")
    @classmethod
    def normalize_location_fields(cls, value: Any) -> Any:
        return normalize_location(value)

    @field_validator("country", mode="before")
    @classmethod
    def normalize_country(cls, value: Any) -> Any:
        return normalize_whitespace(value)

    @field_validator("employment_type", mode="before")
    @classmethod
    def normalize_employment(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        normalized = normalize_employment_type(value)
        if normalized is None:
            return None
        return normalized

    @field_validator("workplace_type", mode="before")
    @classmethod
    def normalize_workplace(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "unknown"
        return normalize_workplace_type(value)

    @field_validator("experience_level", mode="before")
    @classmethod
    def normalize_experience_level(cls, value: Any) -> Any:
        return normalize_whitespace(value)

    @field_validator("salary_currency", mode="before")
    @classmethod
    def normalize_currency_field(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        normalized = normalize_currency(value)
        if normalized is None:
            raise ValueError("Use a three-letter currency code such as USD.")
        return normalized

    @field_validator("salary_period", mode="before")
    @classmethod
    def normalize_period_field(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        normalized = normalize_salary_period(value)
        if normalized is None:
            raise ValueError("Salary period must be year, month, week, day or hour.")
        return normalized

    @field_validator("description", "requirements", "responsibilities", "qualifications", "benefits", mode="before")
    @classmethod
    def normalize_text_fields(cls, value: Any) -> Any:
        return normalize_multiline(value)

    @field_validator("source_job_id", "external_job_id", mode="before")
    @classmethod
    def normalize_optional_ids(cls, value: Any) -> Any:
        return normalize_whitespace(value)

    @field_validator("posted_at", "expires_at", mode="before")
    @classmethod
    def normalize_date_fields(cls, value: Any) -> Any:
        return _validate_date(value)

    @model_validator(mode="after")
    def validate_ranges(self) -> JobCreate:
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError("Maximum salary cannot be less than minimum salary.")
        if (
            self.minimum_experience_years is not None
            and self.maximum_experience_years is not None
            and self.maximum_experience_years < self.minimum_experience_years
        ):
            raise ValueError(
                "Maximum experience cannot be less than minimum experience."
            )
        if (
            self.posted_at is not None
            and self.expires_at is not None
            and self.expires_at < self.posted_at
        ):
            raise ValueError("Expiry date cannot be earlier than posting date.")
        return self


class JobUpdate(BaseModel):
    """Partial job update. Only supplied fields are changed."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=250)
    company_name: str | None = Field(default=None, min_length=1, max_length=250)
    company_website: str | None = Field(default=None, max_length=2048)
    company_location: str | None = Field(default=None, max_length=250)
    job_location: str | None = Field(default=None, max_length=250)
    country: str | None = Field(default=None, max_length=120)
    employment_type: EmploymentType | None = None
    workplace_type: WorkplaceType | None = None
    experience_level: str | None = Field(default=None, max_length=100)
    minimum_experience_years: float | None = Field(default=None, ge=0, le=80)
    maximum_experience_years: float | None = Field(default=None, ge=0, le=80)
    salary_min: float | None = Field(default=None, ge=0, le=10**12)
    salary_max: float | None = Field(default=None, ge=0, le=10**12)
    salary_currency: str | None = Field(default=None, min_length=3, max_length=3)
    salary_period: SalaryPeriod | None = None
    description: str | None = Field(default=None, max_length=100_000)
    requirements: str | None = Field(default=None, max_length=50_000)
    responsibilities: str | None = Field(default=None, max_length=50_000)
    qualifications: str | None = Field(default=None, max_length=50_000)
    benefits: str | None = Field(default=None, max_length=50_000)
    application_url: str | None = Field(default=None, max_length=2048)
    source_job_id: str | None = Field(default=None, max_length=255)
    external_job_id: str | None = Field(default=None, max_length=255)
    posted_at: datetime | None = None
    expires_at: datetime | None = None

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title_field(cls, value: Any) -> Any:
        if value is None:
            return None
        cleaned = normalize_title(value)
        if not cleaned:
            raise ValueError("Job title is required.")
        return cleaned

    @field_validator("company_name", mode="before")
    @classmethod
    def normalize_company_field(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = " ".join(value.split())
            if not cleaned:
                raise ValueError("Company name is required.")
            return cleaned
        return value

    @field_validator("company_website", mode="before")
    @classmethod
    def validate_company_website(cls, value: Any) -> Any:
        return _validate_http_url(value, label="Company website")

    @field_validator("application_url", mode="before")
    @classmethod
    def validate_application_url(cls, value: Any) -> Any:
        return _validate_http_url(value, label="Application URL")

    @field_validator("company_location", "job_location", mode="before")
    @classmethod
    def normalize_location_fields(cls, value: Any) -> Any:
        return normalize_location(value)

    @field_validator("country", mode="before")
    @classmethod
    def normalize_country(cls, value: Any) -> Any:
        return normalize_whitespace(value)

    @field_validator("employment_type", mode="before")
    @classmethod
    def normalize_employment(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return normalize_employment_type(value)

    @field_validator("workplace_type", mode="before")
    @classmethod
    def normalize_workplace(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return normalize_workplace_type(value)

    @field_validator("experience_level", mode="before")
    @classmethod
    def normalize_experience_level(cls, value: Any) -> Any:
        return normalize_whitespace(value)

    @field_validator("salary_currency", mode="before")
    @classmethod
    def normalize_currency_field(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        normalized = normalize_currency(value)
        if normalized is None:
            raise ValueError("Use a three-letter currency code such as USD.")
        return normalized

    @field_validator("salary_period", mode="before")
    @classmethod
    def normalize_period_field(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        normalized = normalize_salary_period(value)
        if normalized is None:
            raise ValueError("Salary period must be year, month, week, day or hour.")
        return normalized

    @field_validator("description", "requirements", "responsibilities", "qualifications", "benefits", mode="before")
    @classmethod
    def normalize_text_fields(cls, value: Any) -> Any:
        return normalize_multiline(value)

    @field_validator("source_job_id", "external_job_id", mode="before")
    @classmethod
    def normalize_optional_ids(cls, value: Any) -> Any:
        return normalize_whitespace(value)

    @field_validator("posted_at", "expires_at", mode="before")
    @classmethod
    def normalize_date_fields(cls, value: Any) -> Any:
        return _validate_date(value)

    @model_validator(mode="after")
    def validate_supplied_ranges(self) -> JobUpdate:
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError("Maximum salary cannot be less than minimum salary.")
        if (
            self.minimum_experience_years is not None
            and self.maximum_experience_years is not None
            and self.maximum_experience_years < self.minimum_experience_years
        ):
            raise ValueError(
                "Maximum experience cannot be less than minimum experience."
            )
        if (
            self.posted_at is not None
            and self.expires_at is not None
            and self.expires_at < self.posted_at
        ):
            raise ValueError("Expiry date cannot be earlier than posting date.")
        return self


class JobPreview(BaseModel):
    """Normalized extracted job data shown before import confirmation."""

    model_config = ConfigDict(extra="ignore")

    title: str | None = None
    company_name: str | None = None
    company_website: str | None = None
    company_location: str | None = None
    job_location: str | None = None
    country: str | None = None
    employment_type: str | None = None
    workplace_type: str = "unknown"
    experience_level: str | None = None
    minimum_experience_years: float | None = None
    maximum_experience_years: float | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    salary_period: str | None = None
    description: str | None = None
    requirements: str | None = None
    responsibilities: str | None = None
    qualifications: str | None = None
    benefits: str | None = None
    application_url: str | None = None
    source_job_id: str | None = None
    external_job_id: str | None = None
    posted_at: datetime | None = None
    expires_at: datetime | None = None


class DuplicateCandidate(BaseModel):
    job_id: int
    title: str
    company_name: str
    job_location: str | None = None
    application_url: str | None = None
    source_id: int | None = None
    source_name: str | None = None
    source_type: str | None = None
    reasons: list[str]


class JobResponse(BaseModel):
    id: int
    title: str
    company_name: str
    company_website: str | None
    company_location: str | None
    job_location: str | None
    country: str | None
    employment_type: str | None
    workplace_type: str
    experience_level: str | None
    minimum_experience_years: float | None
    maximum_experience_years: float | None
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    salary_period: str | None
    description: str | None
    requirements: str | None
    responsibilities: str | None
    qualifications: str | None
    benefits: str | None
    application_url: str | None
    source_id: int | None
    source_name: str | None
    source_type: str | None
    source_job_id: int | None
    external_job_id: str | None
    posted_at: datetime | None
    expires_at: datetime | None
    discovered_at: datetime
    last_seen_at: datetime
    status: str
    content_hash: str
    is_saved: bool
    saved_at: datetime | None
    notes: str | None
    user_status: str | None
    created_at: datetime
    updated_at: datetime


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class JobListResponse(BaseModel):
    items: list[JobResponse]
    total: int
    page: int
    page_size: int
    pages: int
    sort: str


class SavedJobResponse(BaseModel):
    id: int
    job_id: int
    user_key: str
    saved_at: datetime
    notes: str | None
    user_status: str
    created_at: datetime
    updated_at: datetime
    job: JobResponse


class SavedJobListResponse(BaseModel):
    items: list[SavedJobResponse]
    total: int
    page: int
    page_size: int
    pages: int


class JobStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: JobStatus


class JobNotesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class ImportPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=1, max_length=2048)


class ImportPreviewResponse(BaseModel):
    import_id: int
    input_url: str
    source_id: int | None
    source_name: str
    source_type: str
    extraction_method: str | None
    status: str
    job: JobPreview | None
    missing_fields: list[str]
    notes: list[str]
    duplicates: list[DuplicateCandidate]
    error_code: str | None
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


class JobImportResponse(BaseModel):
    id: int
    source_id: int | None
    source_name: str | None
    source_type: str | None
    input_url: str
    status: str
    imported_job_id: int | None
    error_code: str | None
    error_message: str | None
    extraction_method: str | None
    extracted_job: JobPreview | None
    missing_fields: list[str]
    notes: list[str]
    started_at: datetime
    completed_at: datetime | None
    created_at: datetime


class JobImportListResponse(BaseModel):
    items: list[JobImportResponse]
    total: int
    page: int
    page_size: int
    pages: int


class ImportConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    import_id: int
    job: JobCreate
    allow_duplicate: bool = False
    merge_into_job_id: int | None = None


class ImportConfirmResponse(BaseModel):
    job: JobResponse
    import_record: JobImportResponse
    merged: bool


__all__ = [
    "DuplicateCandidate",
    "ImportConfirmRequest",
    "ImportConfirmResponse",
    "ImportPreviewRequest",
    "ImportPreviewResponse",
    "JobCreate",
    "JobImportListResponse",
    "JobImportResponse",
    "JobListResponse",
    "JobNotesUpdate",
    "JobPreview",
    "JobResponse",
    "JobStatusUpdate",
    "JobUpdate",
    "SavedJobListResponse",
    "SavedJobResponse",
    "_escape_like",
]
