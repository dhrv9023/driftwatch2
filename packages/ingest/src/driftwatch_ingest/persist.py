"""Storing one validated event (ADR-0018 D14, D15, D29).

One transaction per batch of events; ``INSERT ... ON CONFLICT DO NOTHING`` on the unique
``event_id`` makes a redelivered event a no-op. Content is stored only when the event carries it,
and the validator lets it through only for projects on the capture allowlist (ADR-0017 G5).
"""

import json
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

from driftwatch_core.validation import CONTENT_FIELDS, parse_utc_timestamp
from sqlalchemy import Connection, literal_column, select
from sqlalchemy import text as sql
from sqlalchemy.dialects.postgresql import insert

from driftwatch_ingest.store import model_versions, projects, prompt_versions, request_observations

_COPIED: Final = (
    "project_id",
    "event_type",
    "request_id",
    "environment",
    "operation",
    "status",
    "error_type",
    "trace_id",
    "span_id",
    "parent_span_id",
    "retrieval_config_version",
    "duration_ms",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    # Contract 1.1. An event of 1.0 has none of them.
    "estimated_input_tokens",
    "estimated_output_tokens",
    "estimated_total_tokens",
    "billed_cost_currency",
)


def store_event(connection: Connection, text: str, received_at: datetime) -> bool:
    """Insert the event. True if a row was added, False if its event_id was already stored."""
    event: dict[str, Any] = json.loads(text)
    connection.execute(
        insert(projects).values(project_id=event["project_id"]).on_conflict_do_nothing()
    )
    content = event.get("content") or {}
    captured = {name: content[name] for name in CONTENT_FIELDS if content.get(name) is not None}
    row = {name: event.get(name) for name in _COPIED}
    billed = event.get("billed_cost_amount")
    row |= {
        "event_id": uuid.UUID(event["event_id"]),
        "occurred_at": parse_utc_timestamp(event["occurred_at"]),
        "received_at": received_at,
        "model_version_id": _model_version(connection, event),
        "prompt_version_id": _prompt_version(connection, event),
        "attributes": event.get("attributes") or {},
        "citations": content.get("citations") or [],
        "content": captured or None,
        "billed_cost_amount": None if billed is None else Decimal(billed),
    }
    result: Any = connection.execute(
        insert(request_observations)
        .values(**row)
        .on_conflict_do_nothing(constraint="uq_request_observations_event_id")
        .returning(literal_column("1"))
    )
    return result.first() is not None


def clear_expired_content(connection: Connection, days: int, limit: int) -> int:
    """Clear captured content received more than ``days`` days ago, at most ``limit`` rows.

    The row, its figures and its citations stay (ADR-0019 D17). A row written
    before migration 0003 can hold the JSON value null, so both forms of "nothing" are skipped.
    """
    result: Any = connection.execute(
        sql(
            "UPDATE request_observations SET content = NULL WHERE id IN ("
            "SELECT id FROM request_observations"
            " WHERE received_at < now() - make_interval(days => :days)"
            " AND content IS NOT NULL AND content <> 'null'::jsonb"
            " ORDER BY id LIMIT :limit FOR UPDATE SKIP LOCKED)"
        ),
        {"days": days, "limit": limit},
    )
    return int(result.rowcount)


def _model_version(connection: Connection, event: dict[str, Any]) -> int | None:
    values = {name: event.get(name) for name in ("provider_name", "model_id", "model_version")}
    return _reference(connection, model_versions, "uq_model_versions_reference", values)


def _prompt_version(connection: Connection, event: dict[str, Any]) -> int | None:
    values = {name: event.get(name) for name in ("prompt_id", "prompt_version")}
    return _reference(connection, prompt_versions, "uq_prompt_versions_reference", values)


def _reference(
    connection: Connection, table: Any, constraint: str, values: dict[str, Any]
) -> int | None:
    if all(value is None for value in values.values()):
        return None
    connection.execute(insert(table).values(**values).on_conflict_do_nothing(constraint=constraint))
    match = [table.c[name].is_not_distinct_from(value) for name, value in values.items()]
    return int(connection.execute(select(table.c.id).where(*match)).scalar_one())
