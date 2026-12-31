"""Professional profile, employment, education and skill ORM models."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

LOCAL_OWNER_KEY = "local"

SKILL_CATEGORIES: tuple[str, ...] = (
    "programming_languages",
    "databases",
    "cloud_platforms",
    "data_engineering",
    "data_analytics",
    "frameworks",
    "tools",
    "soft_skills",
    "other",
)

PROFICIENCY_LEVELS: tuple[str, ...] = (
    "beginner",
    "intermediate",
    "advanced",
    "expert",
)

WORK_ARRANGEMENTS: tuple[str, ...] = ("remote", "hybrid", "onsite", "flexible")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserProfile(Base):
    """Single local professional profile, ready for future user ownership."""

    __tablename__ = "user_profiles"
    __table_args__ = (
        UniqueConstraint("owner_key", name="uq_user_profiles_owner_key"),
        CheckConstraint(
            "total_years_experience IS NULL OR (total_years_experience >= 0 AND total_years_experience <= 80)",
            name="ck_user_profiles_years_experience_range",
        ),
        CheckConstraint(
            "expected_salary IS NULL OR expected_salary >= 0",
            name="ck_user_profiles_expected_salary_non_negative",
        ),
        CheckConstraint(
            "current_salary IS NULL OR current_salary >= 0",
            name="ck_user_profiles_current_salary_non_negative",
        ),
        CheckConstraint(
            "notice_period_days IS NULL OR (notice_period_days >= 0 AND notice_period_days <= 365)",
            name="ck_user_profiles_notice_period_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False, default=LOCAL_OWNER_KEY)

    # Personal and contact information
    full_name: Mapped[str | None] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(50))
    city: Mapped[str | None] = mapped_column(String(120))
    state: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str | None] = mapped_column(String(120))
    linkedin_url: Mapped[str | None] = mapped_column(String(2048))
    portfolio_url: Mapped[str | None] = mapped_column(String(2048))
    github_url: Mapped[str | None] = mapped_column(String(2048))

    # Professional information
    headline: Mapped[str | None] = mapped_column(String(200))
    summary: Mapped[str | None] = mapped_column(Text)
    current_job_title: Mapped[str | None] = mapped_column(String(200))
    current_company: Mapped[str | None] = mapped_column(String(200))
    total_years_experience: Mapped[float | None] = mapped_column(Float)
    primary_industry: Mapped[str | None] = mapped_column(String(120))

    # Job preferences
    preferred_job_titles: Mapped[list[str] | None] = mapped_column(JSON)
    preferred_employment_types: Mapped[list[str] | None] = mapped_column(JSON)
    preferred_work_locations: Mapped[list[str] | None] = mapped_column(JSON)
    work_arrangement: Mapped[str | None] = mapped_column(String(20))
    expected_salary: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    current_salary: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    notice_period_days: Mapped[int | None] = mapped_column(Integer)

    # Additional information
    certifications: Mapped[list[str] | None] = mapped_column(JSON)
    languages: Mapped[list[str] | None] = mapped_column(JSON)
    work_authorization: Mapped[str | None] = mapped_column(String(200))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    experiences: Mapped[list[ProfileExperience]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    education: Mapped[list[ProfileEducation]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    skills: Mapped[list[ProfileSkill]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ProfileExperience(Base):
    """One employment history record."""

    __tablename__ = "profile_experiences"
    __table_args__ = (
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="ck_profile_experiences_end_after_start",
        ),
        CheckConstraint(
            "NOT (is_current AND end_date IS NOT NULL)",
            name="ck_profile_experiences_current_has_no_end",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    job_title: Mapped[str] = mapped_column(String(200), nullable=False)
    employment_type: Mapped[str | None] = mapped_column(String(100))
    location: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    responsibilities: Mapped[str | None] = mapped_column(Text)
    achievements: Mapped[str | None] = mapped_column(Text)
    technologies: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    profile: Mapped[UserProfile] = relationship(back_populates="experiences")


class ProfileEducation(Base):
    """One education history record."""

    __tablename__ = "profile_education"
    __table_args__ = (
        CheckConstraint(
            "start_date IS NULL OR end_date IS NULL OR end_date >= start_date",
            name="ck_profile_education_end_after_start",
        ),
        CheckConstraint(
            "NOT (is_current AND end_date IS NOT NULL)",
            name="ck_profile_education_current_has_no_end",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    institution_name: Mapped[str] = mapped_column(String(200), nullable=False)
    degree: Mapped[str | None] = mapped_column(String(200))
    field_of_study: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    grade: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    profile: Mapped[UserProfile] = relationship(back_populates="education")


class ProfileSkill(Base):
    """One user-managed professional or technical skill."""

    __tablename__ = "profile_skills"
    __table_args__ = (
        UniqueConstraint("profile_id", "name_normalized", name="uq_profile_skills_profile_name"),
        CheckConstraint(
            "years_of_experience IS NULL OR (years_of_experience >= 0 AND years_of_experience <= 80)",
            name="ck_profile_skills_years_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    name_normalized: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="other")
    proficiency_level: Mapped[str | None] = mapped_column(String(20))
    years_of_experience: Mapped[float | None] = mapped_column(Float)
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    profile: Mapped[UserProfile] = relationship(back_populates="skills")
