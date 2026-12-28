"""The worker against real Redis and PostgreSQL (ADR-0018 D11 to D16; gates P2-1 to P2-5, P2-7).

Each test sends its own events and checks them by event_id, so the tests share one stack.
"""

import json
import os
import subprocess
import sys
import time
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from driftwatch_core.settings import load_settings
from driftwatch_ingest.connections import make_engine, make_redis
from driftwatch_ingest.keys import StreamKeys
from driftwatch_ingest.reconcile import Counts, read_counts
from driftwatch_sdk import Client, build_event
from stack import PROJECT_ID, ROOT, Stack, WorkerProcess

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("empty_queue")]

EVENTS = "driftwatch:v1:events"
# Small numbers so that a test can outlast the whole retry budget: 0.1 + 0.2 + 0.4 + 0.8 s.
FAST = {
    "retry_backoff_base_ms": "100",
    "pending_idle_ms": "1000",
    "outage_probe_interval_ms": "500",
}


def _event(**fields: Any) -> str:
    return build_event(project_id=PROJECT_ID, request_id="req-w", operation="chat.answer", **fields)


def _ids(events: list[str]) -> list[str]:
    return [json.loads(event)["event_id"] for event in events]


def _send(stack: Stack, events: list[str]) -> None:
    with Client(stack.api, stack.token) as client:
        for start in range(0, len(events), 50):
            result = client.send_batch(events[start : start + 50])
            assert result.accepted == len(events[start : start + 50])


def _rows(stack: Stack, ids: list[str]) -> int:
    quoted = ",".join(f"'{uuid.UUID(i)}'" for i in ids)  # uuid.UUID: only hex reaches SQL.
    return int(
        stack.psql(f"SELECT count(*) FROM request_observations WHERE event_id IN ({quoted})")  # noqa: S608
    )


def _counts(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> Counts:
    for name, value in stack.settings_env().items():
        monkeypatch.setenv(name, value)
    settings = load_settings(env_file=None)
    engine = make_engine(settings)
    try:
        return read_counts(
            make_redis(settings), StreamKeys.from_prefix(settings.stream_prefix), engine
        )
    finally:
        engine.dispose()


def _until(check: Any, timeout: float = 60, what: str = "condition") -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.2)
    raise TimeoutError(what)


def _drained(stack: Stack) -> bool:
    return int(stack.redis_cli("XLEN", EVENTS)) == 0


@pytest.fixture
def worker(stack: Stack) -> Iterator[WorkerProcess]:
    running = WorkerProcess(stack, **FAST)
    yield running
    running.kill()


def test_one_sdk_call_ends_as_one_row(stack: Stack, worker: WorkerProcess) -> None:
    """P2-1."""
    events = [_event()]
    _send(stack, events)
    _until(lambda: _rows(stack, _ids(events)) == 1, what="the row")
    _until(lambda: _drained(stack), what="the stream to drain")
    assert _rows(stack, _ids(events)) == 1


