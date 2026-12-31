"""Common job source adapter interface and normalized job models."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class NormalizedJob(BaseModel):
    """Normalized job data returned by every source adapter.

    Every field is optional because discovered information can be incomplete.
    Missing data stays None; nothing is invented.
    """

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=250)
    company_name: str | None = Field(default=None, max_length=250)
    company_website: str | None = Field(default=None, max_length=2048)
    company_location: str | None = Field(default=None, max_length=250)
    job_location: str | None = Field(default=None, max_length=250)
    country: str | None = Field(default=None, max_length=120)
    employment_type: str | None = Field(default=None, max_length=30)
    workplace_type: str = "unknown"
    experience_level: str | None = Field(default=None, max_length=100)
    minimum_experience_years: float | None = Field(default=None, ge=0, le=80)
    maximum_experience_years: float | None = Field(default=None, ge=0, le=80)
    salary_min: float | None = Field(default=None, ge=0)
    salary_max: float | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default=None, max_length=3)
    salary_period: str | None = Field(default=None, max_length=20)
    description: str | None = None
    requirements: str | None = None
    responsibilities: str | None = None
    qualifications: str | None = None
    benefits: str | None = None
    application_url: str | None = Field(default=None, max_length=2048)
    source_job_id: str | None = Field(default=None, max_length=255)
    external_job_id: str | None = Field(default=None, max_length=255)
    posted_at: datetime | None = None
    expires_at: datetime | None = None


class SourceExtractionResult(BaseModel):
    """Result of a source adapter extraction, including missing information."""

    model_config = ConfigDict(extra="forbid")

    source_type: str
    source_name: str
    extraction_method: str
    job: NormalizedJob
    missing_fields: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    input_url: str | None = None
    original_metadata: dict[str, Any] = Field(default_factory=dict)


class SourceAdapterError(Exception):
    """Safe adapter error with a stable code and user-facing message."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class JobSourceAdapter(ABC):
    """Base interface for all job discovery source adapters."""

    source_type: str
    source_name: str

    @abstractmethod
    def extract(self, *, url: str | None = None, payload: Any | None = None) -> SourceExtractionResult:
        """Return normalized job data from this source."""
