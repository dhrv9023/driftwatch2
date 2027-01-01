"""The benchmark against PostgreSQL (gates P7-2 to P7-4, P7-7, P7-10; P7-D2 to P7-D5)."""

# ruff: noqa: S608 - the statements are constants of this file; no text from outside is in them.

import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from benchmark_support import made, project, quiet, recorded_file, scenario
from driftwatch_benchmark import ledger, records
from driftwatch_benchmark.labels import time_to_detect
from driftwatch_benchmark.report import json_text
from driftwatch_cli import benchmark, benchmark_engine, main
from driftwatch_cli.benchmark_store import PREFIX, Server, VirtualTime, virtual_engine
from driftwatch_core.settings import Settings, load_settings
from driftwatch_detector.runner import Runner
from driftwatch_ingest.detection_store import DetectionStore
from sqlalchemy import text
from stack import ROOT, Stack

pytestmark = pytest.mark.integration


@pytest.fixture
def env(stack: Stack, monkeypatch: pytest.MonkeyPatch) -> Iterator[Settings]:
    for name in list(os.environ):
        if name.startswith("DRIFTWATCH_"):
            monkeypatch.delenv(name)
    for name, value in stack.owner_env().items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("DRIFTWATCH_LOG_LEVEL", "WARNING")
    yield load_settings(env_file=None)
    assert _left(stack) == 0


@pytest.fixture
def place(tmp_path: Path) -> Path:
    """A repository in small: its own scenarios, and the migrations of this one."""
    project(tmp_path, scenario(), quiet(), controls=True)
    shutil.copy(ROOT / "alembic.ini", tmp_path)
    shutil.copytree(ROOT / "migrations", tmp_path / "migrations")
    return tmp_path


def _left(stack: Stack) -> int:
    databases = f"SELECT count(*) FROM pg_database WHERE datname LIKE '{PREFIX}%'"
    roles = f"SELECT count(*) FROM pg_roles WHERE rolname LIKE '{PREFIX}%'"
    return int(stack.psql(databases)) + int(stack.psql(roles))


def _command(place: Path, output: str, *more: str) -> list[str]:
    where = ["--set", str(place / "benchmarks/set.json"), "--output", str(place / output)]
    return ["benchmark", "run", *where, *more]


def _task(value: dict[str, Any], level: float | None, repeat: int = 1) -> benchmark_engine.Task:
    chosen = made(value)
    seed = records.run_seed(chosen.seed, "calibration", chosen, level, repeat)
    return benchmark_engine.Task(chosen, "calibration", level, True, repeat, seed, False)


_TABLES = (
    "SELECT string_agg(format('%I.%I', schemaname, relname), ' ' ORDER BY schemaname, relname)"
    " FROM pg_stat_user_tables"
)


def _contents(stack: Stack) -> dict[str, str]:
    """A hash of every row of every table in the user's own database."""
    return {
        table: stack.psql(f"SELECT md5(coalesce(string_agg(t::text, ',' ORDER BY t::text), ''))"
                          f" FROM {table} t")
        for table in stack.psql(_TABLES).split()
    }  # fmt: skip


def test_benchmark_finds_the_fault_and_touches_no_other_data(
    stack: Stack, env: Settings, place: Path
) -> None:
    before = _contents(stack)
    assert len(before) > 15
    assert main.main(_command(place, "one", "--jobs", "2")) == 0
    assert _contents(stack) == before
    first, _ = records.read_result(place / "one" / "results.json")
    assert first.missing() == [] and len(first.runs) == 3
    strong = next(run for run in first.runs if run.level == 1500.0)
    # A window of 5 minutes, 60 s to settle, a look every 30 s: never faster, and not two late.
    found = time_to_detect(strong, "latency")
    assert found is not None and 60 <= found <= 2 * 300 + 60 + 30
    assert all(state == "ok" for state in first.runs[-1].series["latency"].states)
    assert main.main(_command(place, "two")) == 0
    second, _ = records.read_result(place / "two" / "results.json")
    assert second.runs == first.runs  # Another process, one job in place of two.


