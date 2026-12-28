"""The alert endpoints without a database (gates 6A-8 and 6A-10; ADR-0023 D23, D24)."""

import asyncio
import json
import math
import secrets
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
import psycopg
import psycopg.errors
import pytest
import sqlalchemy.exc
from accept_support import BASE, TOKEN, Client, FakeQueue, make_settings, run
from driftwatch_api import alert_routes
from driftwatch_api.heartbeat import HeartbeatMonitor
from driftwatch_detection.config import load_current
from driftwatch_ingest.detection_store import (
    ALERT_COLUMNS,
    DETECTION_COLUMNS,
    AlertFilter,
    DetectionReader,
    canonical,
    sha256,
    stamp,
)
from driftwatch_ingest.queries import Row
from prometheus_client import CollectorRegistry
from structlog.testing import capture_logs

PROJECT = BASE["project_id"]
ID = "00000000-0000-4000-8000-0000000000aa"
PATHS = ("/v1/alerts", f"/v1/alerts/{ID}", "/v1/detectors")
T0 = datetime(2026, 1, 1, 12, tzinfo=UTC)
CONFIGS = {config.detector_id: config for config in load_current()}


def row_of(record: dict[str, Any], columns: tuple[str, ...], values: dict[str, Any]) -> Row:
    content = canonical(record)
    return {name: values[name] for name in columns} | {
        "content": content,
        "content_sha256": sha256(content),
    }


def alert_row(**changes: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "alert_id": uuid4(),
        "project_id": PROJECT,
        "detector_id": "latency",
        "detector_version": "1",
        "baseline_id": UUID(int=1),
        "detection_id": UUID(int=2),
        "fingerprint": "f" * 64,
        "severity": "warning",
        "window_start": T0,
        "window_end": T0 + timedelta(minutes=5),
        "created_at": T0 + timedelta(minutes=6),
    } | changes
    references = [{"type": "request", "value": "r-1"}]
    record = _shown(values) | {"message": "Latency", "references": references}
    return dict(row_of(record, ALERT_COLUMNS, values)) | {"stored_references": references}


def _shown(values: dict[str, Any]) -> dict[str, Any]:
    return {
        name: stamp(value)
        if isinstance(value, datetime)
        else str(value)
        if isinstance(value, UUID)
        else value
        for name, value in values.items()
    }


def status_row(detector: str = "latency", *, age: timedelta, **changes: Any) -> dict[str, Any]:
    """The newest detection of one detector, whose window ended ``age`` ago."""
    config = CONFIGS[detector]
    values: dict[str, Any] = {
        "detection_id": UUID(int=3),
        "project_id": PROJECT,
        "detector_id": detector,
        "detector_version": "1",
        "window_start": T0 - age - config.length,
        "window_end": T0 - age,
        "revision": 1,
        "state": "ok",
        "reason": "no_shift",
        "baseline_id": UUID(int=1),
        "alert_id": None,
        "input_sha256": "0" * 64,
        "created_at": T0,
    } | changes
    record = _shown(values) | {"evidence": {"window": {"events": 60}}}
    return dict(row_of(record, DETECTION_COLUMNS, values)) | {
        "known_id": detector,
        "known_version": "1",
        "configuration": config.content,
        "last_detected": None,
        "now": T0,
    }


class FakeAlerts(DetectionReader):
    def __init__(self, rows: list[dict[str, Any]] | None = None) -> None:
        self.rows = rows or []
        self.beat: Row | None = None
        self.error: Exception | None = None
        self.calls: list[tuple[Any, ...]] = []

    def _answer(self, *call: Any) -> list[dict[str, Any]]:
        self.calls.append(call)
        if self.error is not None:
            raise self.error
        return self.rows

    def alerts(self, project: str, chosen: AlertFilter) -> Any:
        return self._answer(project, chosen)

    def alert(self, project: str, alert: UUID) -> Any:
        rows = self._answer(project, alert)
        return rows[0] if rows else None

    def detector_status(self, project: str) -> Any:
        return self._answer(project)

    def heartbeat(self) -> Row | None:
        return self.beat


Ask = Callable[..., httpx.Response]


@pytest.fixture
def ask(monkeypatch: pytest.MonkeyPatch) -> Ask:
    def _ask(
        reader: Any, path: str, *, token: str | None = TOKEN, method: str = "GET", **env: str
    ) -> httpx.Response:
        settings = make_settings(monkeypatch, **env)

        async def go() -> httpx.Response:
            async with Client(settings, FakeQueue(), reader=reader) as client:
                return await client.send(method, path, token=token)

        return run(go)

    return _ask


