"""Phase 3: job discovery tables (jobs, sources, imports, saved jobs).

Revision ID: 0003_phase3_jobs
Revises: 0002_phase2_profile_resumes
Create Date: 2026-12-31
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_phase3_jobs"
down_revision: Union[str, None] = "0002_phase2_profile_resumes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_name", sa.String(length=120), nullable=False),
        sa.Column("source_type", sa.String(length=30), nullable=False),
        sa.Column("base_url", sa.String(length=2048), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_type", "source_name", name="uq_job_sources_type_name"),
    )

    op.create_table(
        "jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("title_normalized", sa.String(length=250), nullable=False),
        sa.Column("company_name", sa.String(length=250), nullable=False),
        sa.Column("company_name_normalized", sa.String(length=250), nullable=False),
        sa.Column("company_website", sa.String(length=2048), nullable=True),
        sa.Column("company_location", sa.String(length=250), nullable=True),
        sa.Column("job_location", sa.String(length=250), nullable=True),
        sa.Column("country", sa.String(length=120), nullable=True),
        sa.Column("employment_type", sa.String(length=30), nullable=True),
        sa.Column("workplace_type", sa.String(length=20), nullable=False),
        sa.Column("experience_level", sa.String(length=100), nullable=True),
        sa.Column("minimum_experience_years", sa.Float(), nullable=True),
        sa.Column("maximum_experience_years", sa.Float(), nullable=True),
        sa.Column("salary_min", sa.Float(), nullable=True),
        sa.Column("salary_max", sa.Float(), nullable=True),
        sa.Column("salary_currency", sa.String(length=3), nullable=True),
        sa.Column("salary_period", sa.String(length=20), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("requirements", sa.Text(), nullable=True),
        sa.Column("responsibilities", sa.Text(), nullable=True),
        sa.Column("qualifications", sa.Text(), nullable=True),
        sa.Column("benefits", sa.Text(), nullable=True),
        sa.Column("application_url", sa.String(length=2048), nullable=True),
        sa.Column("application_url_normalized", sa.String(length=2048), nullable=True),
        sa.Column(
            "source_id",
            sa.Integer(),
            sa.ForeignKey("job_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_job_id", sa.Integer(), nullable=True),
        sa.Column("external_job_id", sa.String(length=255), nullable=True),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_id", "external_job_id", name="uq_jobs_source_external"),
        sa.CheckConstraint(
            "salary_min IS NULL OR salary_min >= 0", name="ck_jobs_salary_min_non_negative"
        ),
        sa.CheckConstraint(
            "salary_max IS NULL OR salary_max >= 0", name="ck_jobs_salary_max_non_negative"
        ),
        sa.CheckConstraint(
            "salary_min IS NULL OR salary_max IS NULL OR salary_max >= salary_min",
            name="ck_jobs_salary_range",
        ),
        sa.CheckConstraint(
            "minimum_experience_years IS NULL OR (minimum_experience_years >= 0 AND minimum_experience_years <= 80)",
            name="ck_jobs_min_experience_range",
        ),
        sa.CheckConstraint(
            "maximum_experience_years IS NULL OR (maximum_experience_years >= 0 AND maximum_experience_years <= 80)",
            name="ck_jobs_max_experience_range",
        ),
        sa.CheckConstraint(
            "minimum_experience_years IS NULL OR maximum_experience_years IS NULL OR maximum_experience_years >= minimum_experience_years",
            name="ck_jobs_experience_range",
        ),
        sa.CheckConstraint(
            "workplace_type IN ('remote', 'hybrid', 'onsite', 'unknown')",
            name="ck_jobs_workplace_type",
        ),
        sa.CheckConstraint(
            "status IN ('NEW', 'SAVED', 'DISMISSED', 'ARCHIVED', 'REVIEW_LATER')",
            name="ck_jobs_status",
        ),
    )
    for index_name, columns in (
        ("ix_jobs_title_normalized", ["title_normalized"]),
        ("ix_jobs_company_normalized", ["company_name_normalized"]),
        ("ix_jobs_job_location", ["job_location"]),
        ("ix_jobs_country", ["country"]),
        ("ix_jobs_workplace_type", ["workplace_type"]),
        ("ix_jobs_employment_type", ["employment_type"]),
        ("ix_jobs_experience_level", ["experience_level"]),
        ("ix_jobs_source_id", ["source_id"]),
        ("ix_jobs_posted_at", ["posted_at"]),
        ("ix_jobs_discovered_at", ["discovered_at"]),
        ("ix_jobs_status", ["status"]),
        ("ix_jobs_content_hash", ["content_hash"]),
        ("ix_jobs_application_url_normalized", ["application_url_normalized"]),
    ):
        op.create_index(index_name, "jobs", columns)

    op.create_table(
        "job_imports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "source_id",
            sa.Integer(),
            sa.ForeignKey("job_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("input_url", sa.String(length=2048), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "imported_job_id",
            sa.Integer(),
            sa.ForeignKey("jobs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("preview_data", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('EXTRACTED', 'IMPORTED', 'FAILED')",
            name="ck_job_imports_status",
        ),
    )
    op.create_index("ix_job_imports_source_id", "job_imports", ["source_id"])
    op.create_index("ix_job_imports_status", "job_imports", ["status"])

    op.create_table(
        "saved_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "job_id",
            sa.Integer(),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("user_key", sa.String(length=64), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("user_status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("job_id", "user_key", name="uq_saved_jobs_job_user"),
        sa.CheckConstraint(
            "user_status IN ('NEW', 'SAVED', 'DISMISSED', 'ARCHIVED', 'REVIEW_LATER')",
            name="ck_saved_jobs_user_status",
        ),
    )
    op.create_index("ix_saved_jobs_job_id", "saved_jobs", ["job_id"])
    op.create_index("ix_saved_jobs_user_key", "saved_jobs", ["user_key"])
    op.create_index("ix_saved_jobs_user_status", "saved_jobs", ["user_status"])


def downgrade() -> None:
    op.drop_table("saved_jobs")
    op.drop_table("job_imports")
    op.drop_table("jobs")
    op.drop_table("job_sources")
