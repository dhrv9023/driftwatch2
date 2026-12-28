"""Checking the parameters of the query API (ADR-0020 D11, D15, D16, D18).

A refusal names the parameter by its fixed name. It never repeats a value or an unknown name.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final, NoReturn
from uuid import UUID

from driftwatch_core.errors import ErrorCode
from driftwatch_core.validation import CURRENT_SCHEMA_VERSION, load_event_schema
from driftwatch_core.validation import parse_utc_timestamp as parse_time

DEFAULT_WINDOW: Final = timedelta(hours=1)
MAX_WINDOW: Final = timedelta(days=31)
MAX_POINTS: Final = 500
MAX_QUERY_CHARS: Final = 1024
STEPS: Final = {
    "1m": timedelta(minutes=1),
    "5m": timedelta(minutes=5),
    "1h": timedelta(hours=1),
    "1d": timedelta(days=1),
}
DEFAULT_STEP: Final = "1m"
DEFAULT_EVENT_TYPE: Final = "request"
EPOCH: Final = datetime(1970, 1, 1, tzinfo=UTC)

_SCHEMA: Final[dict[str, Any]] = load_event_schema(CURRENT_SCHEMA_VERSION)
# \Z, not $: Python's $ would also accept a line break at the end.
_IDENTIFIER: Final = re.compile(_SCHEMA["$defs"]["identifier"]["pattern"].removesuffix("$") + r"\Z")
_TIME: Final = re.compile(_SCHEMA["$defs"]["utc_timestamp"]["pattern"].removesuffix("$") + r"\Z")
_UUID: Final = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z")
EVENT_TYPES: Final[tuple[str, ...]] = tuple(_SCHEMA["properties"]["event_type"]["enum"])


class Refused(Exception):
    """A parameter is not acceptable. Holds the code and the fixed name, never the value."""

    def __init__(self, code: ErrorCode, path: str = "") -> None:
        super().__init__(code.value)
        self.code = code
        self.path = path


@dataclass(frozen=True, slots=True)
class Window:
    start: datetime
    end: datetime


@dataclass(frozen=True, slots=True)
class Series:
    window: Window
    step_name: str
    event_type: str

    @property
    def step(self) -> timedelta:
        return STEPS[self.step_name]

    @property
    def buckets(self) -> list[datetime]:
        """The start of every bucket that the window touches. Steps are aligned to UTC."""
        first = EPOCH + (self.window.start - EPOCH) // self.step * self.step
        count = -((first - self.window.end) // self.step)
        return [first + number * self.step for number in range(count)]


class Parameters:
    """The query string of one request: known names, each at most once."""

    def __init__(self, raw: bytes, items: Callable[[], Sequence[tuple[str, str]]]) -> None:
        if len(raw) > MAX_QUERY_CHARS:
            raise Refused(ErrorCode.INVALID_VALUE)
        self._items = list(items())

    def only(self, *names: str) -> dict[str, str]:
        found: dict[str, str] = {}
        for name, value in self._items:
            if name not in names:
                raise Refused(ErrorCode.UNKNOWN_FIELD)
            if name in found:
                raise Refused(ErrorCode.INVALID_VALUE, f"/{name}")
            found[name] = value
        return found


def identifier(value: str, name: str) -> str:
    return value if _IDENTIFIER.match(value) else _invalid(name)


def run_id(value: str) -> UUID:
    """The id of an evaluation run."""
    return _uuid(value, "run_id")


def decision_id(value: str) -> UUID:
    """The id of a release decision."""
    return _uuid(value, "decision_id")


def uuid_of(value: str, name: str) -> UUID:
    """The id of an alert, given as the parameter ``name``."""
    return _uuid(value, name)


def _uuid(value: str, name: str) -> UUID:
    """The usual form of a UUID only: ``UUID()`` would also take braces and a URN."""
    return UUID(value) if _UUID.match(value) else _invalid(name)


def window(values: dict[str, str], now: datetime) -> Window:
    """``from`` is included and ``to`` is not. Without ``to``: until now."""
    end = _time(values, "to") or now
    start = _time(values, "from")
    if start is None:
        try:
            start = end - DEFAULT_WINDOW
        except OverflowError:
            _invalid("to")
    if start >= end or end - start > MAX_WINDOW:
        _invalid("from")
    return Window(start, end)


def series(values: dict[str, str], now: datetime) -> Series:
    step = values.get("step", DEFAULT_STEP)
    if step not in STEPS:
        _invalid("step")
    event_type = values.get("event_type", DEFAULT_EVENT_TYPE)
    if event_type not in EVENT_TYPES:
        _invalid("event_type")
    asked = Series(window(values, now), step, event_type)
    if len(asked.buckets) > MAX_POINTS:
        _invalid("step")
    return asked


def _time(values: dict[str, str], name: str) -> datetime | None:
    value = values.get(name)
    if value is None:
        return None
    if not _TIME.match(value):
        _invalid(name)
    try:
        return parse_time(value).astimezone(UTC)
    except ValueError, OverflowError:  # An impossible date, such as 30 February.
        _invalid(name)


def _invalid(name: str) -> NoReturn:
    raise Refused(ErrorCode.INVALID_VALUE, f"/{name}")