# ----- who may ask


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("token", [None, "wrong", "", TOKEN + "x"])
def test_without_a_valid_token_no_alert_is_read(ask: Ask, path: str, token: str | None) -> None:
    reader = FakeAlerts([alert_row()])
    answer = ask(reader, path, token=token)
    assert (answer.status_code, answer.json()["error"]) == (401, "unauthorized")
    assert reader.calls == []


@pytest.mark.parametrize("path", PATHS)
def test_alerts_are_those_of_the_project_of_the_token(ask: Ask, path: str) -> None:
    reader = FakeAlerts()
    ask(reader, path)
    assert [call[0] for call in reader.calls] == [PROJECT]
    named = ask(reader, f"{path}?project_id=another")
    assert (named.status_code, named.json()["errors"][0]["code"]) == (422, "unknown_field")
    assert len(reader.calls) == 1


@pytest.mark.parametrize("path", PATHS)
def test_without_authentication_alerts_need_a_project(ask: Ask, path: str) -> None:
    reader = FakeAlerts()
    missing = ask(reader, path, token=None, auth_mode="disabled")
    assert missing.json()["errors"][0]["code"] == "missing_field"
    bad = ask(reader, f"{path}?project_id=a%20b", token=None, auth_mode="disabled")
    assert bad.json()["errors"][0]["path"] == "/project_id"
    assert reader.calls == []
    ask(reader, f"{path}?project_id=mine", token=None, auth_mode="disabled")
    assert reader.calls[0][0] == "mine"


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_alerts_are_read_only(ask: Ask, path: str, method: str) -> None:
    reader = FakeAlerts([alert_row()])
    assert ask(reader, path, method=method).status_code == 405
    assert reader.calls == []


def test_a_reader_without_alerts_has_no_alert_endpoints(ask: Ask) -> None:
    from test_query_api import FakeReader

    assert ask(FakeReader(), "/v1/alerts").status_code == 404


# ----- hostile parameters


@pytest.mark.parametrize(
    ("path", "query", "where"),
    [
        ("/v1/alerts", "limit=0", "/limit"),
        ("/v1/alerts", "limit=101", "/limit"),
        ("/v1/alerts", "limit=-1", "/limit"),
        ("/v1/alerts", "limit=1.5", "/limit"),
        ("/v1/alerts", "limit=", "/limit"),
        ("/v1/alerts", "limit=%2B5", "/limit"),
        ("/v1/alerts", "limit=%D9%A5", "/limit"),  # An Arabic digit.
        ("/v1/alerts", "limit=" + "9" * 200, "/limit"),
        ("/v1/alerts", "severity=high", "/severity"),
        ("/v1/alerts", "severity=Warning", "/severity"),
        ("/v1/alerts", "detector=a%00b", "/detector"),
        ("/v1/alerts", "detector=%27%20OR%201%3D1", "/detector"),
        ("/v1/alerts", "detector=", "/detector"),
        ("/v1/alerts", "after=1", "/after"),
        ("/v1/alerts", "after=" + ID + "x", "/after"),
        ("/v1/alerts", "from=yesterday", "/from"),
        ("/v1/alerts", "to=0001-01-01T00:00:00Z", "/to"),
        ("/v1/alerts/1", "", "/alert_id"),
        ("/v1/alerts/%00", "", "/alert_id"),
        ("/v1/alerts/" + "a" * 500, "", "/alert_id"),
    ],
)
def test_a_bad_alert_parameter_is_refused(ask: Ask, path: str, query: str, where: str) -> None:
    reader = FakeAlerts([alert_row()])
    answer = ask(reader, f"{path}?{query}" if query else path)
    assert answer.status_code == 422
    item = answer.json()["errors"][0]
    assert (item["code"], item["path"]) == ("invalid_value", where)
    assert reader.calls == []


@pytest.mark.parametrize(
    "query", ["limit=1&limit=2", "canary=1", "Limit=1", "limit=1&x", "%6Cimit%20=1"]
)
@pytest.mark.parametrize("path", PATHS)
def test_an_unknown_or_double_alert_parameter_is_refused(ask: Ask, path: str, query: str) -> None:
    reader = FakeAlerts()
    answer = ask(reader, f"{path}?{query}")
    assert answer.status_code == 422 and "canary" not in answer.text
    assert reader.calls == []


# ----- answers


def test_the_default_list_covers_the_longest_window(monkeypatch: pytest.MonkeyPatch) -> None:
    chosen = alert_routes.alert_filter({}, T0)
    assert (chosen.start, chosen.end) == (T0 - timedelta(days=31), T0)
    assert (chosen.limit, chosen.detector, chosen.severity, chosen.after) == (50, None, None, None)
    given = {"from": "2026-01-01T10:00:00Z", "to": "2026-01-01T11:00:00Z", "limit": "100"}
    given |= {"detector": "quality", "severity": "critical", "after": ID}
    chosen = alert_routes.alert_filter(given, T0)
    assert chosen.end - chosen.start == timedelta(hours=1)
    assert (chosen.limit, chosen.detector, chosen.severity) == (100, "quality", "critical")
    assert chosen.after == UUID(ID)