def test_redelivery_is_idempotent(
    stack: Stack, worker: WorkerProcess, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P2-2: the same event_id delivered 5 times gives one row and 4 counted duplicates."""
    before = _counts(stack, monkeypatch)
    event = _event()
    for _ in range(5):
        _send(stack, [event])
    _until(lambda: _drained(stack), what="the stream to drain")
    after = _counts(stack, monkeypatch)
    assert _rows(stack, _ids([event])) == 1
    assert after.duplicates_ignored - before.duplicates_ignored == 4
    assert after.balanced


@pytest.mark.parametrize("mode", ["kill-before-commit", "kill-after-commit"])
def test_a_killed_worker_loses_nothing_and_duplicates_nothing(
    stack: Stack, mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P2-3 and P2-5: the entries are reclaimed by another worker and stored exactly once."""
    events = [_event() for _ in range(20)]
    _send(stack, events)
    doomed = WorkerProcess(stack, mode, **FAST)
    assert doomed.wait() == 17  # It died at the injected point.
    committed = _rows(stack, _ids(events))
    assert committed == (20 if mode == "kill-after-commit" else 0)
    assert int(stack.redis_cli("XLEN", EVENTS)) >= 20  # Nothing was acknowledged.
    rescuer = WorkerProcess(stack, **FAST)
    try:
        _until(lambda: _drained(stack), what="the reclaimed entries to drain")
    finally:
        rescuer.kill()
    assert _rows(stack, _ids(events)) == 20
    assert _counts(stack, monkeypatch).balanced


def test_a_postgres_outage_spends_no_budget_and_dead_letters_only_poison(
    stack: Stack, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P2-4 (a), (b), (c) and P2-7 (PostgreSQL unavailable, malformed in the worker, exhausted)."""
    before = _counts(stack, monkeypatch)
    worker = WorkerProcess(stack, **FAST)
    try:
        # (c) before the outage: an entry that fails re-validation (it never passes the API, so it
        # is written to the stream directly), and one the database refuses (NUL in jsonb).
        stack.redis_cli(
            "XADD",
            EVENTS,
            "*",
            "v",
            "1",
            "event_id",
            "x",
            "received_at",
            "2026-12-22T10:00:00Z",
            "event",
            '{"schema_version":"1.0"}',
        )
        stack.redis_cli("HINCRBY", "driftwatch:v1:stats", "accepted", "1")  # As the API would.
        poison = [_event(attributes={"note": "a\u0000b"})]
        _send(stack, poison)
        # Both are settled before the outage starts: the NUL event spends its whole budget
        # (0.1 + 0.2 + 0.4 + 0.8 s) against a healthy database, and leaves no attempt record.
        _until(
            lambda: _counts(stack, monkeypatch).dead_lettered - before.dead_lettered == 2,
            what="the two pre-outage poison entries to be dead-lettered",
        )
        stack.compose("stop", "postgres")
        stack.wait_for("/readyz", "degraded")
        # (a) during the outage: healthy events and the same two poison kinds again.
        healthy = [_event() for _ in range(30)]
        _send(stack, healthy)
        poison.append(_event(attributes={"note": "c\u0000d"}))
        _send(stack, poison[1:])
        time.sleep(6)  # Four times the whole retry budget.
        assert stack.redis_cli("HLEN", "driftwatch:v1:attempts") == "0"  # No attempt spent.
        stack.compose("start", "postgres")
        stack.wait_for("/readyz", "ready", timeout=60)
        # (b) the backlog drains and the counts balance.
        _until(lambda: _drained(stack), timeout=90, what="the backlog to drain")
    finally:
        worker.kill()
    after = _counts(stack, monkeypatch)
    assert _rows(stack, _ids(healthy)) == 30
    assert _rows(stack, _ids(poison)) == 0
    assert (
        after.dead_lettered - before.dead_lettered == 3
    )  # 1 re-validation + 2 NUL; no healthy one
    assert after.balanced
    reasons = stack.redis_cli("XREVRANGE", "driftwatch:v1:events:dead", "+", "-", "COUNT", "3")
    assert reasons.count("persistence_constraint_violation") == 2
    assert reasons.count("missing_field") == 1


def test_sigterm_finishes_the_batch_and_exits_cleanly(stack: Stack) -> None:
    worker = WorkerProcess(stack, **FAST)
    events = [_event() for _ in range(50)]
    _send(stack, events)
    _until(lambda: _rows(stack, _ids(events)) > 0, what="the first rows")
    assert worker.stop() == 0
    pending = stack.redis_cli("XPENDING", EVENTS, "workers").splitlines()[0]
    assert pending == "0"  # Nothing committed was left unacknowledged.


def test_the_reconcile_command_reports_a_balanced_state(
    stack: Stack, worker: WorkerProcess
) -> None:
    """D16: the command reads both stores, changes nothing, and exits 0 when balanced."""
    _send(stack, [_event() for _ in range(5)])
    _until(lambda: _drained(stack), what="the stream to drain")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
    result = subprocess.run(  # noqa: S603 - this interpreter, a script of this repository
        [sys.executable, str(ROOT / "scripts" / "reconcile.py")],
        env=env | stack.settings_env(),
        cwd=ROOT / "tests",  # No .env there: only the settings passed in are read.
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr[-500:]
    counts = json.loads(result.stdout)
    assert counts["balanced"] is True
    assert counts["in_stream"] == 0
    assert counts["rows"] >= 5
    assert stack.redis_password not in result.stdout + result.stderr


def test_compose_starts_all_five_services_from_clean() -> None:
    """P2-8: Redis, PostgreSQL, the migration, the API and the worker, with health checks."""
    with Stack(services=("redis", "postgres", "migrate", "api", "worker")) as full:
        states = full.compose("ps", "--all", "--format", "{{.Service}} {{.State}} {{.Health}}")
        lines = sorted(line.split(" ", 1) for line in states.strip().splitlines())
        assert lines == [
            ["api", "running healthy"],
            ["migrate", "exited "],
            ["postgres", "running healthy"],
            ["redis", "running healthy"],
            ["worker", "running healthy"],
        ]
        assert full.psql("SELECT version_num FROM alembic_version") == "0008"
        event = _event()
        _send(full, [event])
        _until(lambda: _rows(full, _ids([event])) == 1, what="the row via the Compose worker")
