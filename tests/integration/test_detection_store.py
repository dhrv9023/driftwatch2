"""Detections, alerts and the runner against PostgreSQL (gates 6A-2 to 6A-10; AR-21, AR-22).

A scratch database inside the stack of the session, with an application role of its own; each test
has projects of its own.
"""

# ruff: noqa: S608 - the statements are constants of this file; no text from outside is in them.

import json
import secrets
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from detection_support import (
    CONFIGS,
    Traffic,
    count,
    declare,
    metric,
    names,
    states,
    ten_minutes,
)
from driftwatch_core.settings import Settings
from driftwatch_detection.sampling import rank, threshold
from driftwatch_detector.runner import Runner
from driftwatch_ingest import detection_store
from driftwatch_ingest.connections import make_engine, make_owner_engine
from driftwatch_ingest.detection_store import (
    RECORDS,
    AlertFilter,
    BaselineRefused,
    DetectionReader,
    DetectionStore,
    Finding,
    Period,
    RecordConflict,
    make_detector_engine,
    verified_alert,
)
from driftwatch_ingest.queries import make_query_engine
from sqlalchemy import Engine, event, text
from sqlalchemy.exc import DBAPIError, OperationalError
from stack import ROOT, Stack
from test_database_roles import Scratch

pytestmark = pytest.mark.integration

_DENIED = "42501"
_REFUSED = "23000"  # What refuse_change() raises.
TEN = timedelta(minutes=10)
FIVE = timedelta(minutes=5)


class Database:
    def __init__(self, scratch: Scratch) -> None:
        self.scratch = scratch
        self.settings = scratch.settings()
        self.engine = make_detector_engine(self.settings)
        self.owner = make_owner_engine(self.settings)
        self.store = DetectionStore(self.engine)
        self.reader = DetectionReader(make_query_engine(self.settings))
        self.traffic = Traffic(self.engine)

    def runner(self, project: str, now: datetime, *, capture: bool = True) -> Runner:
        hashes = {project: "0" * 64}
        allowed = frozenset({project}) if capture else frozenset()
        settings = Settings(project_token_hashes=hashes, capture_allowlist=allowed)
        return Runner(settings, self.store, CONFIGS, now=lambda: now)

    def close(self) -> None:
        for engine in (self.engine, self.owner, self.reader._engine):
            engine.dispose()


@pytest.fixture(scope="module")
def db(stack: Stack) -> Iterator[Database]:
    scratch = Scratch(stack)
    scratch.upgrade()
    made = Database(scratch)
    for config in CONFIGS:
        made.store.register(config.detector_id, config.detector_version, config.content)
    yield made
    made.close()
    scratch.close()


@pytest.fixture
def own(stack: Stack) -> Iterator[Scratch]:
    """For what would disturb the other tests: an empty database."""
    scratch = Scratch(stack)
    yield scratch
    scratch.close()


@pytest.fixture
def project() -> str:
    return f"p-{secrets.token_hex(4)}"


START = ten_minutes() - timedelta(minutes=30)
NOW = START + TEN + timedelta(seconds=61)


def _all_alerts(db: Database, project: str) -> list[dict[str, Any]]:
    end = datetime.now(UTC) + timedelta(minutes=1)
    rows = db.reader.alerts(project, AlertFilter(end - timedelta(days=2), end, 100))
    found = [verified_alert(row) for row in rows]
    assert None not in found
    return [alert for alert in found if alert is not None]


def _state(error: DBAPIError) -> str | None:
    return getattr(error.orig, "sqlstate", None)


# ----- migration and rights (AR-21)


def test_0008_adds_a_schema_and_changes_nothing_else(own: Scratch) -> None:
    own.upgrade("0007")
    outside = (
        "SELECT md5(string_agg(x, ',' ORDER BY x)) FROM (SELECT table_name || column_name ||"
        " data_type AS x FROM information_schema.columns WHERE table_schema = 'public'"
        " UNION ALL SELECT table_name || grantee || privilege_type"
        " FROM information_schema.role_table_grants WHERE table_schema = 'public') t"
    )
    inside = (
        "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'detection'",
        "SELECT count(*) FROM pg_namespace WHERE nspname = 'detection'",
    )
    engine = make_owner_engine(own.settings())

    def ask(statement: str) -> Any:
        with engine.connect() as connection:
            return connection.execute(text(statement)).scalar_one()

    before = ask(outside)
    for command, found in (("upgrade", [6, 1]), ("downgrade", [0, 0]), ("upgrade", [6, 1])):
        target = "0008" if command == "upgrade" else "0007"
        done = own.alembic(command, target)
        assert done.returncode == 0, done.stderr[-800:]
        assert [ask(statement) for statement in inside] == found
        assert ask(outside) == before
    engine.dispose()


