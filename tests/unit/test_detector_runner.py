"""The runner without a database (gates 6A-5, 6A-9 and 6A-10; PLAN 4 and 5)."""

import ast
import json
import re
import secrets
import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg
import pytest
import sqlalchemy.exc
from driftwatch_core.settings import Settings
from driftwatch_detection.config import DetectorConfig, load_current
from driftwatch_detection.detectors import windows
from driftwatch_detector import declare
from driftwatch_detector.health import serve
from driftwatch_detector.main import run
from driftwatch_detector.runner import MESSAGES, Runner, choose
from driftwatch_ingest.detection_store import (
    BaselineRefused,
    Declared,
    Finding,
    Known,
    Read,
    RecordConflict,
    Stored,
)
from structlog.testing import capture_logs

ROOT = Path(__file__).parents[2]
CONFIGS = load_current()
NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)
DOWN = sqlalchemy.exc.OperationalError("SELECT 1", {}, psycopg.OperationalError("refused"))
CANARY = "canary-of-a-prompt"


class FakeStore:
    """No event at all, unless a test says otherwise."""

    def __init__(self) -> None:
        self.found: list[Finding] = []
        self.beats: list[dict[str, int]] = []
        self.fail: Callable[[str, str], None] = lambda project, detector: None
        self.registered: list[str] = []
        self.first = True

    def now(self) -> datetime:
        return NOW

    def register(self, detector_id: str, version: str, content: str) -> None:
        self.registered.append(detector_id)

    def projects(self) -> list[str]:
        return ["b"]

    def baselines(self, project: str) -> list[Declared]:
        return []

    def known(self, project: str, detector: str, *_: Any) -> dict[datetime, Known]:
        self.fail(project, detector)
        return {
            f.window_start: Known(f.revision, f.state, f.input_sha256)
            for f in self.found
            if (f.project, f.detector_id) == (project, detector)
        }

    def events_per_window(self, *_: Any) -> dict[datetime, int]:
        return {}

    def numbers(self, *_: Any) -> Read:
        return Read(0, 0, {}, {}, 0, [])

    contents = numbers

    def record(self, finding: Finding) -> Stored | None:
        if not self.first:
            return None
        self.found.append(finding)
        return Stored(finding.detection_id, None, False)

    def beat(self, **figures: int) -> None:
        self.beats.append(figures)


def _runner(store: FakeStore, **settings: Any) -> Runner:
    given: dict[str, Any] = {"project_token_hashes": {"a": "0" * 64}} | settings
    return Runner(Settings(**given), store, CONFIGS)  # type: ignore[arg-type]


def _count(runner: Runner, name: str, **labels: str) -> float | None:
    return runner.metrics.registry.get_sample_value(name, labels)


def test_without_events_every_window_is_judged_and_none_is_ok() -> None:
    store = FakeStore()
    _runner(store).cycle()
    assert {f.project for f in store.found} == {"a", "b"}  # Configured or seen in the database.
    for config in CONFIGS:
        starts = [
            f.window_start
            for f in store.found
            if (f.project, f.detector_id) == ("a", config.detector_id)
        ]
        assert starts == windows(config, NOW)  # Each once, the oldest first.
    states = {(f.detector_id, f.state) for f in store.found}
    assert states == {
        ("latency", "insufficient_data"),
        ("tokens-input", "insufficient_data"),
        ("tokens-output", "insufficient_data"),
        ("quality", "not_evaluable"),
    }
    assert store.beats == [{"failures": 0, "projects": 2, "left_out": 0}]


def test_an_unchanged_window_is_not_written_again() -> None:
    store = FakeStore()
    runner = _runner(store)
    runner.cycle()
    before = len(store.found)
    runner.cycle()
    assert len(store.found) == before and len(store.beats) == 2
    assert store.registered == [config.detector_id for config in CONFIGS]


def test_a_detection_that_another_runner_stored_is_not_counted() -> None:
    store = FakeStore()
    store.first = False
    runner = _runner(store)
    runner.cycle()
    name = "driftwatch_detector_evaluations_total"
    assert _count(runner, name, detector="latency", state="insufficient_data") == 0


