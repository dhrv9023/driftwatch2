"""Content retention in the worker: when it runs, and that it cannot stop ingestion (D17)."""

import json
from typing import Any

import pytest
import redis
from accept_support import event
from driftwatch_core.settings import Settings
from driftwatch_ingest.persist import clear_expired_content
from driftwatch_worker import worker as module
from driftwatch_worker.worker import RETENTION_INTERVAL_S, Worker, _without_content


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


def _worker(engine: Any, now: list[float], *dead: bool | Exception) -> Worker:
    worker = Worker.__new__(Worker)  # Only the parts that retention uses.
    worker.settings = Settings(content_retention_days=7)
    worker.engine = engine
    worker._clock = lambda: now[0]
    worker._next_retention = 0.0
    dead_letters = list(dead)
    worker._clear_dead_letters = lambda days: _next(dead_letters)  # type: ignore[method-assign]
    return worker


def _next(answers: list[bool | Exception]) -> bool:
    answer = answers.pop(0) if answers else False
    if isinstance(answer, Exception):
        raise answer
    return answer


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


# ----- dead letters (ADR-0020 B10); the stream itself: test_dead_letter_retention.py


def test_a_full_batch_of_dead_letters_continues_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "clear_expired_content", lambda *_: 0)
    worker = _worker(Database(), [5.0], True, False)
    worker.apply_retention()
    assert worker._next_retention == 5.0
    worker.apply_retention()
    assert worker._next_retention == 5.0 + RETENTION_INTERVAL_S


@pytest.mark.parametrize(
    "error",
    [
        redis.exceptions.ConnectionError("down"),
        redis.exceptions.TimeoutError("slow"),
        redis.exceptions.OutOfMemoryError("full"),
        redis.exceptions.ResponseError("WRONGTYPE"),
    ],
)
def test_a_redis_failure_does_not_reach_the_loop(
    error: Exception, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "clear_expired_content", lambda *_: 2)
    worker = _worker(Database(), [5.0], error)
    assert worker.apply_retention() == 2  # PostgreSQL was cleared all the same.
    assert worker._next_retention == 5.0 + RETENTION_INTERVAL_S


def _text(**changes: Any) -> str:
    return json.dumps(event(**changes))


CONTENT = {"input_text": "canary", "citations": [{"source_id": "s1"}]}


def test_content_is_taken_out_and_the_rest_stays() -> None:
    text = _text(content=CONTENT)
    kept = _without_content(text, keep_invalid=False)
    expected = json.loads(text) | {"content": {"citations": [{"source_id": "s1"}]}}
    assert json.loads(kept) == expected
    assert _without_content(kept, keep_invalid=False) == kept  # A second time changes nothing.


@pytest.mark.parametrize("content", [None, {"citations": [{"source_id": "s1"}]}])
def test_text_without_content_is_not_changed(content: Any) -> None:
    text = " " + (_text() if content is None else _text(content=content))
    assert _without_content(text, keep_invalid=False) == text


@pytest.mark.parametrize(
    "text",
    [
        '{"canary',
        "[" * 100_000,
        '["canary"]',
        '{"prompt":"canary"}',
        _text(prompt="canary", content=CONTENT),
        _text(content="canary"),
        "",
    ],
    ids=["cut", "deep", "list", "no event", "unknown field", "content is text", "empty"],
)
def test_text_that_is_no_event_is_removed_after_the_retention(text: str) -> None:
    assert _without_content(text, keep_invalid=False) == ""


def test_a_project_that_may_capture_keeps_content_until_the_retention() -> None:
    text = _text(content=CONTENT)
    project = json.loads(text)["project_id"]
    allowed = frozenset({project})
    assert _without_content(text, allowed=allowed, keep_invalid=True) == text
    other = _without_content(text, allowed=frozenset({"other"}), keep_invalid=True)
    assert "canary" not in other


# ----- the statement itself (Phase 3 audit F6); its effect: test_sample_stack.py


def test_the_statement_touches_only_old_rows_that_have_content() -> None:
    sent: list[tuple[str, dict[str, int]]] = []

    class Connection:
        def execute(self, statement: Any, values: dict[str, int]) -> Any:
            sent.append((str(statement), values))
            return type("Result", (), {"rowcount": 4})

    assert clear_expired_content(Connection(), 30, 1000) == 4  # type: ignore[arg-type]
    ((statement, values),) = sent
    assert "SET content = NULL" in statement
    assert "received_at < now() - make_interval(days => :days)" in statement
    assert "content IS NOT NULL AND content <> 'null'::jsonb" in statement
    assert values == {"days": 30, "limit": 1000}
