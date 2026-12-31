"""Job discovery ORM models: jobs, sources, imports and saved jobs."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.profile import LOCAL_OWNER_KEY, utcnow

WORKPLACE_TYPES: tuple[str, ...] = ("remote", "hybrid", "onsite", "unknown")
EMPLOYMENT_TYPES: tuple[str, ...] = (
    "full_time",
    "part_time",
    "contract",
    "internship",
    "temporary",
    "freelance",
    "other",
)
SALARY_PERIODS: tuple[str, ...] = ("year", "month", "week", "day", "hour")
JOB_STATUSES: tuple[str, ...] = ("NEW", "SAVED", "DISMISSED", "ARCHIVED", "REVIEW_LATER")
SOURCE_TYPES: tuple[str, ...] = ("manual", "url_import", "api", "feed")
IMPORT_STATUSES: tuple[str, ...] = ("EXTRACTED", "IMPORTED", "FAILED")


class JobSource(Base):
    """A place where jobs are discovered (manual entry, URL import, future feeds)."""

    __tablename__ = "job_sources"
    __table_args__ = (
        UniqueConstraint("source_type", "source_name", name="uq_job_sources_type_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(2048))
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    description: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    jobs: Mapped[list[Job]] = relationship(back_populates="source")
    imports: Mapped[list[JobImport]] = relationship(back_populates="source")


class Job(Base):
    """A normalized job posting stored in the central job database."""

    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "external_job_id", name="uq_jobs_source_external"
        ),
        CheckConstraint(
            "salary_min IS NULL OR salary_min >= 0", name="ck_jobs_salary_min_non_negative"
        ),
        CheckConstraint(
            "salary_max IS NULL OR salary_max >= 0", name="ck_jobs_salary_max_non_negative"
        ),
        CheckConstraint(
            "salary_min IS NULL OR salary_max IS NULL OR salary_max >= salary_min",
            name="ck_jobs_salary_range",
        ),
        CheckConstraint(
            "minimum_experience_years IS NULL OR (minimum_experience_years >= 0 AND minimum_experience_years <= 80)",
            name="ck_jobs_min_experience_range",
        ),
        CheckConstraint(
            "maximum_experience_years IS NULL OR (maximum_experience_years >= 0 AND maximum_experience_years <= 80)",
            name="ck_jobs_max_experience_range",
        ),
        CheckConstraint(
            "minimum_experience_years IS NULL OR maximum_experience_years IS NULL OR maximum_experience_years >= minimum_experience_years",
            name="ck_jobs_experience_range",
        ),
        CheckConstraint(
            "workplace_type IN ('remote', 'hybrid', 'onsite', 'unknown')",
            name="ck_jobs_workplace_type",
        ),
        CheckConstraint(
            "status IN ('NEW', 'SAVED', 'DISMISSED', 'ARCHIVED', 'REVIEW_LATER')",
            name="ck_jobs_status",
        ),
        Index("ix_jobs_title_normalized", "title_normalized"),
        Index("ix_jobs_company_normalized", "company_name_normalized"),
        Index("ix_jobs_job_location", "job_location"),
        Index("ix_jobs_country", "country"),
        Index("ix_jobs_workplace_type", "workplace_type"),
        Index("ix_jobs_employment_type", "employment_type"),
        Index("ix_jobs_experience_level", "experience_level"),
        Index("ix_jobs_source_id", "source_id"),
        Index("ix_jobs_posted_at", "posted_at"),
        Index("ix_jobs_discovered_at", "discovered_at"),
        Index("ix_jobs_status", "status"),
        Index("ix_jobs_content_hash", "content_hash"),
        Index("ix_jobs_application_url_normalized", "application_url_normalized"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    title_normalized: Mapped[str] = mapped_column(String(250), nullable=False)
    company_name: Mapped[str] = mapped_column(String(250), nullable=False)
    company_name_normalized: Mapped[str] = mapped_column(String(250), nullable=False)
    company_website: Mapped[str | None] = mapped_column(String(2048))
    company_location: Mapped[str | None] = mapped_column(String(250))
    job_location: Mapped[str | None] = mapped_column(String(250))
    country: Mapped[str | None] = mapped_column(String(120))
    employment_type: Mapped[str | None] = mapped_column(String(30))
    workplace_type: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    experience_level: Mapped[str | None] = mapped_column(String(100))
    minimum_experience_years: Mapped[float | None] = mapped_column(Float)
    maximum_experience_years: Mapped[float | None] = mapped_column(Float)
    salary_min: Mapped[float | None] = mapped_column(Float)
    salary_max: Mapped[float | None] = mapped_column(Float)
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    salary_period: Mapped[str | None] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(Text)
    requirements: Mapped[str | None] = mapped_column(Text)
    responsibilities: Mapped[str | None] = mapped_column(Text)
    qualifications: Mapped[str | None] = mapped_column(Text)
    benefits: Mapped[str | None] = mapped_column(Text)
    application_url: Mapped[str | None] = mapped_column(String(2048))
    application_url_normalized: Mapped[str | None] = mapped_column(String(2048))
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_sources.id", ondelete="SET NULL")
    )
    source_job_id: Mapped[int | None] = mapped_column(Integer)
    external_job_id: Mapped[str | None] = mapped_column(String(255))
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="NEW")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    source: Mapped[JobSource | None] = relationship(back_populates="jobs")
    saved_entries: Mapped[list[SavedJob]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class JobImport(Base):
    """One URL import attempt and its preview data."""

    __tablename__ = "job_imports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('EXTRACTED', 'IMPORTED', 'FAILED')",
            name="ck_job_imports_status",
        ),
        Index("ix_job_imports_source_id", "source_id"),
        Index("ix_job_imports_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_sources.id", ondelete="SET NULL")
    )
    input_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="EXTRACTED")
    imported_job_id: Mapped[int | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL")
    )
    error_code: Mapped[str | None] = mapped_column(String(60))
    error_message: Mapped[str | None] = mapped_column(String(500))
    preview_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    source: Mapped[JobSource | None] = relationship(back_populates="imports")


class SavedJob(Base):
    """A local user's saved job, private notes and workflow status."""

    __tablename__ = "saved_jobs"
    __table_args__ = (
        UniqueConstraint("job_id", "user_key", name="uq_saved_jobs_job_user"),
        CheckConstraint(
            "user_status IN ('NEW', 'SAVED', 'DISMISSED', 'ARCHIVED', 'REVIEW_LATER')",
            name="ck_saved_jobs_user_status",
        ),
        Index("ix_saved_jobs_user_key", "user_key"),
        Index("ix_saved_jobs_user_status", "user_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_key: Mapped[str] = mapped_column(String(64), nullable=False, default=LOCAL_OWNER_KEY)
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    notes: Mapped[str | None] = mapped_column(Text)
    user_status: Mapped[str] = mapped_column(String(20), nullable=False, default="SAVED")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    job: Mapped[Job] = relationship(back_populates="saved_entries")
