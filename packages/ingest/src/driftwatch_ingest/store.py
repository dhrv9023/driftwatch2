"""The PostgreSQL tables (ADR-0018 D15), as SQLAlchemy Core definitions.

The first migration (``migrations/versions``) writes the same tables out by hand, so that a
later edit to this file cannot change what an applied migration did. A test compares the two.
"""

from sqlalchemy import (
    TIMESTAMP,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Float,
    ForeignKey,
    Identity,
    Index,
    MetaData,
    Numeric,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

NAMING = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
}
metadata = MetaData(naming_convention=NAMING)

EVENT_TYPES = ("request", "retrieval", "model_invocation", "tool_call", "evaluation")
STATUSES = ("success", "error", "timeout", "cancelled")
ENVIRONMENTS = ("development", "test", "production")
REGISTRY_KINDS = ("prompt", "model", "retrieval", "release")
OUTCOMES = ("pass", "regression", "invalid", "inconclusive")
MAX_CONTENT_BYTES = 65_536
MAX_ARTIFACT_BYTES = 1_048_576
MAX_RUN_BYTES = 16_777_216


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


projects = Table(
    "projects",
    metadata,
    Column("project_id", Text, primary_key=True),
    Column("created_at", TIMESTAMP(timezone=True), nullable=False, server_default=func.now()),
)

model_versions = Table(
    "model_versions",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("provider_name", Text),
    Column("model_id", Text),
    Column("model_version", Text),
    UniqueConstraint(
        "provider_name",
        "model_id",
        "model_version",
        name="uq_model_versions_reference",
        postgresql_nulls_not_distinct=True,
    ),
)

prompt_versions = Table(
    "prompt_versions",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("prompt_id", Text),
    Column("prompt_version", Text),
    UniqueConstraint(
        "prompt_id",
        "prompt_version",
        name="uq_prompt_versions_reference",
        postgresql_nulls_not_distinct=True,
    ),
)

