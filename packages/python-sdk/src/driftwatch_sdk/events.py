"""Building events (ADR-0018 D25). An event is checked locally against the same contract the
API uses, so a mistake is found before anything is sent."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any, Final

from driftwatch_core.validation import ValidationIssue, load_event_schema, validate_json_text

_ADDED_IN_1_1: Final = frozenset(load_event_schema("1.1")["properties"]) - frozenset(
    load_event_schema("1.0")["properties"]
)


class InvalidEvent(ValueError):
    """The event breaks the contract. ``issues`` holds codes and paths, never values."""

    def __init__(self, issues: tuple[ValidationIssue, ...]) -> None:
        super().__init__(
            ", ".join(f"{issue.code.value} at {issue.path or '/'}" for issue in issues)
        )
        self.issues = issues


def build_event(
    *,
    project_id: str,
    request_id: str,
    operation: str,
    status: str = "success",
    event_type: str = "request",
    environment: str = "development",
    occurred_at: datetime | None = None,
    event_id: str | None = None,
    capture_allowlist: frozenset[str] = frozenset(),
    **fields: Any,
) -> str:
    """One event as JSON text, ready for ``Client.send``. Raises InvalidEvent.

    The event names contract 1.1 only if it uses one of the fields added there, so that a server
    that knows 1.0 only still accepts every other event (ADR-0021 D5).
    """
    moment = (occurred_at or datetime.now(UTC)).astimezone(UTC)
    event = {
        "event_id": event_id or str(uuid.uuid4()),
        "schema_version": "1.1" if _ADDED_IN_1_1 & fields.keys() else "1.0",
        "event_type": event_type,
        "occurred_at": moment.isoformat(timespec="microseconds").replace("+00:00", "Z"),
        "project_id": project_id,
        "request_id": request_id,
        "environment": environment,
        "operation": operation,
        "status": status,
        **fields,
    }
    text = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
    result = validate_json_text(text, capture_allowlist=capture_allowlist)
    if not result.valid:
        raise InvalidEvent(result.errors)
    return text
