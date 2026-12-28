"""Offline evaluation: datasets, cases, runs and results (roadmap Phase 5 E, ADR-0021 D15).

New tables only; no table with events is touched. No column holds the text of a question, an
answer or a claim. Never edit this file once it has been applied; fix forward with a new migration.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SPLIT = "split IN ('development', 'held_out')"


def upgrade() -> None:
    op.create_table(
        "evaluation_datasets",
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("dataset_id", sa.Text(), nullable=False),
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("chunking_id", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("sha256", name="pk_evaluation_datasets"),
    )
    op.create_table(
        "evaluation_cases",
        sa.Column("dataset_sha256", sa.Text(), nullable=False),
        sa.Column("case_id", sa.Text(), nullable=False),
        sa.Column("split", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("dataset_sha256", "case_id", name="pk_evaluation_cases"),
        sa.ForeignKeyConstraint(
            ["dataset_sha256"],
            ["evaluation_datasets.sha256"],
            name="fk_evaluation_cases_dataset_sha256",
        ),
        sa.CheckConstraint(SPLIT, name=op.f("ck_evaluation_cases_split")),
    )
    op.create_table(
        "evaluation_runs",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.Text(), nullable=False),
        sa.Column("dataset_sha256", sa.Text(), nullable=False),
        sa.Column("split", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("started_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("finished_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("repeats", sa.BigInteger(), nullable=False),
        sa.Column("expected_results", sa.BigInteger(), nullable=False),
        sa.Column("target", postgresql.JSONB(), nullable=False),
        sa.Column("judge", postgresql.JSONB(), nullable=False),
        sa.Column("evaluators", postgresql.JSONB(), nullable=False),
        sa.Column("configuration_sha256", sa.Text(), nullable=False),
        sa.Column("results_sha256", sa.Text()),
        sa.PrimaryKeyConstraint("run_id", name="pk_evaluation_runs"),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.project_id"], name="fk_evaluation_runs_project_id"
        ),
        sa.ForeignKeyConstraint(
            ["dataset_sha256"],
            ["evaluation_datasets.sha256"],
            name="fk_evaluation_runs_dataset_sha256",
        ),
        sa.CheckConstraint(SPLIT, name=op.f("ck_evaluation_runs_split")),
        sa.CheckConstraint(
            "kind IN ('stub', 'fixture', 'live-model')", name=op.f("ck_evaluation_runs_kind")
        ),
        sa.CheckConstraint(
            "state IN ('running', 'completed')", name=op.f("ck_evaluation_runs_state")
        ),
    )
    op.create_index(
        "ix_evaluation_runs_project_time", "evaluation_runs", ["project_id", "started_at"]
    )
    op.create_table(
        "evaluation_results",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", sa.Text(), nullable=False),
        sa.Column("repeat", sa.BigInteger(), nullable=False),
        sa.Column("evaluator", sa.Text(), nullable=False),
        sa.Column("evaluator_version", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("numerator", sa.BigInteger(), nullable=False),
        sa.Column("denominator", sa.BigInteger(), nullable=False),
        sa.Column("advisory", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("details", postgresql.JSONB(), nullable=False),
        sa.PrimaryKeyConstraint(
            "run_id", "case_id", "repeat", "evaluator", name="pk_evaluation_results"
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["evaluation_runs.run_id"], name="fk_evaluation_results_run_id"
        ),
        sa.CheckConstraint(
            "state IN ('ok', 'incomplete', 'not_applicable', 'extraction_failed')",
            name=op.f("ck_evaluation_results_state"),
        ),
        sa.CheckConstraint(
            "numerator BETWEEN 0 AND denominator", name=op.f("ck_evaluation_results_share")
        ),
    )


def downgrade() -> None:
    """Every stored evaluation run is lost; events and projects stay."""
    op.drop_table("evaluation_results")
    op.drop_index("ix_evaluation_runs_project_time", "evaluation_runs")
    op.drop_table("evaluation_runs")
    op.drop_table("evaluation_cases")
    op.drop_table("evaluation_datasets")
