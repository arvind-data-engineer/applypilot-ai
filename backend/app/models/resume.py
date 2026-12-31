"""Resume metadata, extraction and extraction item ORM models."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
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

EXTRACTION_STATUSES: tuple[str, ...] = (
    "PENDING",
    "PROCESSING",
    "COMPLETED",
    "FAILED",
    "NEEDS_REVIEW",
)

EXTRACTION_ITEM_STATUSES: tuple[str, ...] = ("suggested", "confirmed", "rejected")

EXTRACTION_ITEM_TYPES: tuple[str, ...] = (
    "profile_field",
    "skill",
    "experience",
    "education",
)


class Resume(Base):
    """Metadata for a privately stored resume file."""

    __tablename__ = "resumes"
    __table_args__ = (
        UniqueConstraint("owner_key", "sha256", name="uq_resumes_owner_sha256"),
        CheckConstraint("file_size_bytes > 0", name="ck_resumes_size_positive"),
        CheckConstraint("version_number >= 1", name="ck_resumes_version_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_key: Mapped[str] = mapped_column(
        String(64), nullable=False, default=LOCAL_OWNER_KEY, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    extraction_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING"
    )
    extraction_error: Mapped[str | None] = mapped_column(String(500))
    extracted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    extraction: Mapped[ResumeExtraction | None] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=False,
    )


class ResumeExtraction(Base):
    """Deterministic text extraction result for one resume."""

    __tablename__ = "resume_extractions"
    __table_args__ = (
        UniqueConstraint("resume_id", name="uq_resume_extractions_resume_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    extractor: Mapped[str] = mapped_column(String(40), nullable=False, default="deterministic")
    extracted_text: Mapped[str | None] = mapped_column(Text)
    error_message: Mapped[str | None] = mapped_column(String(500))
    extracted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    resume: Mapped[Resume] = relationship(back_populates="extraction")
    items: Mapped[list[ResumeExtractionItem]] = relationship(
        back_populates="extraction",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ResumeExtractionItem.id",
    )


class ResumeExtractionItem(Base):
    """One unverified suggestion extracted from a resume."""

    __tablename__ = "resume_extraction_items"
    __table_args__ = (
        CheckConstraint(
            "status IN ('suggested', 'confirmed', 'rejected')",
            name="ck_resume_extraction_items_status",
        ),
        CheckConstraint(
            "item_type IN ('profile_field', 'skill', 'experience', 'education')",
            name="ck_resume_extraction_items_item_type",
        ),
        Index("ix_resume_extraction_items_extraction_id", "extraction_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    extraction_id: Mapped[int] = mapped_column(
        ForeignKey("resume_extractions.id", ondelete="CASCADE"), nullable=False
    )
    item_type: Mapped[str] = mapped_column(String(20), nullable=False)
    field_name: Mapped[str | None] = mapped_column(String(50))
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    suggested_value: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    reviewed_value: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    evidence: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="suggested")
    target_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    extraction: Mapped[ResumeExtraction] = relationship(back_populates="items")
