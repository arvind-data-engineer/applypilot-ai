"""Add local reusable application answers.

Revision ID: 0005_answer_memory
Revises: 0004_phase4_job_matching
Create Date: 2026-12-31
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_answer_memory"
down_revision: Union[str, None] = "0004_phase4_job_matching"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "answer_memories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_key", sa.String(length=64), nullable=False),
        sa.Column("question_hash", sa.String(length=64), nullable=False),
        sa.Column("normalized_question", sa.Text(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=True),
        sa.Column("use_count", sa.Integer(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "owner_key", "question_hash", name="uq_answer_memories_owner_question"
        ),
    )
    op.create_index(
        "ix_answer_memories_owner_key", "answer_memories", ["owner_key"]
    )


def downgrade() -> None:
    op.drop_index("ix_answer_memories_owner_key", table_name="answer_memories")
    op.drop_table("answer_memories")