def test_one_failure_stops_neither_the_others_nor_the_heartbeat() -> None:
    store = FakeStore()

    def fail(project: str, detector: str) -> None:
        if (project, detector) == ("a", "tokens-input"):
            raise ValueError(CANARY)

    store.fail = fail
    runner = _runner(store)
    with capture_logs() as logs:
        runner.cycle()
    judged = {(f.project, f.detector_id) for f in store.found}
    assert len(judged) == 7 and ("a", "tokens-input") not in judged
    assert store.beats[0]["failures"] == 1
    assert _count(runner, "driftwatch_detector_failures_total", detector="tokens-input") == 1
    failed = [line for line in logs if line["event"] == "evaluation_failed"]
    assert [line["error_type"] for line in failed] == ["ValueError"]
    assert CANARY not in json.dumps(logs)


def test_without_the_database_there_is_no_heartbeat() -> None:
    store = FakeStore()

    def fail(*_: str) -> None:
        raise DOWN

    store.fail = fail
    with pytest.raises(sqlalchemy.exc.OperationalError):
        _runner(store).cycle()
    assert store.beats == []


def test_the_loop_outlives_an_outage_and_stops_when_told() -> None:
    store, stop = FakeStore(), threading.Event()
    calls = 0

    def fail(*_: str) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise DOWN

    real = store.beat

    def beat(**figures: int) -> None:
        real(**figures)
        stop.set()

    store.fail = fail
    store.beat = beat  # type: ignore[method-assign]
    runner = _runner(store, detector_interval_s=1)
    with capture_logs() as logs:
        runner.run(stop)
    assert len(store.beats) == 1
    assert _count(runner, "driftwatch_detector_failures_total", detector="cycle") == 1
    events = [line["event"] for line in logs]
    assert (events[0], events[1], events[-1]) == (
        "detector_started",
        "cycle_failed",
        "detector_stopped",
    )


def test_a_changed_configuration_ends_the_runner() -> None:
    """Waiting does not heal it; the container must say so."""
    store = FakeStore()

    def conflict(*_: str) -> None:
        raise RecordConflict("another content")

    store.register = conflict  # type: ignore[assignment]
    with pytest.raises(RecordConflict):
        _runner(store).run(threading.Event())


def test_the_baseline_of_a_window() -> None:
    def one(number: int, start: int, end: int) -> Declared:
        at = [NOW + timedelta(minutes=minute) for minute in (start, end)]
        return Declared(UUID(int=number), *at)

    newest, older, oldest = one(3, 5, 20), one(2, -30, 0), one(1, -90, -60)
    assert choose([newest, older, oldest], NOW) is older  # Ends exactly at the start.
    assert choose([newest, older, oldest], NOW - timedelta(minutes=1)) is oldest
    assert choose([newest], NOW) is newest  # Only to say what is wrong with it.
    assert choose([], NOW) is None


def test_every_label_comes_from_a_fixed_list() -> None:
    runner = _runner(FakeStore())
    runner.cycle()
    names = {config.detector_id for config in CONFIGS}
    allowed = {
        "detector": names | {"cycle"},
        "state": {"ok", "detected", "insufficient_data", "not_evaluable"},
        "severity": {"warning", "critical"},
    }
    seen = 0
    for family in runner.metrics.registry.collect():
        for sample in family.samples:
            seen += 1
            for label, value in sample.labels.items():
                assert value in allowed[label]
    assert seen < 80


def test_the_messages_have_only_numbers_to_fill_in() -> None:
    assert set(MESSAGES) == {config.signal.kind for config in CONFIGS}
    for template in MESSAGES.values():
        assert set(re.findall(r"{(.*?)}", template)) == {"change:.2f", "limit:g"}


# ----- not in the ingestion path (6A-9)


def _imports(folder: str) -> set[str]:
    found = set()
    for path in (ROOT / folder).rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                found.add(node.module)
                found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def _any(names: set[str], *prefixes: str) -> set[str]:
    return {n for n in names if any(n == p or n.startswith(p + ".") for p in prefixes)}


def test_the_runner_and_the_ingestion_path_do_not_know_each_other() -> None:
    runner = _imports("apps/detector") | _imports("packages/detection")
    assert _any(runner, "driftwatch_ingest.detection_store")  # The search works.
    foreign = (
        "driftwatch_api",
        "driftwatch_worker",
        "redis",
        "driftwatch_providers",
        "httpx",
        "opentelemetry",
    )
    assert not _any(runner, *foreign, "driftwatch_ingest.queue", "driftwatch_judge")
    for folder in ("apps/api", "apps/worker", "packages/ingest", "packages/core"):
        assert not _any(_imports(folder), "driftwatch_detector", "driftwatch_detection")


