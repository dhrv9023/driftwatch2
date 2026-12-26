"""The background reading of the queue and the database (gate P4-6; ADR-0020 D1 to D3)."""

import math
import threading
import time
from collections.abc import Sequence
from typing import Any

import pytest
import redis.exceptions
from accept_support import run
from driftwatch_api.monitor import Monitor
from driftwatch_ingest.backlog import Backlog, read_backlog
from driftwatch_ingest.keys import StreamKeys
from driftwatch_ingest.metrics import ApiMetrics
from structlog.testing import capture_logs

STREAM = {
    "driftwatch_stream_entries": 7.0,
    "driftwatch_stream_undelivered_entries": 5.0,
    "driftwatch_stream_pending_entries": 2.0,
    "driftwatch_stream_oldest_entry_age_seconds": 1.5,
    "driftwatch_dead_letter_entries": 3.0,
}
DATABASE = {"driftwatch_database_size_bytes": 1000.0, "driftwatch_database_connections": 4.0}
FOUND = Backlog(entries=7, pending=2, oldest_age_s=1.5, dead_letters=3)


class Sources:
    def __init__(self) -> None:
        self.redis_error: Exception | None = None
        self.database_error: Exception | None = None
        self.release = threading.Event()
        self.release.set()
        self.database_calls = 0

    async def backlog(self) -> Backlog:
        if self.redis_error is not None:
            raise self.redis_error
        return FOUND

    def database(self) -> tuple[int, int]:
        self.database_calls += 1
        self.release.wait(5)
        if self.database_error is not None:
            raise self.database_error
        return 1000, 4


def _read(metrics: ApiMetrics, names: Sequence[str]) -> list[float | None]:
    return [metrics.registry.get_sample_value(name) for name in names]


def _all_nan(values: list[float | None]) -> bool:
    return all(value is not None and math.isnan(value) for value in values)


def _redis_up(metrics: ApiMetrics) -> float | None:
    return metrics.registry.get_sample_value("driftwatch_dependency_up", {"dependency": "redis"})


def test_the_figures_are_unknown_before_the_first_reading() -> None:
    assert _all_nan(_read(ApiMetrics(), [*STREAM, *DATABASE]))


@pytest.mark.parametrize(
    ("error", "up"),
    [
        (redis.exceptions.ConnectionError(), 0.0),
        (redis.exceptions.TimeoutError(), 0.0),
        (redis.exceptions.ResponseError("WRONGTYPE"), 1.0),  # Redis answers; it is not down.
    ],
)
def test_a_figure_that_cannot_be_read_is_not_a_number(error: Exception, up: float) -> None:
    sources, metrics = Sources(), ApiMetrics()

    async def go() -> None:
        monitor = Monitor(metrics, sources.backlog, sources.database)
        await monitor.refresh()
        assert _read(metrics, list(STREAM)) == list(STREAM.values())
        assert _read(metrics, list(DATABASE)) == list(DATABASE.values())
        assert _redis_up(metrics) == 1
        sources.redis_error, sources.database_error = error, OSError()
        await monitor.refresh()
        await monitor.refresh()
        assert _all_nan(_read(metrics, [*STREAM, *DATABASE]))
        assert _redis_up(metrics) == up
        sources.redis_error = sources.database_error = None
        await monitor.refresh()
        assert _read(metrics, list(STREAM)) == list(STREAM.values())
        await monitor.stop()

    with capture_logs() as logs:
        run(go)
    # One line when a source starts to fail and one when it works again, not one per reading.
    events = sorted((entry["event"], entry["source"]) for entry in logs)
    assert events == [
        ("monitor_failed", "backlog"),
        ("monitor_failed", "database"),
        ("monitor_recovered", "backlog"),
        ("monitor_recovered", "database"),
    ]


def test_a_database_that_hangs_costs_one_thread_and_not_the_queue_figures() -> None:
    sources, metrics = Sources(), ApiMetrics()
    sources.release.clear()

    async def go() -> None:
        monitor = Monitor(metrics, sources.backlog, sources.database, timeout=0.05)
        began = time.monotonic()
        for _ in range(3):
            await monitor.refresh()
        assert time.monotonic() - began < 2
        assert sources.database_calls == 1  # Calls do not pile up behind the first.
        assert _all_nan(_read(metrics, list(DATABASE)))
        assert _read(metrics, list(STREAM)) == list(STREAM.values())
        sources.release.set()
        time.sleep(0.05)
        await monitor.refresh()
        assert _read(metrics, list(DATABASE)) == list(DATABASE.values())
        await monitor.stop()

    run(go)


class FakePipeline:
    def __init__(self, replies: list[Any]) -> None:
        self.replies = replies

    async def __aenter__(self) -> FakePipeline:
        return self

    async def __aexit__(self, *exc: object) -> None: ...

    def __getattr__(self, name: str) -> Any:
        return lambda *args, **kwargs: self

    async def execute(self, raise_on_error: bool) -> list[Any]:
        return self.replies


class FakeRedis:
    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)

    def pipeline(self, transaction: bool) -> FakePipeline:
        return FakePipeline(self.replies)


def _backlog(*replies: Any) -> Backlog:
    client: Any = FakeRedis(*replies)
    return run(lambda: read_backlog(client, StreamKeys.from_prefix("p")))


def test_the_age_comes_from_the_clock_of_redis() -> None:
    found = _backlog(3, {"pending": 1}, [("1000500-0", {"event": "x"})], (1002, 250_000), 0)
    assert found == Backlog(entries=3, pending=1, oldest_age_s=1.75, dead_letters=0)
    assert found.undelivered == 2


def test_an_empty_queue_and_one_without_a_group() -> None:
    assert _backlog(0, {"pending": 0}, [], (5, 0), 0) == Backlog(0, 0, 0.0, 0)
    no_group = redis.exceptions.ResponseError("NOGROUP No such key 'x' or consumer group")
    assert _backlog(2, no_group, [("4000-0", {})], (5, 0), 0) == Backlog(2, 0, 1.0, 0)


def test_an_id_from_the_future_is_not_a_negative_age() -> None:
    assert _backlog(1, {"pending": 0}, [("9000-0", {})], (5, 0), 0).oldest_age_s == 0


@pytest.mark.parametrize("position", range(5))
def test_a_refused_command_is_an_error_not_a_zero(position: int) -> None:
    replies: list[Any] = [1, {"pending": 0}, [("1-0", {})], (5, 0), 0]
    replies[position] = redis.exceptions.ResponseError("WRONGTYPE")
    with pytest.raises(redis.exceptions.ResponseError):
        _backlog(*replies)
