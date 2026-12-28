"""Release gate: the runs that the runner made, and triggers that always fire (P6-D29, P6-D32).

One new table, append only like the two of 0006. The triggers of all three become ENABLE ALWAYS:
before, a superuser could switch them off for a session with session_replication_role. No row is
touched. Never edit this file once it has been applied; fix forward with a new migration.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLDER = ("registry_versions", "release_decisions")


def upgrade() -> None:
    op.create_table(
        "release_runs",
        sa.Column("project_id", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.Text(), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("project_id", "content_sha256", name="pk_release_runs"),
        sa.UniqueConstraint("run_id", name="uq_release_runs_run_id"),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.project_id"], name="fk_release_runs_project_id"
        ),
        sa.CheckConstraint("octet_length(content) <= 16777216", name=op.f("ck_release_runs_size")),
        sa.CheckConstraint(
            "content_sha256 = encode(sha256(convert_to(content, 'UTF8')), 'hex')",
            name=op.f("ck_release_runs_hash"),
        ),
    )
    op.execute(
        "CREATE TRIGGER release_runs_append_only BEFORE UPDATE OR DELETE OR TRUNCATE"
        " ON release_runs FOR EACH STATEMENT EXECUTE FUNCTION refuse_change()"
    )
    for table in (*OLDER, "release_runs"):
        op.execute(f"ALTER TABLE {table} ENABLE ALWAYS TRIGGER {table}_append_only")


def downgrade() -> None:
    """Every stored run is lost; versions and decisions stay."""
    for table in OLDER:
        op.execute(f"ALTER TABLE {table} ENABLE TRIGGER {table}_append_only")
    op.drop_table("release_runs")
