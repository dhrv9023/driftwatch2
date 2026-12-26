"""One form of "no content": SQL NULL instead of the JSON value null (ADR-0020 B1).

Never edit this file once it has been applied; fix forward with a new migration.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE request_observations SET content = NULL WHERE content = 'null'::jsonb")


def downgrade() -> None:
    """Nothing to undo: both forms mean "no content", and the older code reads both."""