request_observations = Table(
    "request_observations",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("event_id", UUID(as_uuid=True), nullable=False),
    Column("project_id", Text, ForeignKey("projects.project_id"), nullable=False),
    Column("event_type", Text, nullable=False),
    Column("occurred_at", TIMESTAMP(timezone=True), nullable=False),
    Column("received_at", TIMESTAMP(timezone=True), nullable=False),
    Column("ingested_at", TIMESTAMP(timezone=True), nullable=False, server_default=func.now()),
    Column("request_id", Text, nullable=False),
    Column("environment", Text, nullable=False),
    Column("operation", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("error_type", Text),
    Column("trace_id", Text),
    Column("span_id", Text),
    Column("parent_span_id", Text),
    Column("model_version_id", BigInteger, ForeignKey("model_versions.id")),
    Column("prompt_version_id", BigInteger, ForeignKey("prompt_versions.id")),
    Column("retrieval_config_version", Text),
    Column("duration_ms", Float(53)),
    Column("input_tokens", BigInteger),
    Column("output_tokens", BigInteger),
    Column("total_tokens", BigInteger),
    # Contract 1.1: a count that the producer estimated, and what the provider billed.
    Column("estimated_input_tokens", BigInteger),
    Column("estimated_output_tokens", BigInteger),
    Column("estimated_total_tokens", BigInteger),
    Column("billed_cost_amount", Numeric(24, 12)),
    Column("billed_cost_currency", Text),
    Column("attributes", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    Column("citations", JSONB, nullable=False, server_default=text("'[]'::jsonb")),
    # SQL NULL when nothing was captured, never the JSON value null (ADR-0020 B1).
    Column("content", JSONB(none_as_null=True)),
    UniqueConstraint("event_id", name="uq_request_observations_event_id"),
    CheckConstraint(_in("event_type", EVENT_TYPES), name="event_type"),
    CheckConstraint(_in("status", STATUSES), name="status"),
    CheckConstraint(_in("environment", ENVIRONMENTS), name="environment"),
)

Index(
    "ix_request_observations_project_time",
    request_observations.c.project_id,
    request_observations.c.occurred_at,
)
Index("ix_request_observations_time", request_observations.c.occurred_at)
Index("ix_request_observations_request", request_observations.c.request_id)
Index(
    "ix_request_observations_trace",
    request_observations.c.trace_id,
    postgresql_where=text("trace_id IS NOT NULL"),
)
Index(
    "ix_request_observations_model_time",
    request_observations.c.model_version_id,
    request_observations.c.occurred_at,
)
Index(
    "ix_request_observations_prompt_time",
    request_observations.c.prompt_version_id,
    request_observations.c.occurred_at,
)


# Offline evaluation (roadmap Phase 5 E, ADR-0021 D15). No text of a question, answer or claim.

SPLITS = ("development", "held_out")
RUN_KINDS = ("stub", "fixture", "live-model")
RUN_STATES = ("running", "completed")
RESULT_STATES = ("ok", "incomplete", "not_applicable", "extraction_failed")

evaluation_datasets = Table(
    "evaluation_datasets",
    metadata,
    Column("sha256", Text, primary_key=True),
    Column("dataset_id", Text, nullable=False),
    Column("version", Text, nullable=False),
    Column("chunking_id", Text, nullable=False),
    Column("created_at", TIMESTAMP(timezone=True), nullable=False, server_default=func.now()),
)

evaluation_cases = Table(
    "evaluation_cases",
    metadata,
    Column("dataset_sha256", Text, ForeignKey("evaluation_datasets.sha256"), primary_key=True),
    Column("case_id", Text, primary_key=True),
    Column("split", Text, nullable=False),
    CheckConstraint(_in("split", SPLITS), name="split"),
)

evaluation_runs = Table(
    "evaluation_runs",
    metadata,
    Column("run_id", UUID(as_uuid=True), primary_key=True),
    Column("project_id", Text, ForeignKey("projects.project_id"), nullable=False),
    Column("dataset_sha256", Text, ForeignKey("evaluation_datasets.sha256"), nullable=False),
    Column("split", Text, nullable=False),
    Column("kind", Text, nullable=False),
    # A killed run stays "running"; its missing results are counted by every reader.
    Column("state", Text, nullable=False),
    Column("started_at", TIMESTAMP(timezone=True), nullable=False),
    Column("finished_at", TIMESTAMP(timezone=True)),
    Column("repeats", BigInteger, nullable=False),
    Column("expected_results", BigInteger, nullable=False),
    Column("target", JSONB, nullable=False),
    Column("judge", JSONB, nullable=False),
    Column("evaluators", JSONB, nullable=False),
    Column("configuration_sha256", Text, nullable=False),
    Column("results_sha256", Text),
    CheckConstraint(_in("split", SPLITS), name="split"),
    CheckConstraint(_in("kind", RUN_KINDS), name="kind"),
    CheckConstraint(_in("state", RUN_STATES), name="state"),
)

evaluation_results = Table(
    "evaluation_results",
    metadata,
    Column("run_id", UUID(as_uuid=True), ForeignKey("evaluation_runs.run_id"), primary_key=True),
    Column("case_id", Text, primary_key=True),
    Column("repeat", BigInteger, primary_key=True),
    Column("evaluator", Text, primary_key=True),
    Column("evaluator_version", Text, nullable=False),
    Column("state", Text, nullable=False),
    Column("numerator", BigInteger, nullable=False),
    Column("denominator", BigInteger, nullable=False),
    Column("advisory", Boolean, nullable=False),
    Column("reason", Text),
    Column("details", JSONB, nullable=False),
    CheckConstraint(_in("state", RESULT_STATES), name="state"),
    CheckConstraint("numerator BETWEEN 0 AND denominator", name="share"),
)

Index(
    "ix_evaluation_runs_project_time",
    evaluation_runs.c.project_id,
    evaluation_runs.c.started_at,
)


def _hash_of(column: str) -> str:
    return f"{column}_sha256 = encode(sha256(convert_to({column}, 'UTF8')), 'hex')"


# The two tables below are append only: a trigger of migration 0006 refuses every change.
registry_versions = Table(
    "registry_versions",
    metadata,
    Column("project_id", Text, ForeignKey("projects.project_id"), primary_key=True),
    Column("kind", Text, primary_key=True),
    Column("name", Text, primary_key=True),
    Column("version", BigInteger, primary_key=True, autoincrement=False),
    Column("content", Text, nullable=False),
    Column("content_sha256", Text, nullable=False),
    Column("created_at", TIMESTAMP(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint(
        "project_id", "kind", "name", "content_sha256", name="uq_registry_versions_content"
    ),
    CheckConstraint(_in("kind", REGISTRY_KINDS), name="kind"),
    CheckConstraint("version BETWEEN 1 AND 999999999", name="version"),
    CheckConstraint(f"octet_length(content) <= {MAX_CONTENT_BYTES}", name="size"),
    CheckConstraint(_hash_of("content"), name="hash"),
)

release_runs = Table(
    "release_runs",
    metadata,
    Column("project_id", Text, ForeignKey("projects.project_id"), primary_key=True),
    Column("content_sha256", Text, primary_key=True),
    Column("run_id", UUID(as_uuid=True), nullable=False),
    Column("content", Text, nullable=False),
    Column("created_at", TIMESTAMP(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("run_id", name="uq_release_runs_run_id"),
    CheckConstraint(f"octet_length(content) <= {MAX_RUN_BYTES}", name="size"),
    CheckConstraint(_hash_of("content"), name="hash"),
)

release_decisions = Table(
    "release_decisions",
    metadata,
    Column("decision_id", UUID(as_uuid=True), primary_key=True),
    Column("project_id", Text, ForeignKey("projects.project_id"), nullable=False),
    Column("sequence", BigInteger, nullable=False),
    Column("policy_id", Text, nullable=False),
    Column("policy_version", Text, nullable=False),
    Column("policy_sha256", Text, nullable=False),
    Column("run_sha256", Text, nullable=False),
    Column("outcome", Text, nullable=False),
    Column("artifact", Text, nullable=False),
    Column("artifact_sha256", Text, nullable=False),
    Column("previous_sha256", Text, nullable=False),
    Column("chain_sha256", Text, nullable=False),
    Column("created_at", TIMESTAMP(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("project_id", "sequence", name="uq_release_decisions_sequence"),
    CheckConstraint(_in("outcome", OUTCOMES), name="outcome"),
    CheckConstraint("sequence >= 1", name="sequence"),
    CheckConstraint(f"octet_length(artifact) <= {MAX_ARTIFACT_BYTES}", name="size"),
    CheckConstraint(_hash_of("artifact"), name="hash"),
)