def test_the_migration_works_for_a_new_role_and_for_a_known_one(own: Scratch) -> None:
    own.upgrade("0008")  # In one go from nothing: the role did not exist before.
    engine = make_detector_engine(own.settings())
    DetectionStore(engine).register("latency", "1", "{}")
    engine.dispose()


def test_the_role_has_exactly_these_rights_on_the_new_tables(db: Database) -> None:
    with db.engine.connect() as connection:
        tables = connection.execute(
            text(
                "SELECT table_name, privilege_type FROM information_schema.role_table_grants"
                " WHERE grantee = current_user AND table_schema = 'detection'"
            )
        ).all()
        columns = connection.execute(
            text(
                "SELECT table_name, column_name FROM information_schema.role_column_grants"
                " WHERE grantee = current_user AND table_schema = 'detection'"
                " AND privilege_type = 'UPDATE'"
            )
        ).all()
        every = connection.execute(
            text(
                "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
                " WHERE n.nspname = 'detection' AND c.relkind = 'r'"
            )
        ).scalars()
        assert set(every) == {*RECORDS, "heartbeats"}
        assert not connection.execute(
            text("SELECT has_schema_privilege(current_user, 'detection', 'CREATE')")
        ).scalar_one()
    assert {tuple(row) for row in tables} == {
        (table, right) for table in (*RECORDS, "heartbeats") for right in ("SELECT", "INSERT")
    }
    assert {tuple(row) for row in columns} == {
        ("heartbeats", column)
        for column in ("beat_at", "cycles", "failures", "projects", "projects_left_out")
    }


@pytest.mark.parametrize("table", RECORDS)
def test_the_application_cannot_change_or_remove_a_record(db: Database, table: str) -> None:
    column = "value" if table == "evidence_references" else "content"
    for statement in (
        f"UPDATE detection.{table} SET {column} = 'x'",
        f"DELETE FROM detection.{table}",
        f"TRUNCATE detection.{table} CASCADE",
        f"ALTER TABLE detection.{table} DISABLE TRIGGER ALL",
        f"DROP TRIGGER {table}_immutable ON detection.{table}",
        f"DROP TABLE detection.{table} CASCADE",
        "DROP SCHEMA detection CASCADE",
        "CREATE TABLE detection.mine (x int)",
        "UPDATE detection.heartbeats SET runner = 'x'",
        "DELETE FROM detection.heartbeats",
    ):
        with pytest.raises(DBAPIError) as caught, db.engine.begin() as connection:
            connection.execute(text(statement))
        assert _state(caught.value) == _DENIED, statement


@pytest.mark.parametrize("table", RECORDS)
def test_the_owner_is_stopped_by_a_trigger_that_always_fires(db: Database, table: str) -> None:
    column = "value" if table == "evidence_references" else "content"
    for statement in (
        f"UPDATE detection.{table} SET {column} = 'x'",
        f"DELETE FROM detection.{table}",
        f"TRUNCATE detection.{table} CASCADE",
    ):
        with pytest.raises(DBAPIError) as caught, db.owner.begin() as connection:
            connection.execute(text("SET LOCAL session_replication_role = 'replica'"))
            connection.execute(text(statement))
        assert _state(caught.value) == _REFUSED


def test_a_role_that_could_change_a_record_gets_no_connection(own: Scratch) -> None:
    own.upgrade()
    settings = own.settings()
    owner = make_owner_engine(settings)
    for table, right in (("alerts", "UPDATE (severity)"), ("detections", "DELETE")):
        with owner.begin() as connection:
            connection.execute(text(f'GRANT {right} ON detection.{table} TO "{own.role}"'))
        engine = make_detector_engine(settings)
        with pytest.raises(OperationalError, match="could change"):
            DetectionStore(engine).now()
        engine.dispose()
        with owner.begin() as connection:
            connection.execute(text(f'REVOKE {right} ON detection.{table} FROM "{own.role}"'))
    engine = make_detector_engine(settings)
    DetectionStore(engine).now()
    engine.dispose()
    owner.dispose()