# ----- the health endpoint and the commands


def test_the_health_endpoint() -> None:
    alive = True
    runner = _runner(FakeStore())
    server = serve("127.0.0.1", 0, runner.metrics.registry, lambda: alive)
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def get(path: str) -> tuple[int, str]:
        try:
            with urllib.request.urlopen(base + path, timeout=5) as answer:  # noqa: S310 - loopback
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as error:
            with error:
                return error.code, ""

    try:
        assert get("/livez") == (200, '{"state":"alive"}')
        assert "driftwatch_detector_last_cycle_timestamp_seconds 0.0" in get("/metrics")[1]
        assert get("/other")[0] == 404
        alive = False
        assert get("/livez")[0] == 503
    finally:
        server.shutdown()
        server.server_close()


def test_the_runner_needs_the_password_of_the_database(monkeypatch: pytest.MonkeyPatch) -> None:
    from driftwatch_core.settings import ConfigurationError

    monkeypatch.setattr("driftwatch_detector.main.load_settings", lambda: Settings())
    with pytest.raises(ConfigurationError):
        run()


class FakeDeclaring:
    error: Exception | None = None
    calls: list[tuple[Any, ...]]

    def __init__(self, engine: Any) -> None:
        pass

    def declare_baseline(
        self, project: str, start: datetime, end: datetime, *, least: timedelta, most: timedelta
    ) -> Declared:
        if FakeDeclaring.error is not None:
            raise FakeDeclaring.error
        FakeDeclaring.calls.append((project, start, end, least, most))
        return Declared(UUID(int=7), start, end)


ARGUMENTS = ["--project", "p", "--from", "2026-01-01T10:00:00Z", "--to", "2026-01-01T11:00:00Z"]


@pytest.fixture
def declaring(monkeypatch: pytest.MonkeyPatch) -> type[FakeDeclaring]:
    settings = Settings(database_password=secrets.token_hex(16))
    monkeypatch.setattr(declare, "load_settings", lambda: settings)
    monkeypatch.setattr(declare, "DetectionStore", FakeDeclaring)
    FakeDeclaring.error, FakeDeclaring.calls = None, []
    return FakeDeclaring


def test_a_baseline_is_declared(
    declaring: type[FakeDeclaring], capsys: pytest.CaptureFixture[str]
) -> None:
    assert declare.main(ARGUMENTS) == 0
    start = datetime(2026, 1, 1, 10, tzinfo=UTC)
    limits = (timedelta(minutes=5), timedelta(days=7))
    assert declaring.calls == [("p", start, start + timedelta(hours=1), *limits)]
    assert str(UUID(int=7)) in capsys.readouterr().out


@pytest.mark.parametrize(
    ("error", "status"), [(BaselineRefused("too short"), 2), (DOWN, 3), (ValueError(), None)]
)
def test_the_exit_status_of_the_command(
    declaring: type[FakeDeclaring],
    capsys: pytest.CaptureFixture[str],
    error: Exception,
    status: int | None,
) -> None:
    declaring.error = error
    if status is None:
        with pytest.raises(ValueError):
            declare.main(ARGUMENTS)
        return
    assert declare.main(ARGUMENTS) == status
    captured = capsys.readouterr()
    assert captured.out == "" and "SELECT" not in captured.err


@pytest.mark.parametrize(
    ("place", "value"),
    [
        (1, ""),
        (1, "a b"),
        (1, "p\n"),
        (1, "x" * 129),
        (3, "2026-01-01T10:00:00"),  # Without a zone.
        (3, "2026-01-01T10:00:00+02:00"),
        (3, "2026-02-30T10:00:00Z"),
        (5, "now"),
    ],
)
def test_the_command_refuses_bad_arguments(
    declaring: type[FakeDeclaring],
    capsys: pytest.CaptureFixture[str],
    place: int,
    value: str,
) -> None:
    with pytest.raises(SystemExit) as caught:
        declare.main([*ARGUMENTS[:place], value, *ARGUMENTS[place + 1 :]])
    assert caught.value.code == 2 and declaring.calls == []
    capsys.readouterr()


def test_each_configuration_names_a_signal_of_the_runner() -> None:
    assert all(isinstance(config, DetectorConfig) for config in CONFIGS)
    assert [config.detector_id for config in CONFIGS] == [
        "latency",
        "tokens-input",
        "tokens-output",
        "quality",
    ]
