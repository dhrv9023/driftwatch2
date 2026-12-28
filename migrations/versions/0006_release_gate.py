"""Release gate: registered versions and release decisions (roadmap Phase 6, ADR-0022 D1, D3, D21).

New tables only; no table with events or evaluations is touched. Both tables are append only: a
trigger refuses UPDATE, DELETE and TRUNCATE, whoever asks. The database also checks the hash of
every content. Never edit this file once it has been applied; fix forward with a new migration.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("registry_versions", "release_decisions")


def _hash_of(column: str) -> str:
    return f"{column}_sha256 = encode(sha256(convert_to({column}, 'UTF8')), 'hex')"


def upgrade() -> None:
    op.create_table(
        "registry_versions",
        sa.Column("project_id", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("version", sa.BigInteger(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint(
            "project_id", "kind", "name", "version", name="pk_registry_versions"
        ),
        sa.UniqueConstraint(
            "project_id", "kind", "name", "content_sha256", name="uq_registry_versions_content"
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.project_id"], name="fk_registry_versions_project_id"
        ),
        sa.CheckConstraint(
            "kind IN ('prompt', 'model', 'retrieval', 'release')",
            name=op.f("ck_registry_versions_kind"),
        ),
        sa.CheckConstraint(
            "version BETWEEN 1 AND 999999999", name=op.f("ck_registry_versions_version")
        ),
        sa.CheckConstraint(
            "octet_length(content) <= 65536", name=op.f("ck_registry_versions_size")
        ),
        sa.CheckConstraint(_hash_of("content"), name=op.f("ck_registry_versions_hash")),
    )
    op.create_table(
        "release_decisions",
        sa.Column("decision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.Text(), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("policy_id", sa.Text(), nullable=False),
        sa.Column("policy_version", sa.Text(), nullable=False),
        sa.Column("policy_sha256", sa.Text(), nullable=False),
        sa.Column("run_sha256", sa.Text(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("artifact", sa.Text(), nullable=False),
        sa.Column("artifact_sha256", sa.Text(), nullable=False),
        sa.Column("previous_sha256", sa.Text(), nullable=False),
        sa.Column("chain_sha256", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("decision_id", name="pk_release_decisions"),
        sa.UniqueConstraint("project_id", "sequence", name="uq_release_decisions_sequence"),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.project_id"], name="fk_release_decisions_project_id"
        ),
        sa.CheckConstraint(
            "outcome IN ('pass', 'regression', 'invalid', 'inconclusive')",
            name=op.f("ck_release_decisions_outcome"),
        ),
        sa.CheckConstraint("sequence >= 1", name=op.f("ck_release_decisions_sequence")),
        sa.CheckConstraint(
            "octet_length(artifact) <= 1048576", name=op.f("ck_release_decisions_size")
        ),
        sa.CheckConstraint(_hash_of("artifact"), name=op.f("ck_release_decisions_hash")),
    )
    op.execute(
        "CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN "
        "RAISE EXCEPTION 'append only: % on % is refused', TG_OP, TG_TABLE_NAME "
        "USING ERRCODE = 'integrity_constraint_violation'; END $$"
    )
    for table in TABLES:
        op.execute(
            f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON {table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION refuse_change()"
        )


def downgrade() -> None:
    """Every registered version and every stored decision is lost; everything else stays."""
    for table in reversed(TABLES):
        op.drop_table(table)
    op.execute("DROP FUNCTION refuse_change()")