def test_the_database_refuses_a_state_without_its_reasons(db: Database, project: str) -> None:
    """``ok`` without a baseline, an unknown state, a wrong hash: not even a mistake in the code
    can store them."""
    good = {
        "id": secrets.token_hex(16),
        "state": "ok",
        "baseline": None,
        "content": "{}",
        "hash": detection_store.sha256("{}"),
        "revision": 1,
    }
    statement = text(
        "INSERT INTO detection.detections (detection_id, project_id, detector_id,"
        " detector_version, window_start, window_end, revision, state, reason, baseline_id,"
        " input_sha256, created_at, content, content_sha256) VALUES (CAST(:id AS uuid),"
        f" '{project}', 'latency', '1', now(), now() + interval '5 minutes', :revision, :state,"
        " 'x', CAST(:baseline AS uuid), 'x', now(), :content, :hash)"
    )
    for change, constraint in (
        ({}, "ck_detections_needs_baseline"),
        ({"state": "detected"}, "ck_detections"),
        ({"state": "healthy"}, "ck_detections_state"),
        ({"state": "insufficient_data", "hash": "0" * 64}, "ck_detections_hash"),
        ({"state": "insufficient_data", "revision": 11}, "ck_detections_revision"),
        ({"state": "insufficient_data", "revision": 0}, "ck_detections_revision"),
    ):
        with pytest.raises(DBAPIError, match=constraint), db.engine.begin() as connection:
            connection.execute(statement, good | change)


# ----- configuration and baseline


def test_a_version_keeps_its_configuration(db: Database) -> None:
    db.store.register("latency", "1", CONFIGS[0].content)
    with pytest.raises(RecordConflict):
        db.store.register("latency", "1", CONFIGS[0].content.replace("1.25", "1.26"))


def test_the_limits_of_a_declared_baseline(db: Database, project: str) -> None:
    end = db.store.now() - timedelta(minutes=1)
    tick = timedelta(microseconds=1)
    for start, stop in (
        (end - FIVE + tick, end),
        (end - timedelta(days=7) - tick, end),
        (end, end - FIVE),
        (end, end + timedelta(hours=1)),  # Not over yet.
    ):
        with pytest.raises(BaselineRefused):
            declare(db.store, project, start, stop)
    assert db.store.baselines(project) == []
    first = declare(db.store, project, end - FIVE, end)
    second = declare(db.store, project, end - timedelta(days=7), end)
    assert db.store.baselines(project) == [second, first]
    assert db.store.baselines("another") == []


# ----- the runner


def test_an_increase_gives_alerts_and_a_replay_none(db: Database, project: str) -> None:
    """6A-2 to 6A-4: usual traffic is ok; slower, longer and ungrounded answers are detected."""
    db.traffic.baseline(db.store, project, START - TEN)
    db.traffic.add(project, START - TEN, TEN, 120, seed=3)
    requests = db.traffic.add(project, START, TEN, 120, seed=4, factor=1.6, bad=0.6)
    db.runner(project, NOW).cycle()
    every = {"latency", "tokens-input", "tokens-output", "quality"}
    assert states(db.engine, project, START - TEN) == dict.fromkeys(every, ("ok", "no_shift"))
    assert states(db.engine, project, START) == dict.fromkeys(every, ("detected", "shift"))
    alerts = _all_alerts(db, project)
    # Five-minute detectors saw two such windows in a row: one alert each (A6-D18).
    assert sorted(alert["detector_id"] for alert in alerts) == sorted(every)
    for alert in alerts:
        assert alert["severity"] == ("critical" if alert["detector_id"] == "quality" else "warning")
        assert alert["window_start"] == START.isoformat(timespec="microseconds")
        assert alert["detector_version"] == "1" and len(alert["fingerprint"]) == 64
        found = [(r["type"], r["value"]) for r in alert["references"]]
        assert set(names(found, "request")) <= set(requests)
        assert len(names(found, "request")) == 20 and len(names(found, "trace")) == 20
        assert names(found, "prompt_version") == ["prompt-a@3"]
        assert names(found, "model_version") == ["stub/model-a@v1"]
        assert names(found, "retrieval_version") == ["retrieval-1"]
        assert names(found, "detector_evidence") == [f"detection:{alert['detection_id']}"]
    quality = next(a for a in alerts if a["detector_id"] == "quality")
    assert quality["evidence"]["evaluator"]["version"] == "1"
    assert 60 <= quality["evidence"]["window"]["sampled"] <= 120
    judge = quality["evidence"]["judge"]
    assert (judge["advisory"], judge["basis"]) == (True, False)


