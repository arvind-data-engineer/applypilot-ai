"""Manual job entry adapter."""

from __future__ import annotations

from typing import Any

from app.integrations.job_sources.base import (
    JobSourceAdapter,
    NormalizedJob,
    SourceAdapterError,
    SourceExtractionResult,
)
from app.services.job_normalization import (
    normalize_company_name,
    normalize_currency,
    normalize_datetime,
    normalize_employment_type,
    normalize_location,
    normalize_multiline,
    normalize_number,
    normalize_salary_period,
    normalize_title,
    normalize_url,
    normalize_whitespace,
    normalize_workplace_type,
)

IMPORTANT_FIELDS: tuple[str, ...] = (
    "title",
    "company_name",
    "job_location",
    "description",
    "employment_type",
    "workplace_type",
    "salary_min",
    "salary_max",
    "posted_at",
    "application_url",
)


def _as_mapping(payload: Any) -> dict[str, Any]:
    if hasattr(payload, "model_dump"):
        return dict(payload.model_dump())
    if isinstance(payload, dict):
        return dict(payload)
    raise SourceAdapterError("invalid_job_data", "The job data is not valid.")


def compute_missing_fields(job: NormalizedJob) -> list[str]:
    missing: list[str] = []
    for field_name in IMPORTANT_FIELDS:
        value = getattr(job, field_name)
        if field_name == "workplace_type":
            if value in (None, "unknown"):
                missing.append(field_name)
        elif value is None or value == "":
            missing.append(field_name)
    return missing


class ManualSourceAdapter(JobSourceAdapter):
    """Normalize user-entered job fields without inventing missing values."""

    source_type = "manual"
    source_name = "Manual Entry"

    def extract(
        self, *, url: str | None = None, payload: Any | None = None
    ) -> SourceExtractionResult:
        data = _as_mapping(payload)
        salary_min = normalize_number(data.get("salary_min"))
        salary_max = normalize_number(data.get("salary_max"))
        min_exp = normalize_number(data.get("minimum_experience_years"))
        max_exp = normalize_number(data.get("maximum_experience_years"))
        job = NormalizedJob(
            title=normalize_title(data.get("title")),
            company_name=normalize_company_name(data.get("company_name")),
            company_website=normalize_url(data.get("company_website")),
            company_location=normalize_location(data.get("company_location")),
            job_location=normalize_location(data.get("job_location")),
            country=normalize_whitespace(data.get("country")),
            employment_type=normalize_employment_type(data.get("employment_type")),
            workplace_type=normalize_workplace_type(data.get("workplace_type")),
            experience_level=normalize_whitespace(data.get("experience_level")),
            minimum_experience_years=min_exp,
            maximum_experience_years=max_exp,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=normalize_currency(data.get("salary_currency")),
            salary_period=normalize_salary_period(data.get("salary_period")),
            description=normalize_multiline(data.get("description")),
            requirements=normalize_multiline(data.get("requirements")),
            responsibilities=normalize_multiline(data.get("responsibilities")),
            qualifications=normalize_multiline(data.get("qualifications")),
            benefits=normalize_multiline(data.get("benefits")),
            application_url=normalize_url(data.get("application_url")),
            source_job_id=normalize_whitespace(data.get("source_job_id")),
            external_job_id=normalize_whitespace(data.get("external_job_id")),
            posted_at=normalize_datetime(data.get("posted_at")),
            expires_at=normalize_datetime(data.get("expires_at")),
        )
        return SourceExtractionResult(
            source_type=self.source_type,
            source_name=self.source_name,
            extraction_method="manual",
            job=job,
            missing_fields=compute_missing_fields(job),
            input_url=job.application_url,
        )
