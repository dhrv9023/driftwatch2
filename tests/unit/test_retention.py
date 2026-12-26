"""Content retention in the worker: when it runs, and that it cannot stop ingestion (D17)."""

from typing import Any

import pytest
from driftwatch_core.settings import Settings
from driftwatch_worker import worker as module
from driftwatch_worker.worker import RETENTION_INTERVAL_S, Worker


class NoDatabase:
    def begin(self) -> Any:
        raise OSError("down")


class Database:
    def __enter__(self) -> str:
        return "connection"

    def __exit__(self, *exc: object) -> None:
        return None

    def begin(self) -> Database:
        return self


def _worker(engine: Any, now: list[float]) -> Worker:
    worker = Worker.__new__(Worker)  # Only the parts that retention uses.
    worker.settings = Settings(content_retention_days=7)
    worker.engine = engine
    worker._clock = lambda: now[0]
    worker._next_retention = 0.0
    return worker


def test_it_runs_at_start_then_once_per_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[Any, int]] = []

    def clear(connection: Any, days: int, limit: int) -> int:
        calls.append((connection, days))
        return 3

    monkeypatch.setattr(module, "clear_expired_content", clear)
    now = [10.0]
    worker = _worker(Database(), now)
    assert worker.apply_retention() == 3
    assert worker.apply_retention() == 0
    now[0] += RETENTION_INTERVAL_S
    assert worker.apply_retention() == 3
    assert calls == [("connection", 7)] * 2


def test_a_full_batch_continues_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    left = [2500]

    def clear(connection: Any, days: int, limit: int) -> int:
        done = min(left[0], limit)
        left[0] -= done
        return done

    monkeypatch.setattr(module, "clear_expired_content", clear)
    worker = _worker(Database(), [1.0])
    assert [worker.apply_retention() for _ in range(4)] == [1000, 1000, 500, 0]


def test_a_database_outage_does_not_reach_the_loop(capsys: pytest.CaptureFixture[str]) -> None:
    now = [1.0]
    worker = _worker(NoDatabase(), now)
    assert worker.apply_retention() == 0
    assert worker._next_retention == 1.0 + RETENTION_INTERVAL_S