def test_unknown_and_estimated_tokens_are_left_out_and_counted(db: Database, project: str) -> None:
    db.traffic.baseline(db.store, project, START - TEN)
    db.traffic.add(project, START, FIVE, 60, seed=3)
    db.traffic.add(project, START, FIVE, 30, tokens="unknown")
    db.traffic.add(project, START, FIVE, 20, tokens="estimated", factor=50)
    db.traffic.add(project, START, FIVE, 10, status="error", factor=50)
    db.runner(project, NOW - FIVE).cycle()
    assert states(db.engine, project, START)["tokens-input"] == ("ok", "no_shift")
    row = next(r for r in db.reader.detector_status(project) if r["known_id"] == "tokens-input")
    window = json.loads(row["content"])["evidence"]["window"]
    assert window["events"] == 120 and window["usable"] == 60
    assert window["excluded"] == {"estimated": 20, "status_error": 10, "unknown": 30}


def test_only_unknown_tokens_cannot_be_evaluated(db: Database, project: str) -> None:
    db.traffic.baseline(db.store, project, START - TEN)
    db.traffic.add(project, START, TEN, 120, tokens="unknown")
    db.runner(project, NOW).cycle()
    found = states(db.engine, project, START)
    assert found["tokens-input"] == ("not_evaluable", "nothing_measured")
    assert found["tokens-output"] == ("not_evaluable", "nothing_measured")
    assert found["latency"] == ("ok", "no_shift")


def test_timeouts_count_as_slow_and_errors_do_not_count(db: Database, project: str) -> None:
    db.traffic.baseline(db.store, project, START - TEN)
    db.traffic.add(project, START, FIVE, 20, seed=3)
    db.traffic.add(project, START, FIVE, 40, status="timeout", factor=10, answer=None)
    db.traffic.add(project, START, FIVE, 50, status="error", factor=0.01, answer=None)
    db.runner(project, NOW - FIVE).cycle()
    assert states(db.engine, project, START)["latency"] == ("detected", "shift")
    evidence = _all_alerts(db, project)[0]["evidence"]["window"]
    assert evidence["shown"]["by_status"] == {"error": 50, "success": 20, "timeout": 40}
    assert evidence["excluded"] == {"status_error": 50}


def test_nothing_at_all_and_one_event_are_not_ok(db: Database, project: str) -> None:
    runner = db.runner(project, NOW)
    runner.cycle()
    assert {state for state, _ in states(db.engine, project, START).values()} == {
        "insufficient_data"
    }
    db.traffic.add(project, START, TEN, 1)
    runner.cycle()
    assert states(db.engine, project, START)["latency"] == ("insufficient_data", "no_baseline")
    assert (
        metric(runner, "driftwatch_detector_evaluations_total", detector="latency", state="ok") == 0
    )


def test_late_events_and_a_new_baseline_are_seen(db: Database, project: str) -> None:
    """After an outage of the worker the events arrive late (ARCHITECTURE 5)."""
    runner = db.runner(project, NOW)
    runner.cycle()
    assert states(db.engine, project, START)["latency"] == ("insufficient_data", "no_events")
    before = count(db.engine, "detections", project)
    runner.cycle()  # Nothing changed, so nothing is written again.
    assert count(db.engine, "detections", project) == before
    db.traffic.add(project, START, TEN, 120, late=timedelta(minutes=20))
    runner.cycle()
    assert states(db.engine, project, START)["latency"] == ("insufficient_data", "no_baseline")
    db.traffic.baseline(db.store, project, START - TEN)
    runner.cycle()
    assert states(db.engine, project, START)["latency"] == ("ok", "no_shift")
    db.traffic.add(project, START, TEN, 500, factor=9, seed=8)
    runner.cycle()  # A final state stays.
    assert states(db.engine, project, START)["latency"] == ("ok", "no_shift")


def test_a_window_is_evaluated_at_most_ten_times(db: Database, project: str) -> None:
    runner = db.runner(project, NOW)
    for _ in range(12):
        db.traffic.add(project, START, TEN, 1)
        runner.cycle()
    with db.engine.connect() as connection:
        newest = connection.execute(
            text(
                "SELECT max(revision) FROM detection.detections"
                " WHERE project_id = :p AND detector_id = 'latency'"
            ),
            {"p": project},
        ).scalar_one()
    assert newest == 10


def test_the_sample_of_the_database_is_the_one_of_the_code(db: Database, project: str) -> None:
    db.traffic.add(project, START, TEN, 300)
    period = Period(
        project, "request", ("success",), START, START + TEN, "s", threshold(0.75), 5000
    )
    found = [row["event_id"] for row in db.store.numbers("latency", period).rows]
    with db.engine.connect() as connection:
        every = connection.execute(
            text(
                "SELECT event_id::text FROM request_observations"
                " WHERE project_id = :p AND event_type = 'request'"
            ),
            {"p": project},
        ).scalars()
        wanted = sorted((rank("s", e), e) for e in every if rank("s", e) < threshold(0.75))
    assert found == [e for _, e in wanted] and 150 < len(found) < 290
    few = db.store.numbers("latency", replace(period, cap=7))
    assert [row["event_id"] for row in few.rows] == found[:7]
    assert few.usable == 300


