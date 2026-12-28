"""The optional fields of contract 1.1: estimated token counts and the billed cost.

ADR-0021 D3 and D4.

Nullable columns without a default, so PostgreSQL changes no stored row. Never edit this file once
it has been applied; fix forward with a new migration.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "request_observations"
COUNTS = ("estimated_input_tokens", "estimated_output_tokens", "estimated_total_tokens")


def upgrade() -> None:
    for name in COUNTS:
        op.add_column(TABLE, sa.Column(name, sa.BigInteger()))
    op.add_column(TABLE, sa.Column("billed_cost_amount", sa.Numeric(24, 12)))
    op.add_column(TABLE, sa.Column("billed_cost_currency", sa.Text()))


def downgrade() -> None:
    """The estimates and billed costs stored since the upgrade are lost; the events stay."""
    for name in ("billed_cost_currency", "billed_cost_amount", *reversed(COUNTS)):
        op.drop_column(TABLE, name)
