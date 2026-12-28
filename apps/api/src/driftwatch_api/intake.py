"""The accept path: validate, count, queue (ADR-0018 D3 to D10).

The order is fixed: batch size, rate limit, back-pressure, then each event in turn, then one
queue write for the events that passed. Nothing here calls PostgreSQL (ADR-0009 item 4), and a
response says "queued" only after the queue write has returned.
"""

import asyncio
import json
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Final

from driftwatch_core.errors import ErrorCode
from driftwatch_core.redaction import redact_event
from driftwatch_core.settings import Settings
from driftwatch_core.validation import validate_json_text
from driftwatch_ingest.codec import QueuedEvent
from driftwatch_ingest.keys import LOCAL_PROJECT
from driftwatch_ingest.queue import AcceptQueue, QueueFull, QueueUnavailable

from driftwatch_api import responses
from driftwatch_api.auth import Principal

# Validation and redaction of a full request take tens of milliseconds, so they do not run on the
# event loop (ADR-0020 B8). A pool of their own: the default one is shared with the PostgreSQL
# probe, whose threads can hang while the database does.
_CHECKS: Final = ThreadPoolExecutor(max_workers=4, thread_name_prefix="check")

_Checked = list[dict[str, Any]] | tuple[str, str]


@dataclass(frozen=True, slots=True)
class Outcome:
    """What the endpoint sends back, and what the metrics count."""

    status: int
    content: dict[str, Any]
    retry_after: bool = False
    queued: int = 0
    depth: int | None = None  # Unacknowledged entries, when the request got as far as reading it.
    rejected_codes: Counter[ErrorCode] = field(default_factory=Counter)


def split_lines(body: bytes) -> list[bytes]:
    """One event per line. One trailing newline is allowed; an empty body has no lines."""
    if not body:
        return []
    lines = body.split(b"\n")
    if body.endswith(b"\n"):
        lines.pop()
    return lines


def line_count(body: bytes) -> int:
    """The number of events, without splitting a large body."""
    if not body:
        return 0
    return body.count(b"\n") + (0 if body.endswith(b"\n") else 1)


def _whole_request(code: ErrorCode) -> Outcome:
    response = responses.request_rejection(code)
    return Outcome(
        status=response.status_code,
        content=json.loads(bytes(response.body)),
        retry_after="retry-after" in response.headers,
        rejected_codes=Counter({code: 1}),
    )


async def accept(
    *,
    body: bytes,
    batch: bool,
    principal: Principal,
    settings: Settings,
    queue: AcceptQueue,
    received_at: datetime,
    now_second: int,
) -> Outcome:
    count = line_count(body) if batch else (1 if body else 0)
    if count == 0:
        return _whole_request(ErrorCode.MALFORMED_JSON)
    if not batch and len(body) > settings.max_event_bytes:
        return _whole_request(ErrorCode.PAYLOAD_TOO_LARGE)
    if count > settings.max_batch_events:
        return _whole_request(ErrorCode.BATCH_TOO_LARGE)
    try:
        project = principal.project or LOCAL_PROJECT
        if not await queue.take_rate(
            project, count, settings.rate_limit_events_per_second, now_second
        ):
            return _whole_request(ErrorCode.RATE_LIMITED)
        depth = await queue.depth()
        if depth >= settings.stream_max_entries:
            return replace(_whole_request(ErrorCode.BACKPRESSURE), depth=depth)
    except QueueUnavailable:
        return _whole_request(ErrorCode.QUEUE_UNAVAILABLE)
    except QueueFull:
        return _whole_request(ErrorCode.BACKPRESSURE)

    lines = split_lines(body) if batch else [body]
    results: list[dict[str, Any] | None] = [None] * len(lines)
    queued: list[QueuedEvent] = []
    queued_at: list[int] = []
    codes: Counter[ErrorCode] = Counter()
    first_rejection: ErrorCode | None = None

    loop = asyncio.get_running_loop()
    checked = await loop.run_in_executor(_CHECKS, _check_lines, lines, principal, settings)
    for index, errors in enumerate(checked):
        if isinstance(errors, list):
            results[index] = responses.rejected_event(index, errors)
            codes.update({ErrorCode(item["code"]) for item in errors})
            first_rejection = first_rejection or ErrorCode(errors[0]["code"])
        else:
            event_id, text = errors
            queued.append(QueuedEvent(event_id, received_at, text))
            queued_at.append(index)

    try:
        await queue.enqueue(queued)
    except QueueUnavailable:
        return _whole_request(ErrorCode.QUEUE_UNAVAILABLE)
    except QueueFull:
        return _whole_request(ErrorCode.BACKPRESSURE)
    for index in queued_at:
        results[index] = responses.queued_event(index)

    done = [result for result in results if result is not None]
    if queued:
        status = 202
    else:
        assert first_rejection is not None  # noqa: S101 - every line was rejected
        status = responses.status_of(first_rejection)
    return Outcome(
        status, responses.body(done), queued=len(queued), depth=depth, rejected_codes=codes
    )


def _check_lines(
    lines: Sequence[bytes], principal: Principal, settings: Settings
) -> list[_Checked]:
    return [_check_line(line, principal, settings) for line in lines]


def _check_line(line: bytes, principal: Principal, settings: Settings) -> _Checked:
    """The event's errors, or its event_id and the text to queue.

    The text is the accepted text. Only captured content or an attribute in which a credential or
    an address was found is rewritten, and that happens here because Redis writes its stream to
    disk (P3-6; ADR-0021 D21).
    """
    if len(line) > settings.max_event_bytes:
        return [responses.error_item(ErrorCode.PAYLOAD_TOO_LARGE)]
    result = validate_json_text(line, capture_allowlist=settings.capture_allowlist)
    if not result.valid:
        return [responses.issue_item(issue) for issue in result.errors]
    event = json.loads(line)  # Safe: the text has just been validated.
    if principal.project is not None and event["project_id"] != principal.project:
        return [responses.error_item(ErrorCode.UNAUTHORIZED, "/project_id")]
    text = redact_event(event, line.decode("utf-8"))
    # A marker can be longer than what it replaces. The limit holds for what is queued as well.
    if len(text.encode("utf-8")) > settings.max_event_bytes:
        return [responses.error_item(ErrorCode.PAYLOAD_TOO_LARGE)]
    return str(event["event_id"]), text