def test_the_edges_of_a_window(db: Database, project: str) -> None:
    """The start belongs to it and the end does not."""
    db.traffic.add(project, START, FIVE, 1)
    db.traffic.add(project, START + FIVE, FIVE, 1)
    period = Period(project, "request", ("success",), START, START + FIVE, "s", "g", 10)
    assert db.store.numbers("latency", period).events == 1
    found = db.store.events_per_window(project, "request", FIVE, START, START + TEN)
    assert found == {START: 1, START + FIVE: 1}


# ----- no capture, no read (6A-6)


def _spy(engine: Engine, seen: list[str]) -> Any:
    def note(_c: Any, _u: Any, statement: str, *_: Any) -> None:
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    return note


def test_without_capture_no_statement_touches_content(db: Database, project: str) -> None:
    db.traffic.baseline(db.store, project, START - TEN)
    db.traffic.add(project, START, TEN, 120)  # Content is there: it was captured earlier.
    seen: list[str] = []
    note = _spy(db.engine, seen)
    try:
        db.runner(project, NOW, capture=False).cycle()
        assert seen and not any("o.content" in s or "o.citations" in s for s in seen)
        assert states(db.engine, project, START)["quality"] == ("not_evaluable", "capture_off")
        seen.clear()
        db.runner(project, NOW).cycle()  # Switched on: the same window is judged now.
        assert any("o.content" in statement for statement in seen)
    finally:
        event.remove(db.engine, "before_cursor_execute", note)
    assert states(db.engine, project, START)["quality"] == ("ok", "no_shift")


def test_a_role_that_cannot_read_content_is_enough_without_capture(
    own: Scratch, project: str
) -> None:
    """PostgreSQL itself is the witness. With capture on, the quality detector alone fails."""
    own.upgrade()
    made = Database(own)
    made.traffic.baseline(made.store, project, START - TEN)
    made.traffic.add(project, START, TEN, 120)
    with made.owner.begin() as connection:
        columns = connection.execute(
            text(
                "SELECT string_agg(column_name, ', ') FROM information_schema.columns"
                " WHERE table_name = 'request_observations'"
                " AND column_name NOT IN ('content', 'citations')"
            )
        ).scalar_one()
        connection.execute(text(f'REVOKE SELECT ON request_observations FROM "{own.role}"'))
        connection.execute(
            text(f'GRANT SELECT ({columns}) ON request_observations TO "{own.role}"')
        )
    off, on = made.runner(project, NOW, capture=False), made.runner(project, NOW)
    off.cycle()
    assert metric(off, "driftwatch_detector_failures_total", detector="quality") == 0
    assert states(made.engine, project, START) == {
        "latency": ("ok", "no_shift"),
        "tokens-input": ("ok", "no_shift"),
        "tokens-output": ("ok", "no_shift"),
        "quality": ("not_evaluable", "capture_off"),
    }
    on.cycle()
    assert metric(on, "driftwatch_detector_failures_total", detector="quality") == 1
    assert metric(on, "driftwatch_detector_failures_total", detector="latency") == 0
    assert states(made.engine, project, START)["quality"] == ("not_evaluable", "capture_off")
    beat = made.reader.heartbeat()
    assert beat is not None and beat["failures"] == 1
    made.close()


# ----- alerts: one while the condition lasts (6A-7)


def _finding(db: Database, project: str, number: int, state: str, **changes: Any) -> Finding:
    """The window ``number`` of a series, without any observations."""
    known = db.store.baselines(project)
    end = START - timedelta(hours=2)
    baseline = known[0] if known else declare(db.store, project, end - timedelta(hours=1), end)
    at = START + number * FIVE
    given: dict[str, Any] = {
        "project": project,
        "detector_id": "latency",
        "detector_version": "1",
        "configuration_sha256": CONFIGS[0].sha256,
        "direction": "higher",
        "window_start": at,
        "window_end": at + FIVE,
        "revision": 1,
        "state": state,
        "reason": "test",
        "baseline": baseline,
        "input_sha256": "x",
        "evidence": {},
        "severity": "warning" if state == "detected" else None,
        "message": "text" if state == "detected" else None,
    }
    return Finding(**(given | changes))


def _record(db: Database, *findings: Finding) -> list[bool]:
    stored = [db.store.record(finding) for finding in findings]
    assert None not in stored
    return [one.new_alert for one in stored if one is not None]