def test_a_list_of_alerts(ask: Ask) -> None:
    rows = [alert_row() for _ in range(3)]
    answer = ask(FakeAlerts(rows), "/v1/alerts?limit=2").json()
    assert (answer["api_version"], answer["project_id"]) == ("1", PROJECT)
    assert [a["alert_id"] for a in answer["alerts"]] == [str(r["alert_id"]) for r in rows[:2]]
    assert answer["next"] == str(rows[1]["alert_id"])
    first = answer["alerts"][0]
    assert first["integrity"] == "verified"
    assert first["references"] == [{"type": "request", "value": "r-1"}]
    whole = ask(FakeAlerts(rows), "/v1/alerts?limit=3").json()
    assert len(whole["alerts"]) == 3 and whole["next"] is None
    empty = ask(FakeAlerts(), "/v1/alerts")
    assert (empty.status_code, empty.json()["alerts"]) == (200, [])


def test_one_alert_or_not_found(ask: Ask) -> None:
    row = alert_row()
    answer = ask(FakeAlerts([row]), f"/v1/alerts/{row['alert_id']}").json()
    assert answer["alert"]["alert_id"] == str(row["alert_id"])
    missing = ask(FakeAlerts(), f"/v1/alerts/{ID}")
    assert (missing.status_code, missing.json()["error"]) == (404, "not_found")


@pytest.mark.parametrize(
    "change",
    [
        {"severity": "critical"},
        {"created_at": T0},
        {"content_sha256": "0" * 64},
        {"content": "{}"},
        {"content": "[]", "content_sha256": sha256("[]")},
        {"content": "no json", "content_sha256": sha256("no json")},
        {"stored_references": []},
        {"stored_references": [{"type": "trace", "value": "r-1"}]},
    ],
)
def test_a_changed_alert_is_named_and_not_shown(ask: Ask, change: dict[str, Any]) -> None:
    row = alert_row() | change
    for path in (f"/v1/alerts/{row['alert_id']}", "/v1/alerts"):
        answer = ask(FakeAlerts([row]), path).json()
        found = answer["alert"] if "alert" in answer else answer["alerts"][0]
        assert found == {"alert_id": str(row["alert_id"]), "integrity": "failed"}


# ----- staleness (6A-10)


@pytest.mark.parametrize(
    ("beat", "stale"),
    [(None, True), (0.0, False), (120.0, False), (120.1, True), (9e9, True)],
)
def test_a_silent_runner_is_stale(ask: Ask, beat: float | None, stale: bool) -> None:
    reader = FakeAlerts()
    if beat is not None:
        reader.beat = {"beat_at": T0, "age_s": beat, "failures": 1, "projects_left_out": 0}
    runner = ask(reader, "/v1/detectors").json()["runner"]
    assert runner["stale"] is stale
    assert (runner["age_s"] is None) is (beat is None)


@pytest.mark.parametrize("detector", sorted(CONFIGS))
def test_a_detector_is_stale_after_two_steps(ask: Ask, detector: str) -> None:
    config = CONFIGS[detector]
    limit = timedelta(seconds=2 * config.window.step_s + 60 + 120)
    for age, stale in ((limit, False), (limit + timedelta(seconds=1), True)):
        found = ask(FakeAlerts([status_row(detector, age=age)]), "/v1/detectors").json()
        shown = found["detectors"][0]
        assert (shown["stale"], shown["state"], shown["integrity"]) == (stale, "ok", "verified")


def test_a_detector_without_a_detection_or_with_a_changed_one_is_stale(ask: Ask) -> None:
    never = status_row(age=timedelta(0)) | {"detection_id": None}
    changed = status_row(age=timedelta(0)) | {"state": "detected"}
    found = ask(FakeAlerts([never, changed]), "/v1/detectors").json()["detectors"]
    assert (found[0]["stale"], found[0]["state"]) == (True, None)
    assert (found[1]["stale"], found[1]["integrity"]) == (True, "failed")
    assert "state" not in found[1]


# ----- when there is no answer


