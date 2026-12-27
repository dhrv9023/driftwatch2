"""Turning rows into the answers of the query API (ADR-0020 D6 to D9, D13, D14, D19, D20).

A figure that is missing is ``unknown`` with the value null. It is never zero, and it is never
left out of a sum without saying so.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Final

from driftwatch_core.redaction import redact_content, redact_text
from driftwatch_ingest.pricing import (
    Catalog,
    Cost,
    Tokens,
    add_costs,
    billed,
    reported,
    total_tokens,
)
from driftwatch_ingest.queries import MAX_EVENTS, MAX_GROUPS

from driftwatch_api.parameters import Series, Window
from driftwatch_api.responses import API_VERSION

Row = Mapping[str, Any]
_STATUSES: Final = ("success", "error", "timeout", "cancelled")
# The events whose usage is counted for a request. A request event repeats what its calls report.
_CALLS: Final = ("model_invocation", "retrieval")
LOCAL_NOTE: Final = (
    "Local calls cost nothing at a provider. Their compute is not free: local_compute_ms is the "
    "time they took, and no price is put on it."
)
NO_TRACE: Final = "unavailable"


def summary(project: str, window: Window, rows: Sequence[Row], catalog: Catalog) -> dict[str, Any]:
    truncated = len(rows) > MAX_GROUPS
    shown = rows[:MAX_GROUPS]
    groups, costs = [], dict[str, list[Cost]]()
    for row in shown:
        cost = _group_cost(row, catalog)
        costs.setdefault(row["event_type"], []).append(cost)
        reported_all = row["with_reported_total"] == row["events"]
        groups.append(
            {
                "event_type": row["event_type"],
                "provider": row["provider"],
                "model": row["model"],
                **_figures(row),
                "total_tokens": _sum(row, "total_tokens", "with_total", derived=not reported_all),
                "cost": _cost(cost),
                # Null when an event has no duration: a part is not shown as the whole (D25).
                "local_compute_ms": _whole(row["total_duration"])
                if catalog.is_local(row["provider"], row["model"])
                and row["with_duration"] == row["events"]
                else None,
            }
        )
    unknown = Cost(None, "unknown", "too_many_groups")
    return {
        **_head(project, window),
        "groups": groups,
        "truncated": truncated,
        # One total per event type: a request event and its calls can report the same usage.
        "cost_by_event_type": {
            name: _cost(unknown if truncated else add_costs(parts))
            for name, parts in sorted(costs.items())
        },
        "pricing": _pricing(catalog),
    }


def series(project: str, asked: Series, rows: Sequence[Row]) -> dict[str, Any]:
    found = {row["bucket"]: row for row in rows}
    return {
        **_head(project, asked.window),
        "event_type": asked.event_type,
        "step": asked.step_name,
        "points": [
            {"start": _time(start), **(_figures(found[start]) if start in found else _EMPTY)}
            for start in asked.buckets
        ],
    }


def request(
    project: str,
    request_id: str,
    rows: Sequence[Row],
    catalog: Catalog,
    *,
    may_show_content: bool,
    trace_ui_url: str,
) -> dict[str, Any]:
    truncated = len(rows) > MAX_EVENTS
    shown = rows[:MAX_EVENTS]
    counted = [row for row in shown if row["event_type"] in _CALLS] or [
        row for row in shown if row["event_type"] == "request"
    ]
    cost = add_costs([_event_cost(row, catalog) for row in counted])
    usage = {
        name: _request_tokens(counted, name)
        for name in ("input_tokens", "output_tokens", "total_tokens")
    }
    if truncated:  # Events are missing, so no total is known.
        cost = Cost(None, "unknown", "too_many_events")
        usage = {name: part | {"value": None, "state": "unknown"} for name, part in usage.items()}
    traces = dict.fromkeys(row["trace_id"] for row in shown if row["trace_id"])
    durations = [row["duration_ms"] for row in shown if row["event_type"] == "request"]
    return {
        "api_version": API_VERSION,
        "project_id": project,
        "request_id": request_id,
        # Only one request event says how long the request took; several mean a reused id, and
        # with events left out there may be several (D25).
        "duration_ms": durations[0] if len(durations) == 1 and not truncated else None,
        "usage": usage,
        "cost": _cost(cost),
        "local_compute_ms": None if truncated else _local_ms(counted, catalog),
        "pricing": _pricing(catalog),
        "traces": [{"trace_id": trace, "url": _trace_url(trace, trace_ui_url)} for trace in traces]
        or NO_TRACE,
        "events": [_event(row, catalog, may_show_content=may_show_content) for row in shown],
        "truncated": truncated,
    }


def _event(row: Row, catalog: Catalog, *, may_show_content: bool) -> dict[str, Any]:
    if not row["captured"]:
        state = "none"
    elif not may_show_content:
        state = "withheld"
    else:
        state = "available" if row["fits"] else "omitted"
    content = None
    if state == "available":
        # Again, because rows from before the redaction fix can hold what it missed (D19).
        content = redact_content({**(row["content"] or {}), "citations": row["citations"]})
    return {
        "event_id": str(row["event_id"]),
        "event_type": row["event_type"],
        "occurred_at": _time(row["occurred_at"]),
        "received_at": _time(row["received_at"]),
        **{name: row[name] for name in _PLAIN},
        "duration_ms": row["duration_ms"],
        "usage": {
            name: _event_tokens(row, name).as_dict()
            for name in ("input_tokens", "output_tokens", "total_tokens")
        },
        "cost": _cost(_event_cost(row, catalog)),
        "attributes": {
            name: redact_text(value) if isinstance(value, str) else value
            for name, value in row["attributes"].items()
        },
        "content_state": state,
        "content": content,
    }


_PLAIN: Final = (
    "environment",
    "operation",
    "status",
    "error_type",
    "trace_id",
    "span_id",
    "parent_span_id",
    "provider",
    "model",
    "model_version",
    "prompt_id",
    "prompt_version",
    "retrieval_config_version",
)
_EMPTY: Final[dict[str, Any]] = {
    "events": 0,
    "statuses": dict.fromkeys(_STATUSES, 0),
    "success_rate": None,
    "duration_ms": {"p50": None, "p95": None, "p99": None, "max": None, "events_without_value": 0},
    "input_tokens": {"value": None, "state": "unknown", "known": None, "events_without_value": 0},
    "output_tokens": {"value": None, "state": "unknown", "known": None, "events_without_value": 0},
}


def _head(project: str, window: Window) -> dict[str, Any]:
    return {
        "api_version": API_VERSION,
        "project_id": project,
        "from": _time(window.start),
        "to": _time(window.end),
    }


def _figures(row: Row) -> dict[str, Any]:
    p50, p95, p99 = row["percentiles"] or (None, None, None)
    return {
        "events": row["events"],
        "statuses": {name: row[name] for name in _STATUSES},
        "success_rate": round(row["success"] / row["events"], 6),
        "duration_ms": {
            "p50": p50,
            "p95": p95,
            "p99": p99,
            "max": row["max_duration"],
            "events_without_value": row["events"] - row["with_duration"],
        },
        "input_tokens": _sum(
            row,
            "input_tokens",
            "with_input",
            derived=row["with_measured_input"] != row["events"],
        ),
        "output_tokens": _sum(
            row,
            "output_tokens",
            "with_output",
            derived=row["with_measured_output"] != row["events"],
        ),
    }


def _sum(row: Row, name: str, counted: str, *, derived: bool = False) -> dict[str, Any]:
    """A sum is known only if every event has the number; ``known`` is the part that is."""
    known = _whole(row[name])
    missing = row["events"] - row[counted]
    complete = known is not None and not missing
    state = ("estimated" if derived else "measured") if complete else "unknown"
    return {
        "value": known if complete else None,
        "state": state,
        "known": known,
        "events_without_value": missing,
    }


def _group_cost(row: Row, catalog: Catalog) -> Cost:
    """What the provider billed, and a calculated cost for the events that say nothing of it."""
    if row["billed_currencies"] > 1:
        return Cost(None, "unknown", "mixed_currencies")
    parts = []
    if row["billed_events"]:
        parts.append(billed(row["billed_amount"], row["billed_currency"]))
    if row["billed_events"] < row["events"]:
        complete = not row["without_usage"]  # Every one of these events has both numbers.
        parts.append(
            catalog.cost(
                row["provider"],
                row["model"],
                _whole(row["unbilled_input"]) if complete else None,
                _whole(row["unbilled_output"]) if complete else None,
            )
        )
    return add_costs(parts)


def _event_cost(row: Row, catalog: Catalog) -> Cost:
    if row["billed_cost_amount"] is not None:
        return billed(row["billed_cost_amount"], row["billed_cost_currency"])
    tokens = (_event_tokens(row, name).value for name in ("input_tokens", "output_tokens"))
    return catalog.cost(row["provider"], row["model"], *tokens)


def _event_tokens(row: Row, name: str) -> Tokens:
    if name != "total_tokens":
        return reported(row[name], row[f"estimated_{name}"])
    return total_tokens(
        row["total_tokens"],
        row["input_tokens"],
        row["output_tokens"],
        estimates=(
            row["estimated_input_tokens"],
            row["estimated_output_tokens"],
            row["estimated_total_tokens"],
        ),
    )


def _request_tokens(rows: Sequence[Row], name: str) -> dict[str, Any]:
    parts = [_event_tokens(row, name) for row in rows]
    values = [part.value for part in parts if part.value is not None]
    complete = bool(parts) and len(values) == len(parts)
    estimated = any(part.state == "estimated" for part in parts)
    return {
        "value": sum(values) if complete else None,
        "state": ("estimated" if estimated else "measured") if complete else "unknown",
        # As in the summary: what is known, also when the whole is not. An embedding, for example,
        # reports no output tokens.
        "known": sum(values) if values else None,
        "events_without_value": len(parts) - len(values),
    }


def _local_ms(rows: Sequence[Row], catalog: Catalog) -> int | None:
    """The time of the local calls; null when there is none or when one has no duration (D25)."""
    times = [row["duration_ms"] for row in rows if catalog.is_local(row["provider"], row["model"])]
    if not times or None in times:
        return None
    return round(sum(map(Decimal, times), Decimal(0)))


def _cost(cost: Cost) -> dict[str, Any]:
    amount = None if cost.amount is None else format(cost.amount.normalize(), "f")
    return {
        "amount": amount,  # Text, because a JSON number would be read as an inexact float.
        "currency": cost.currency,
        "state": cost.state,
        "basis": cost.basis,
    }


def _pricing(catalog: Catalog) -> dict[str, str]:
    return {"catalog_version": catalog.version, "note": LOCAL_NOTE}


def _trace_url(trace_id: str, base: str) -> str:
    return NO_TRACE if base == "none" else f"{base}/trace/{trace_id}"


def _whole(value: Decimal | int | None) -> int | None:
    return None if value is None else round(value)


def _time(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