def test_one_alert_while_the_condition_lasts(db: Database, project: str) -> None:
    course = ["detected", "detected", "insufficient_data", "detected", "not_evaluable", "detected"]
    assert _record(db, *(_finding(db, project, n, s) for n, s in enumerate(course))) == [
        True,
        False,
        False,  # A gap is no end,
        False,
        False,  # and neither is what cannot be evaluated.
        False,
    ]
    assert _record(db, _finding(db, project, 6, "ok"), _finding(db, project, 7, "detected")) == [
        False,
        True,
    ]
    assert count(db.engine, "alerts", project) == 2
    with db.engine.connect() as connection:
        without = connection.execute(
            text(
                "SELECT count(*) FROM detection.detections"
                " WHERE project_id = :p AND state = 'detected' AND alert_id IS NULL"
            ),
            {"p": project},
        ).scalar_one()
    assert without == 0


def test_the_order_of_evaluation_does_not_matter(db: Database, project: str) -> None:
    """A late window beside a known alert joins it, unless an ``ok`` lies between."""
    assert _record(db, _finding(db, project, 5, "detected")) == [True]
    assert _record(db, _finding(db, project, 4, "detected")) == [False]
    assert _record(db, _finding(db, project, 2, "ok")) == [False]
    assert _record(db, _finding(db, project, 1, "detected")) == [True]


def test_another_condition_gives_another_alert(db: Database, project: str) -> None:
    first = _finding(db, project, 0, "detected")
    db.store.register("latency", "2", "{}")
    others = [
        replace(first, detector_id="tokens-input"),
        replace(first, detector_version="2"),
        _finding(db, f"{project}-b", 0, "detected"),
    ]
    assert _record(db, first, *others) == [True] * 4
    newer = declare(db.store, project, START - timedelta(hours=9), START - timedelta(hours=8))
    assert _record(db, _finding(db, project, 1, "detected", baseline=newer)) == [True]


def test_the_fingerprint_names_the_condition_and_nothing_else(db: Database, project: str) -> None:
    first = _finding(db, project, 0, "detected")
    same = [
        replace(first, window_start=first.window_start + FIVE, window_end=first.window_end + FIVE),
        replace(first, severity="critical"),
        replace(first, evidence={"x": 1}, message="other", requests=["r"]),
        replace(first, revision=2),
    ]
    assert {finding.fingerprint for finding in same} == {first.fingerprint}
    other = [
        replace(first, project=f"{project}x"),
        replace(first, detector_id="latenc", detector_version="y1"),
        replace(first, detector_version="2"),
        replace(first, configuration_sha256="0" * 64),
        replace(first, direction="lower"),
        replace(first, window_end=first.window_end + FIVE),
        replace(first, baseline=replace(first.baseline, baseline_id=UUID(int=1))),  # type: ignore[type-var]
    ]
    assert len({first.fingerprint, *(finding.fingerprint for finding in other)}) == 8


def test_two_runners_at_once_make_one_alert(db: Database, project: str) -> None:
    db.traffic.baseline(db.store, project, START - TEN)
    db.traffic.add(project, START, TEN, 120, factor=2)
    runners = [db.runner(project, NOW) for _ in range(4)]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda runner: runner.cycle(), runners))
    assert count(db.engine, "alerts", project) == 3
    with db.engine.connect() as connection:
        most = connection.execute(
            text(
                "SELECT max(n) FROM (SELECT count(*) AS n FROM detection.detections"
                " WHERE project_id = :p GROUP BY detector_id, window_start) t"
            ),
            {"p": project},
        ).scalar_one()
    assert most == 1


