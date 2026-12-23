"""The stream entry format (ADR-0018 D8).

An entry holds the event text exactly as it was validated, so that the worker validates the same
bytes again. It holds no field that the contract does not allow.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Final

from driftwatch_core.validation import parse_utc_timestamp

FORMAT_VERSION: Final = "1"
_FIELDS: Final = frozenset({"v", "event_id", "received_at", "event"})


class MalformedEntry(ValueError):
    """A stream entry does not have the expected fields. The message never holds a value."""


@dataclass(frozen=True, slots=True)
class QueuedEvent:
    """One validated event on its way into the stream."""

    event_id: str
    received_at: datetime
    text: str


@dataclass(frozen=True, slots=True)
class Entry:
    """One entry read back from the stream."""

    entry_id: str
    event_id: str
    received_at: datetime
    text: str


def format_time(moment: datetime) -> str:
    """UTC with six fraction digits and a trailing Z, the form the contract uses."""
    return moment.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def encode(event: QueuedEvent) -> dict[str, str]:
    return {
        "v": FORMAT_VERSION,
        "event_id": event.event_id,
        "received_at": format_time(event.received_at),
        "event": event.text,
    }


def decode(entry_id: str, fields: dict[str, str]) -> Entry:
    if set(fields) != _FIELDS or fields["v"] != FORMAT_VERSION:
        raise MalformedEntry("unexpected entry fields")
    try:
        received_at = parse_utc_timestamp(fields["received_at"])
    except ValueError:
        raise MalformedEntry("unreadable received_at") from None
    return Entry(entry_id, fields["event_id"], received_at, fields["event"])
