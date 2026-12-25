"""Redis errors on the write path, with the real redis-py classes (ADR-0018 addendum 2026-12-23).

The accept-path tests use an in-memory queue that raises QueueFull itself, so they cannot show
that a real out-of-memory reply becomes QueueFull. These tests feed the error through
``RedisAcceptQueue`` the way redis-py builds it from the server's reply.
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Self

import pytest
import redis.exceptions
from accept_support import Client, FakeQueue, line, make_settings, run
from driftwatch_ingest.codec import QueuedEvent
from driftwatch_ingest.keys import StreamKeys
from driftwatch_ingest.queue import QueueFull, RedisAcceptQueue
from redis._parsers.base import BaseParser

KEYS = StreamKeys.from_prefix("driftwatch:v1")
SERVER_REPLY = "OOM command not allowed when used memory > 'maxmemory'."


def server_error(reply: str) -> redis.exceptions.ResponseError:
    """The exception redis-py builds from a server error line (it drops the code prefix)."""
    return BaseParser.parse_error(reply)  # type: ignore[no-untyped-call,no-any-return]


class _Pipe:
    def __init__(self, error: BaseException) -> None:
        self._error = error

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    def xadd(self, *args: Any, **kwargs: Any) -> None:
        return None

    def incrby(self, *args: Any, **kwargs: Any) -> None:
        return None

    def expire(self, *args: Any, **kwargs: Any) -> None:
        return None

    def hincrby(self, *args: Any, **kwargs: Any) -> None:
        return None

    def execute_command(self, *args: Any, **kwargs: Any) -> None:
        return None

    async def execute(self) -> list[Any]:
        raise self._error


class _FailingClient:
    def __init__(self, error: BaseException) -> None:
        self._error = error

    def pipeline(self, transaction: bool = True) -> _Pipe:
        return _Pipe(self._error)


def _queue(error: BaseException, *, wait_for_fsync: bool = False) -> RedisAcceptQueue:
    return RedisAcceptQueue(_FailingClient(error), KEYS, wait_for_fsync=wait_for_fsync)  # type: ignore[arg-type]


def _events() -> Sequence[QueuedEvent]:
    return [QueuedEvent("e1", datetime(2026, 12, 23, tzinfo=UTC), "{}")]


def test_the_real_out_of_memory_error_has_no_oom_in_its_text() -> None:
    """Why a text test is not enough: redis-py removes the code from the message."""
    error = server_error(SERVER_REPLY)
    assert isinstance(error, redis.exceptions.OutOfMemoryError)
    assert "OOM" not in str(error)


@pytest.mark.parametrize("wait_for_fsync", [False, True])
def test_a_real_out_of_memory_error_becomes_queue_full(wait_for_fsync: bool) -> None:
    queue = _queue(server_error(SERVER_REPLY), wait_for_fsync=wait_for_fsync)

    async def go() -> None:
        await queue.enqueue(_events())

    with pytest.raises(QueueFull):
        run(go)


def test_an_out_of_memory_text_in_another_error_class_still_becomes_queue_full() -> None:
    """Other redis-py versions or a proxy may deliver the reply as a plain ResponseError."""
    queue = _queue(redis.exceptions.ResponseError(SERVER_REPLY))

    async def go() -> None:
        await queue.enqueue(_events())

    with pytest.raises(QueueFull):
        run(go)


def test_a_refusal_to_count_the_rate_is_back_pressure_too() -> None:
    """INCRBY needs memory and comes before the write (ADR-0019 D21)."""

    async def go(error: BaseException) -> None:
        await _queue(error).take_rate("p", 1, 10, 0)

    with pytest.raises(QueueFull):
        run(lambda: go(server_error(SERVER_REPLY)))
    with pytest.raises(redis.exceptions.NoPermissionError):  # A set-up fault stays internal.
        run(lambda: go(server_error("NOPERM this user has no permissions")))


def test_an_unrelated_response_error_is_not_back_pressure() -> None:
    queue = _queue(server_error("ERR wrong number of arguments"))

    async def go() -> None:
        await queue.enqueue(_events())

    with pytest.raises(redis.exceptions.ResponseError):
        run(go)


class _OomQueue(FakeQueue):
    """The API's fake for everything but the write, which goes through the real adaptor."""

    def __init__(self) -> None:
        super().__init__()
        self._real = _queue(server_error(SERVER_REPLY))

    async def enqueue(self, events: Sequence[QueuedEvent]) -> None:
        self.enqueue_calls += 1
        await self._real.enqueue(events)


def test_the_api_answers_503_backpressure_with_retry_after_on_a_real_oom_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    queue = _OomQueue()

    async def go() -> tuple[int, dict[str, Any], str | None, str]:
        async with Client(make_settings(monkeypatch), queue) as client:
            response = await client.post("/v1/events/batch", line() + b"\n" + line())
            return (
                response.status_code,
                response.json(),
                response.headers.get("retry-after"),
                response.text,
            )

    status, body, retry_after, text = run(go)
    assert status == 503
    assert body["errors"][0]["code"] == "backpressure"
    assert body["accepted"] == 0
    assert "results" not in body
    assert retry_after == "1"
    assert "maxmemory" not in text
    assert queue.entries == []
