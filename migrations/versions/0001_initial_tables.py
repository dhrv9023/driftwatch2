"""Initial tables: projects, model and prompt versions, request observations (ADR-0018 D15).

Written out by hand, not generated from driftwatch_ingest.store, so that a later change to that
module cannot change what this migration did. Never edit this file once it has been applied;
fix forward with a new migration (ADR-0017, eleventh addendum).

Revision ID: 0001
Revises:
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TS = sa.TIMESTAMP(timezone=True)


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("project_id", sa.Text(), nullable=False),
        sa.Column("created_at", _TS, server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("project_id", name="pk_projects"),
    )
    op.create_table(
        "model_versions",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("provider_name", sa.Text()),
        sa.Column("model_id", sa.Text()),
        sa.Column("model_version", sa.Text()),
        sa.PrimaryKeyConstraint("id", name="pk_model_versions"),
        sa.UniqueConstraint(
            "provider_name",
            "model_id",
            "model_version",
            name="uq_model_versions_reference",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "prompt_versions",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("prompt_id", sa.Text()),
        sa.Column("prompt_version", sa.Text()),
        sa.PrimaryKeyConstraint("id", name="pk_prompt_versions"),
        sa.UniqueConstraint(
            "prompt_id",
            "prompt_version",
            name="uq_prompt_versions_reference",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "request_observations",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.Text(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("occurred_at", _TS, nullable=False),
        sa.Column("received_at", _TS, nullable=False),
        sa.Column("ingested_at", _TS, server_default=sa.func.now(), nullable=False),
        sa.Column("request_id", sa.Text(), nullable=False),
        sa.Column("environment", sa.Text(), nullable=False),
        sa.Column("operation", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("error_type", sa.Text()),
        sa.Column("trace_id", sa.Text()),
        sa.Column("span_id", sa.Text()),
        sa.Column("parent_span_id", sa.Text()),
        sa.Column("model_version_id", sa.BigInteger()),
        sa.Column("prompt_version_id", sa.BigInteger()),
        sa.Column("retrieval_config_version", sa.Text()),
        sa.Column("duration_ms", sa.Float(53)),
        sa.Column("input_tokens", sa.BigInteger()),
        sa.Column("output_tokens", sa.BigInteger()),
        sa.Column("total_tokens", sa.BigInteger()),
        sa.Column(
            "attributes",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "citations",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("content", postgresql.JSONB()),
        sa.PrimaryKeyConstraint("id", name="pk_request_observations"),
        sa.UniqueConstraint("event_id", name="uq_request_observations_event_id"),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.project_id"], name="fk_request_observations_project_id"
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name="fk_request_observations_model_version_id",
        ),
        sa.ForeignKeyConstraint(
            ["prompt_version_id"],
            ["prompt_versions.id"],
            name="fk_request_observations_prompt_version_id",
        ),
        sa.CheckConstraint(
            "event_type IN ('request', 'retrieval', 'model_invocation', 'tool_call', 'evaluation')",
            name="ck_request_observations_event_type",
        ),
        sa.CheckConstraint(
            "status IN ('success', 'error', 'timeout', 'cancelled')",
            name="ck_request_observations_status",
        ),
        sa.CheckConstraint(
            "environment IN ('development', 'test', 'production')",
            name="ck_request_observations_environment",
        ),
    )
    table = "request_observations"
    op.create_index("ix_request_observations_project_time", table, ["project_id", "occurred_at"])
    op.create_index("ix_request_observations_time", table, ["occurred_at"])
    op.create_index("ix_request_observations_request", table, ["request_id"])
    op.create_index(
        "ix_request_observations_trace",
        table,
        ["trace_id"],
        postgresql_where=sa.text("trace_id IS NOT NULL"),
    )
    op.create_index(
        "ix_request_observations_model_time", table, ["model_version_id", "occurred_at"]
    )
    op.create_index(
        "ix_request_observations_prompt_time", table, ["prompt_version_id", "occurred_at"]
    )


def downgrade() -> None:
    op.drop_table("request_observations")
    op.drop_table("prompt_versions")
    op.drop_table("model_versions")
    op.drop_table("projects")