def test_two_windows_stored_at_once_make_one_alert(
    db: Database, project: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No unique key stops this one: the second runner has to wait for the first (A6-D19)."""
    first, second = (_finding(db, project, number, "detected") for number in (0, 1))
    entered, release = threading.Event(), threading.Event()
    add = detection_store._add_detection

    def slowly(connection: Any, finding: Finding, *rest: Any) -> None:
        if finding.window_start == first.window_start:
            entered.set()
            release.wait(10)
        add(connection, finding, *rest)

    monkeypatch.setattr(detection_store, "_add_detection", slowly)
    with ThreadPoolExecutor(2) as pool:
        one = pool.submit(db.store.record, first)
        assert entered.wait(10)
        other = pool.submit(db.store.record, second)
        time.sleep(1)  # Without the lock the second one is stored now.
        waited = not other.done()
        release.set()
        stored = [one.result(), other.result()]
    assert waited
    assert [s is not None and s.new_alert for s in stored] == [True, False]
    assert count(db.engine, "alerts", project) == 1


def test_a_revision_is_stored_once(db: Database, project: str) -> None:
    finding = _finding(db, project, 0, "detected")
    assert db.store.record(finding) is not None
    assert db.store.record(finding) is None
    assert db.store.record(replace(finding, revision=3)) is None
    assert count(db.engine, "alerts", project) == 1


def test_an_alert_and_its_detection_come_together(
    db: Database, project: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: Any) -> None:
        raise RuntimeError("between the two")

    finding = _finding(db, project, 0, "detected")
    with monkeypatch.context() as patch, pytest.raises(RuntimeError):
        patch.setattr(detection_store, "_add_detection", fail)
        db.store.record(finding)
    assert count(db.engine, "alerts", project) == 0
    assert _record(db, finding) == [True]


@pytest.mark.parametrize(
    ("mode", "alerts"),
    [
        ("before-storing", 0),
        ("between-alert-and-detection", 0),
        ("after-storing", 1),
        ("before-heartbeat", 3),
    ],
)
def test_a_killed_runner_loses_and_doubles_nothing(own: Scratch, mode: str, alerts: int) -> None:
    own.upgrade()
    made = Database(own)
    made.traffic.baseline(made.store, "killed", START - TEN)
    made.traffic.add("killed", START, TEN, 120, factor=2)

    def run(how: str) -> int:
        kept = {"SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")}
        env = own.env()
        env.pop("DRIFTWATCH_DATABASE_OWNER_PASSWORD")
        env.pop("DRIFTWATCH_REDIS_PASSWORD", None)  # The runner needs none.
        done = subprocess.run(  # noqa: S603 - this interpreter, a file in this folder
            [sys.executable, str(Path(__file__).parent / "run_detector.py"), how, NOW.isoformat()],
            cwd=ROOT,
            env=kept | env,
            timeout=120,
            capture_output=True,
        )
        return done.returncode

    assert run(mode) == 137
    assert count(made.engine, "alerts", "killed") == alerts
    assert made.reader.heartbeat() is None  # So the runner counts as stale.
    assert run("normal") == 0
    assert run("normal") == 0
    assert count(made.engine, "alerts", "killed") == 3
    assert made.reader.heartbeat() is not None
    assert states(made.engine, "killed", START)["latency"] == ("detected", "shift")
    made.close()


# ----- integrity (AR-22) and isolation


def test_a_changed_alert_is_found(db: Database, project: str) -> None:
    """The owner of the database switches the triggers off and changes one thing at a time."""
    finding = _finding(db, project, 0, "detected", requests=["r-1"])
    _record(db, finding)
    alert = UUID(_all_alerts(db, project)[0]["alert_id"])

    def intact() -> bool:
        row = db.reader.alert(project, alert)
        return row is not None and verified_alert(row) is not None

    assert intact()
    changes = {
        "alerts": (
            "severity = 'critical'",
            "created_at = created_at + interval '1 second'",
            "window_end = window_end + interval '1 second'",
            "fingerprint = repeat('0', 64)",
            "content = replace(content, 'warning', 'critical'), content_sha256 ="
            " encode(sha256(convert_to(replace(content, 'warning', 'critical'), 'UTF8')), 'hex')",
        ),
        "evidence_references": ("value = 'r-2'", "type = 'trace'"),
    }
    for table, settings in changes.items():
        where = f"alert_id = '{alert}'"
        if table == "evidence_references":
            where += " AND type = 'request'"
        for change in settings:
            with db.owner.connect() as connection, connection.begin() as whole:
                connection.execute(
                    text(f"ALTER TABLE detection.{table} DISABLE TRIGGER {table}_immutable")
                )
                connection.execute(text(f"UPDATE detection.{table} SET {change} WHERE {where}"))
                row = (
                    connection.execute(detection_store._ALERT, {"project": project, "alert": alert})
                    .mappings()
                    .one()
                )
                assert verified_alert(dict(row)) is None, change
                whole.rollback()
    assert intact()


def test_a_changed_baseline_counts_as_none(db: Database, project: str) -> None:
    end = START - timedelta(hours=1)
    declare(db.store, project, end - FIVE, end)
    with db.owner.begin() as connection:
        connection.execute(
            text("ALTER TABLE detection.baselines DISABLE TRIGGER baselines_immutable")
        )
        connection.execute(
            text(
                "UPDATE detection.baselines SET starts_at = starts_at - interval '1 hour'"
                " WHERE project_id = :p"
            ),
            {"p": project},
        )
        connection.execute(
            text("ALTER TABLE detection.baselines ENABLE ALWAYS TRIGGER baselines_immutable")
        )
    assert db.store.baselines(project) == []


def test_alerts_of_another_project_do_not_exist(db: Database, project: str) -> None:
    other = f"{project}-other"
    _record(db, _finding(db, project, 0, "detected"), _finding(db, other, 0, "detected"))
    mine, theirs = (UUID(_all_alerts(db, p)[0]["alert_id"]) for p in (project, other))
    assert db.reader.alert(project, mine) is not None
    assert db.reader.alert(project, theirs) is None
    end = datetime.now(UTC) + timedelta(minutes=1)
    chosen = AlertFilter(end - timedelta(hours=1), end, 100)
    assert [row["alert_id"] for row in db.reader.alerts(project, chosen)] == [mine]
    assert db.reader.alerts(project, replace(chosen, after=theirs)) == []
    db.store.register("latency", "1", CONFIGS[0].content)
    shown = db.reader.detector_status(f"{project}-nobody")
    assert shown and all(row["detection_id"] is None for row in shown)


def test_the_list_goes_by_pages_and_filters(db: Database, project: str) -> None:
    findings = []
    for number in range(0, 10, 2):
        findings += [
            _finding(db, project, number, "detected"),
            _finding(db, project, number + 1, "ok"),
        ]
    findings[4] = replace(findings[4], severity="critical")
    _record(db, *findings, _finding(db, project, 0, "detected", detector_id="tokens-input"))
    end = datetime.now(UTC) + timedelta(minutes=1)
    chosen = AlertFilter(end - timedelta(hours=1), end, 100)
    every = [row["alert_id"] for row in db.reader.alerts(project, chosen)]
    assert len(every) == 6
    paged, after = [], None
    while True:
        rows = db.reader.alerts(project, replace(chosen, limit=2, after=after))
        paged += [row["alert_id"] for row in rows[:2]]
        if len(rows) <= 2:
            break
        after = paged[-1]
    assert paged == every
    assert len(db.reader.alerts(project, replace(chosen, severity="critical"))) == 1
    assert len(db.reader.alerts(project, replace(chosen, detector="tokens-input"))) == 1
    assert db.reader.alerts(project, replace(chosen, end=end - timedelta(minutes=30))) == []


def test_the_references_are_bounded(db: Database, project: str) -> None:
    many = [f"r-{n:03}-" + "x" * 120 for n in range(50)]
    versions = [("model_version", "\u0001" * 600 + str(n)) for n in range(30)]
    finding = _finding(
        db, project, 0, "detected", requests=many * 2, traces=many, versions=versions
    )
    _record(db, finding)
    found = [(r["type"], r["value"]) for r in _all_alerts(db, project)[0]["references"]]
    assert names(found, "request") == many[:20] and names(found, "trace") == many[:20]
    assert len(names(found, "model_version")) == 10 and len(found) == 51


def test_the_heartbeat_counts_the_cycles(own: Scratch) -> None:
    own.upgrade()
    made = Database(own)
    assert made.reader.heartbeat() is None
    made.store.beat(failures=2, projects=3, left_out=0)
    made.store.beat(failures=0, projects=3, left_out=1)
    beat = made.reader.heartbeat()
    assert beat is not None
    assert (beat["cycles"], beat["failures"], beat["projects_left_out"]) == (2, 0, 1)
    assert 0 <= beat["age_s"] < 30
    made.close()


def test_only_the_first_hundred_projects_are_watched_and_the_rest_is_counted(own: Scratch) -> None:
    own.upgrade()
    made = Database(own)
    hashes = {f"p{n:03}": "0" * 64 for n in range(101)}
    settings = Settings(project_token_hashes=hashes)
    runner = Runner(settings, made.store, CONFIGS[:1], now=lambda: NOW)
    runner.cycle()
    beat = made.reader.heartbeat()
    assert beat is not None and beat["projects_left_out"] == 1
    assert count(made.engine, "detections", "p099") == 12
    assert count(made.engine, "detections", "p100") == 0
    made.close()


def test_the_plain_engine_of_the_application_is_not_the_one_of_the_runner(db: Database) -> None:
    """Every other service keeps the check of Phase 6; the runner has one more."""
    plain = make_engine(db.settings)
    with plain.connect() as connection:
        assert connection.execute(text("SHOW statement_timeout")).scalar_one() == "0"
    with db.engine.connect() as connection:
        assert connection.execute(text("SHOW statement_timeout")).scalar_one() == "10s"
    plain.dispose()
