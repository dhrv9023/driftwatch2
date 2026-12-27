"""The PostgreSQL tables (ADR-0018 D15), as SQLAlchemy Core definitions.

The first migration (``migrations/versions``) writes the same tables out by hand, so that a
later edit to this file cannot change what an applied migration did. A test compares the two.
"""

from sqlalchemy import (
    TIMESTAMP,
    BigInteger,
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