def test_production_runner_and_store_do_the_work(
    env: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: Counter[str] = Counter()

    def counted(owner: type, name: str) -> None:
        real = getattr(owner, name)

        def call(*args: Any, **more: Any) -> Any:
            calls[f"{owner.__name__}.{name}"] += 1
            return real(*args, **more)

        monkeypatch.setattr(owner, name, call)

    counted(Runner, "cycle")
    counted(DetectionStore, "record")
    counted(DetectionStore, "numbers")
    counted(DetectionStore, "contents")
    with Server(env, ROOT) as server:
        run = benchmark_engine.run(_task(scenario(), 1500.0), server.add_database(1), None, None)
    assert calls["Runner.cycle"] >= 60
    assert calls["DetectionStore.record"] >= sum(len(s.states) for s in run.series.values())
    assert calls["DetectionStore.numbers"] and calls["DetectionStore.contents"]


def test_time_of_an_alert_is_that_of_the_store_and_no_truth_is_stored(
    env: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    kept: dict[str, Any] = {}
    real = benchmark_engine.outcome

    def look(engine: Any, *args: Any) -> Any:
        with engine.connect() as connection:
            kept["alerts"] = connection.execute(
                text("SELECT created_at, content FROM detection.alerts ORDER BY created_at")
            ).all()
            tables = (
                connection.execute(
                    text(
                        "SELECT schemaname || '.' || relname FROM pg_catalog.pg_stat_user_tables"
                        " WHERE pg_catalog.has_table_privilege(relid, 'SELECT')"
                    )
                )
                .scalars()
                .all()
            )
            assert len(tables) > 15  # Everything that the runner's role can read.
            kept["text"] = "\n".join(
                "\n".join(connection.scalars(text(f"SELECT t::text FROM {table} t")))
                for table in tables
            )
        return real(engine, *args)

    monkeypatch.setattr(benchmark_engine, "outcome", look)
    task = _task(scenario(), 1500.0)
    with Server(env, ROOT) as server:
        run = benchmark_engine.run(task, server.add_database(1), None, None)
    assert [a.created_at for a in run.alerts] == [row.created_at for row in kept["alerts"]]
    assert run.alerts and all(a.created_at.year == 2030 for a in run.alerts)
    stored = kept["text"].lower()
    assert "fixture question" in stored  # The search does look at the rows.
    for word in (task.seed, "test-latency", "scenario", "inject", "expected"):
        assert word not in stored, word
    assert not re.search(r"(?<!de)fault", stored)


def test_window_without_a_state_is_no_quiet_window(env: Settings) -> None:
    """Nobody looked. That must end the run, and not count as ``ok``."""
    begin = benchmark_engine.BEGIN
    configs = benchmark_engine.configurations(controls=False)
    with (
        Server(env, ROOT) as server,
        virtual_engine(server.add_database(1), VirtualTime(begin)) as engine,
        pytest.raises(benchmark_engine.Incomplete),
    ):
        benchmark_engine.outcome(engine, "app-one", configs, begin, begin + timedelta(minutes=30))


def test_clock_of_one_transaction_is_the_clock_of_the_run(env: Settings) -> None:
    clock = VirtualTime(benchmark_engine.BEGIN)
    with (
        Server(env, ROOT) as server,
        virtual_engine(server.add_database(1), clock) as engine,
    ):
        store = DetectionStore(engine)
        assert store.now() == benchmark_engine.BEGIN
        later = benchmark_engine.BEGIN + benchmark_engine.LOOK
        clock.move_to(later)
        assert store.now() == later


# ----- held-out


def _freeze(place: Path, set_file: Path) -> None:
    from driftwatch_benchmark.schema import load_set

    _, scenarios = load_set(set_file)
    now = benchmark.freeze_now(place, scenarios)
    (place / "benchmarks" / ledger.FREEZE).write_text(json.dumps(now), encoding="utf-8")


def test_held_out_split_is_run_once(env: Settings, place: Path) -> None:
    set_file = place / "benchmarks" / "set.json"
    folder = place / "benchmarks"
    assert main.main(_command(place, "a", "--split", "held_out")) == 22
    _freeze(place, set_file)
    assert main.main(_command(place, "b", "--split", "held_out", "--jobs", "2")) == 0
    found, _ = records.read_result(place / "b" / "results.json")
    lines = ledger.entries(folder)
    assert {line["run_id"] for line in lines} == {found.header.run_id} and len(lines) == 2
    assert found.header.freeze_sha256 == lines[0]["freeze_sha256"]
    assert main.main(_command(place, "c", "--split", "held_out")) == 22
    assert not (place / "c" / "results.json").exists()
    assert [line["kind"] for line in ledger.entries(folder)[2:]] == ["refused", "refused"]


# ----- failures


def _start(place: Path, *more: str) -> subprocess.Popen[bytes]:
    code = "import sys; from driftwatch_cli.main import run; run()"
    return subprocess.Popen(  # noqa: S603 - this interpreter and constants
        [sys.executable, "-c", code, *_command(place, "out", *more)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _wait(stack: Stack, sql: str, timeout: float = 90) -> None:
    end = time.monotonic() + timeout
    while stack.psql(sql) in ("", "0", "f"):
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(0.2)


_WORKING = f"SELECT count(*) FROM pg_stat_activity WHERE datname ~ '^{PREFIX}[0-9a-f]+_[0-9]+$'"


def test_killed_benchmark_leaves_its_ledger_line_and_no_result(
    stack: Stack, env: Settings, place: Path
) -> None:
    _freeze(place, place / "benchmarks" / "set.json")
    process = _start(place, "--split", "held_out")
    try:
        _wait(stack, _WORKING)
    finally:
        process.kill()
        process.wait()
    assert [line["kind"] for line in ledger.entries(place / "benchmarks")] == ["held_out"] * 2
    assert list((place / "out").iterdir()) == []
    _wait(stack, f"SELECT count(*) = 0 FROM pg_stat_activity WHERE datname LIKE '{PREFIX}%'")
    assert _left(stack) > 0
    with Server(env, ROOT):  # The next benchmark removes what a dead one left.
        assert _left(stack) == 2  # Its own template and role.


def test_running_benchmark_is_not_taken_for_a_dead_one(stack: Stack, env: Settings) -> None:
    with Server(env, ROOT) as first:
        own = first.add_database(1)
        with Server(env, ROOT) as second:
            assert second.mark != first.mark
        name = own.database_name
        assert stack.psql(f"SELECT count(*) FROM pg_database WHERE datname = '{name}'") == "1"
        benchmark_engine.run(_task(quiet(), None), own, None, None)


def test_lost_database_makes_a_run_invalid_and_it_is_repeated_once(
    stack: Stack, env: Settings, place: Path
) -> None:
    process = _start(place)
    try:
        _wait(stack, _WORKING)
        stack.compose("restart", "postgres")
        assert process.wait(timeout=240) == 0
    finally:
        process.kill()
    found, _ = records.read_result(place / "out" / "results.json")
    assert found.missing() == []
    lost = [run for run in found.runs if not run.valid]
    assert lost and {(run.attempt, tuple(run.invalid)) for run in lost} == {
        (1, ("database_failed",))
    }
    # Each lost run is kept beside its repeat, and a run that was not lost has none.
    repeated = {(run.name, run.level) for run in found.runs if run.attempt == 2}
    assert repeated == {(run.name, run.level) for run in lost}


def test_export_can_be_made_again_from_the_stored_result(env: Settings, place: Path) -> None:
    assert main.main(_command(place, "one", "--jobs", "2")) == 0
    source = place / "one"
    again = ["benchmark", "report", "--result", str(source / "results.json")]
    assert main.main([*again, "--output", str(place / "again")]) == 0
    for name in ("report.json", "report.md", "windows.csv", "runs.csv"):
        assert (source / name).read_bytes() == (place / "again" / name).read_bytes()


def test_one_failing_scenario_does_not_stop_the_others(
    env: Settings, place: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = Server.add_database

    def add(self: Server, number: int) -> Settings:
        found = real(self, number)
        if number in (0, 3):  # The first run, and its repeat.
            self.drop_database(found)
        return found

    monkeypatch.setattr(Server, "add_database", add)
    assert main.main(_command(place, "out")) == 21
    found, _ = records.read_result(place / "out" / "results.json")
    assert found.missing() == [("test-latency@1", "20.0", 1)]
    assert sum(run.valid for run in found.runs) == 2
    text_ = (place / "out" / "report.md").read_text("utf-8")
    assert "INCOMPLETE" in text_ and json_text(records.as_file(found))


def _recorded(root: Path, name: str, answers: list[dict[str, Any]]) -> dict[str, Any]:
    source = recorded_file(root, answers)
    (root / "recorded.json").rename(root / f"{name}.json")
    value: dict[str, Any] = quiet(name) | {"kind": "fixture"}
    value["injection"] = value["injection"] | {
        "workload": "recorded",
        "sources": [source | {"file": f"{name}.json"}],
    }
    return value


def test_error_in_one_run_is_listed_and_the_others_finish(env: Settings, tmp_path: Path) -> None:
    good: dict[str, Any] = {
        "case_id": "q01",
        "error": None,
        "latency_ms": 600.0,
        "input_tokens": 700,
        "output_tokens": 30,
        "results": {"groundedness_lexical": {"state": "ok", "n": 1, "d": 1}},
    }
    failed = good | {"error": "model_other", "latency_ms": None, "input_tokens": None}
    values = [
        _recorded(tmp_path, "test-broken", [good | {"latency_ms": "no number"}]),
        _recorded(tmp_path, "test-failed-calls", [good] * 9 + [failed]),
    ]
    project(tmp_path, *values, kind="fixture")
    shutil.copy(ROOT / "alembic.ini", tmp_path)
    shutil.copytree(ROOT / "migrations", tmp_path / "migrations")
    assert main.main(_command(tmp_path, "out")) == 21
    found, _ = records.read_result(tmp_path / "out" / "results.json")
    assert found.missing() == [("test-broken@1", "None", 1)]
    told = [(run.name, run.attempt, run.invalid) for run in found.runs]
    assert told == [
        ("test-broken@1", 1, ["process_failed"]),
        ("test-broken@1", 2, ["process_failed"]),
        ("test-failed-calls@1", 1, []),
    ]
    # A call that failed without a duration is a request like any other, and is counted.
    last = found.runs[-1]
    assert 0 < last.failed_requests < last.requests
    assert set(last.series["latency"].states) == {"ok"}
