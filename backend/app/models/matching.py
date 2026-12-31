"""Phase 4 AI job matching ORM models.

Tables: requirement analyses, matches, match evidence and matching settings.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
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

REQUIREMENT_ANALYSIS_STATUSES: tuple[str, ...] = ("COMPLETED", "FAILED")
MATCH_CATEGORIES: tuple[str, ...] = ("high", "medium", "low")
EVIDENCE_CATEGORIES: tuple[str, ...] = (
    "skills",
    "experience",
    "responsibilities",
    "education",
    "preferences",
)
EVIDENCE_MATCH_TYPES: tuple[str, ...] = (
    "EXACT",
    "ALIAS",
    "RELATED",
    "MISSING",
    "UNKNOWN",
)


class JobRequirementAnalysis(Base):
    """One AI requirement extraction attempt for a job description."""

    __tablename__ = "job_requirement_analyses"
    __table_args__ = (
        CheckConstraint(
            "status IN ('COMPLETED', 'FAILED')",
            name="ck_job_requirement_analyses_status",
        ),
        Index("ix_job_requirement_analyses_job_id", "job_id"),
        Index("ix_job_requirement_analyses_job_fingerprint", "job_fingerprint"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="COMPLETED")
    job_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    provider: Mapped[str | None] = mapped_column(String(30))
    model: Mapped[str | None] = mapped_column(String(120))
    extracted_requirements: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    error_code: Mapped[str | None] = mapped_column(String(60))
    error_message: Mapped[str | None] = mapped_column(String(500))
    extracted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    job: Mapped[Any] = relationship("Job")


class JobMatch(Base):
    """One stored match result between a job and the verified profile."""

    __tablename__ = "job_matches"
    __table_args__ = (
        CheckConstraint(
            "match_score >= 0 AND match_score <= 100", name="ck_job_matches_score_range"
        ),
        CheckConstraint(
            "match_confidence >= 0 AND match_confidence <= 100",
            name="ck_job_matches_confidence_range",
        ),
        CheckConstraint(
            "data_completeness >= 0 AND data_completeness <= 100",
            name="ck_job_matches_completeness_range",
        ),
        CheckConstraint(
            "match_category IN ('high', 'medium', 'low')",
            name="ck_job_matches_category",
        ),
        Index("ix_job_matches_job_id", "job_id"),
        Index("ix_job_matches_user_key", "user_key"),
        Index("ix_job_matches_match_score", "match_score"),
        Index("ix_job_matches_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    user_key: Mapped[str] = mapped_column(String(64), nullable=False, default=LOCAL_OWNER_KEY)
    requirement_analysis_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_requirement_analyses.id", ondelete="SET NULL")
    )
    profile_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    resume_id: Mapped[int | None] = mapped_column(Integer)
    resume_version: Mapped[int | None] = mapped_column(Integer)
    resume_fingerprint: Mapped[str | None] = mapped_column(String(64))
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    input_components: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    match_score: Mapped[float] = mapped_column(Float, nullable=False)
    match_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    data_completeness: Mapped[float] = mapped_column(Float, nullable=False)
    match_category: Mapped[str] = mapped_column(String(10), nullable=False)
    category_scores: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    matching_explanation: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    missing_skills: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    matching_strengths: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    potential_concerns: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(40), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    scoring_weights: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    job: Mapped[Any] = relationship("Job")
    evidence: Mapped[list[JobMatchEvidence]] = relationship(
        back_populates="match",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="JobMatchEvidence.id",
    )


class JobMatchEvidence(Base):
    """One evidence row supporting a match conclusion."""

    __tablename__ = "job_match_evidence"
    __table_args__ = (
        CheckConstraint(
            "category IN ('skills', 'experience', 'responsibilities', 'education', 'preferences')",
            name="ck_job_match_evidence_category",
        ),
        CheckConstraint(
            "match_type IN ('EXACT', 'ALIAS', 'RELATED', 'MISSING', 'UNKNOWN')",
            name="ck_job_match_evidence_match_type",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 100",
            name="ck_job_match_evidence_confidence_range",
        ),
        Index("ix_job_match_evidence_match_id", "match_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(
        ForeignKey("job_matches.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    requirement: Mapped[str] = mapped_column(Text, nullable=False)
    user_evidence: Mapped[str | None] = mapped_column(Text)
    job_evidence: Mapped[str | None] = mapped_column(Text)
    match_type: Mapped[str] = mapped_column(String(20), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    match: Mapped[JobMatch] = relationship(back_populates="evidence")


class MatchingSettings(Base):
    """Per-user scoring weights for the matching engine."""

    __tablename__ = "matching_settings"
    __table_args__ = (
        UniqueConstraint("user_key", name="uq_matching_settings_user_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_key: Mapped[str] = mapped_column(String(64), nullable=False, default=LOCAL_OWNER_KEY)
    weights: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