def _wrapped(error: Exception) -> Exception:
    return sqlalchemy.exc.OperationalError("SELECT 1", {}, error)


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize(
    ("error", "name"),
    [
        (_wrapped(psycopg.OperationalError("connection refused")), "database_unavailable"),
        (_wrapped(psycopg.errors.AdminShutdown()), "database_unavailable"),
        (psycopg.errors.ConnectionTimeout(), "database_unavailable"),
        (_wrapped(psycopg.errors.QueryCanceled()), "query_timeout"),
        (sqlalchemy.exc.TimeoutError(), "query_busy"),
    ],
)
def test_a_database_that_is_down_is_not_an_empty_list(
    ask: Ask, path: str, error: Exception, name: str
) -> None:
    reader = FakeAlerts()
    reader.error = error
    answer = ask(reader, path)
    assert (answer.status_code, answer.json()["error"]) == (503, name)
    assert answer.headers["retry-after"] == "1"
    assert answer.headers["cache-control"] == "no-store"


def test_a_defect_of_the_alerts_is_a_500_without_details(ask: Ask) -> None:
    canary = "canary" + secrets.token_hex(8)
    reader = FakeAlerts()
    reader.error = sqlalchemy.exc.ProgrammingError(canary, {}, psycopg.errors.UndefinedTable())
    with capture_logs() as logs:
        answer = ask(reader, "/v1/alerts")
    assert (answer.status_code, answer.json()) == (500, {"error": "internal"})
    assert canary not in answer.text + json.dumps(logs)


def test_the_alerts_have_a_rate_budget_of_their_own(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("driftwatch_api.alert_routes.time.time", lambda: 1000.0)
    reader = FakeAlerts()

    async def go() -> list[int]:
        settings = make_settings(monkeypatch, query_rate_limit_per_second="2")
        async with Client(settings, FakeQueue(), reader=reader) as client:
            paths = ("/v1/alerts", "/v1/detectors", f"/v1/alerts/{ID}")
            return [(await client.get(path, token=TOKEN)).status_code for path in paths]

    assert run(go) == [200, 200, 429]
    assert len(reader.calls) == 2


def test_logs_and_metrics_hold_no_id_of_an_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> str:
        async with Client(make_settings(monkeypatch), FakeQueue(), reader=FakeAlerts()) as client:
            await client.get(f"/v1/alerts/{ID}", token=TOKEN)
            await client.get("/v1/alerts?detector=canary-1", token=TOKEN)
            return (await client.get("/metrics")).text

    with capture_logs() as logs:
        text = run(go)
    assert ID not in text + json.dumps(logs) and "canary-1" not in text + json.dumps(logs)
    assert 'endpoint="other",status_class="4xx"} 1.0' in text


# ----- the heartbeat as a metric

AGE = "driftwatch_detector_heartbeat_age_seconds"


def test_the_metric_is_there_and_nan_without_a_heartbeat(monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> tuple[str, str]:
        texts = []
        for beat in (None, {"age_s": 130.5}):
            made = Client(make_settings(monkeypatch), FakeQueue(), heartbeat=lambda beat=beat: beat)
            async with made as client:
                await asyncio.sleep(0.2)
                texts.append((await client.get("/metrics")).text)
        return texts[0], texts[1]

    none, old = run(go)
    assert f"{AGE} NaN" in none and f"{AGE} 130.5" in old


def test_a_heartbeat_that_cannot_be_read_is_nan_and_not_the_last_value() -> None:
    answers: list[Any] = [{"age_s": 1.0}, OSError("x"), OSError("x"), {"age_s": 2.0}, None]
    registry = CollectorRegistry()

    def read() -> Any:
        found = answers.pop(0)
        if isinstance(found, Exception):
            raise found
        return found

    async def go() -> list[float]:
        monitor = HeartbeatMonitor(registry, read)
        seen = []
        for _ in range(5):
            await monitor.refresh()
            value = registry.get_sample_value(AGE)
            assert value is not None
            seen.append(value)
        await monitor.stop()
        return seen

    with capture_logs() as logs:
        seen = run(go)
    assert (seen[0], seen[3]) == (1.0, 2.0)
    assert all(math.isnan(seen[n]) for n in (1, 2, 4))
    assert [line["event"] for line in logs] == ["monitor_failed", "monitor_recovered"]


def test_a_hanging_read_is_nan_and_starts_no_second_one() -> None:
    registry, release, calls = CollectorRegistry(), threading.Event(), []

    def read() -> Any:
        calls.append(1)
        release.wait(10)
        return {"age_s": 3.0}

    async def go() -> None:
        monitor = HeartbeatMonitor(registry, read, timeout=0.05)
        await monitor.refresh()
        await monitor.refresh()
        assert math.isnan(registry.get_sample_value(AGE) or 0.0)
        assert len(calls) == 1
        release.set()
        await asyncio.sleep(0.1)
        await monitor.refresh()
        assert registry.get_sample_value(AGE) == 3.0
        await monitor.stop()

    run(go)
