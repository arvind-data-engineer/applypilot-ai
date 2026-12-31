"""Phase 1 baseline migration.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-30
"""

from typing import Sequence, Union

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Establish migration infrastructure only.

    Business tables (jobs, resumes, applications, approvals) are added in
    their own phases. Phase 1 intentionally creates no business tables.
    """
    pass


def downgrade() -> None:
    pass
