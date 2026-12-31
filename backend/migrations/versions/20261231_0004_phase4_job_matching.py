"""Phase 4: AI job matching tables (requirements, matches, evidence, settings).

Revision ID: 0004_phase4_job_matching
Revises: 0003_phase3_jobs
Create Date: 2026-12-31
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_phase4_job_matching"
down_revision: Union[str, None] = "0003_phase3_jobs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_requirement_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "job_id",
            sa.Integer(),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("job_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=True),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("extracted_requirements", sa.JSON(), nullable=True),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("extracted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('COMPLETED', 'FAILED')",
            name="ck_job_requirement_analyses_status",
        ),
    )
    op.create_index(
        "ix_job_requirement_analyses_job_id", "job_requirement_analyses", ["job_id"]
    )
    op.create_index(
        "ix_job_requirement_analyses_job_fingerprint",
        "job_requirement_analyses",
        ["job_fingerprint"],
    )

    op.create_table(
        "job_matches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "job_id",
            sa.Integer(),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("user_key", sa.String(length=64), nullable=False),
        sa.Column(
            "requirement_analysis_id",
            sa.Integer(),
            sa.ForeignKey("job_requirement_analyses.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("profile_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=True),
        sa.Column("resume_version", sa.Integer(), nullable=True),
        sa.Column("resume_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("input_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("input_components", sa.JSON(), nullable=False),
        sa.Column("match_score", sa.Float(), nullable=False),
        sa.Column("match_confidence", sa.Float(), nullable=False),
        sa.Column("data_completeness", sa.Float(), nullable=False),
        sa.Column("match_category", sa.String(length=10), nullable=False),
        sa.Column("category_scores", sa.JSON(), nullable=False),
        sa.Column("matching_explanation", sa.JSON(), nullable=False),
        sa.Column("missing_skills", sa.JSON(), nullable=False),
        sa.Column("matching_strengths", sa.JSON(), nullable=False),
        sa.Column("potential_concerns", sa.JSON(), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("algorithm_version", sa.String(length=40), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("scoring_weights", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "match_score >= 0 AND match_score <= 100",
            name="ck_job_matches_score_range",
        ),
        sa.CheckConstraint(
            "match_confidence >= 0 AND match_confidence <= 100",
            name="ck_job_matches_confidence_range",
        ),
        sa.CheckConstraint(
            "data_completeness >= 0 AND data_completeness <= 100",
            name="ck_job_matches_completeness_range",
        ),
        sa.CheckConstraint(
            "match_category IN ('high', 'medium', 'low')",
            name="ck_job_matches_category",
        ),
    )
    op.create_index("ix_job_matches_job_id", "job_matches", ["job_id"])
    op.create_index("ix_job_matches_user_key", "job_matches", ["user_key"])
    op.create_index("ix_job_matches_match_score", "job_matches", ["match_score"])
    op.create_index("ix_job_matches_created_at", "job_matches", ["created_at"])

    op.create_table(
        "job_match_evidence",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "match_id",
            sa.Integer(),
            sa.ForeignKey("job_matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("requirement", sa.Text(), nullable=False),
        sa.Column("user_evidence", sa.Text(), nullable=True),
        sa.Column("job_evidence", sa.Text(), nullable=True),
        sa.Column("match_type", sa.String(length=20), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("source_reference", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "category IN ('skills', 'experience', 'responsibilities', 'education', 'preferences')",
            name="ck_job_match_evidence_category",
        ),
        sa.CheckConstraint(
            "match_type IN ('EXACT', 'ALIAS', 'RELATED', 'MISSING', 'UNKNOWN')",
            name="ck_job_match_evidence_match_type",
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 100",
            name="ck_job_match_evidence_confidence_range",
        ),
    )
    op.create_index("ix_job_match_evidence_match_id", "job_match_evidence", ["match_id"])

    op.create_table(
        "matching_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_key", sa.String(length=64), nullable=False),
        sa.Column("weights", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_key", name="uq_matching_settings_user_key"),
    )


def downgrade() -> None:
    op.drop_table("matching_settings")
    op.drop_table("job_match_evidence")
    op.drop_table("job_matches")
    op.drop_table("job_requirement_analyses")
