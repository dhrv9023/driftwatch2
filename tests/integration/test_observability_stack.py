"""Prometheus and Grafana as Compose starts them (gates P4-1, P4-6, P4-8; ADR-0020 D21 to D23)."""

import json
import re
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest
from proof import event
from stack import Stack

pytestmark = pytest.mark.integration

ROOT = Path(__file__).parents[2]
STREAM = "driftwatch:v1:events"
SERVICES = ("redis", "postgres", "migrate", "api", "worker", "prometheus", "grafana")


@pytest.fixture(scope="module")
def observed() -> Iterator[Stack]:
    with Stack(services=SERVICES) as stack:
        yield stack


def _prometheus(stack: Stack, path: str, **params: str) -> httpx.Response:
    return httpx.get(f"http://127.0.0.1:{stack.prometheus_port}{path}", params=params, timeout=10)


def _grafana(stack: Stack, method: str, path: str, **body: object) -> httpx.Response:
    url = f"http://127.0.0.1:{stack.grafana_port}{path}"
    return httpx.request(method, url, json=body or None, timeout=10)


def test_prometheus_reads_the_api_and_the_worker(observed: Stack) -> None:
    deadline = time.monotonic() + 45
    health: dict[str, str] = {}
    while time.monotonic() < deadline and set(health.values()) != {"up"}:
        targets = _prometheus(observed, "/api/v1/targets").json()["data"]["activeTargets"]
        health = {target["labels"]["job"]: target["health"] for target in targets}
        time.sleep(1)
    assert health == {"api": "up", "worker": "up"}


def test_prometheus_has_no_admin_or_lifecycle_api(observed: Stack) -> None:
    base = f"http://127.0.0.1:{observed.prometheus_port}"
    delete = "/api/v1/admin/tsdb/delete_series?match[]=up"
    assert httpx.post(base + delete, timeout=10).json()["errorType"] == "unavailable"
    assert httpx.post(base + "/-/reload", timeout=10).status_code == 403
    assert httpx.post(base + "/-/quit", timeout=10).status_code == 403


def test_grafana_reads_prometheus_without_a_login(observed: Stack) -> None:
    source = _grafana(observed, "GET", "/api/datasources/uid/prometheus/health")
    answer = _grafana(
        observed, "GET", "/api/datasources/proxy/uid/prometheus/api/v1/query?query=vector(1)"
    )
    assert source.status_code == 200, source.text
    assert answer.json()["data"]["result"][0]["value"][1] == "1"


def test_grafana_is_read_only_and_has_no_account(observed: Stack) -> None:
    dashboard = {"dashboard": {"title": "x", "panels": []}, "overwrite": True}
    assert _grafana(observed, "POST", "/api/dashboards/db", **dashboard).status_code == 403
    assert _grafana(observed, "POST", "/api/datasources", name="x").status_code == 403
    assert _grafana(observed, "GET", "/api/admin/settings").status_code == 403
    # No account exists: the usual first password opens nothing, by form or by header.
    credentials = {"user": "admin", "password": "admin"}
    login = _grafana(observed, "POST", "/login", **credentials)
    assert login.is_client_error and not login.cookies, login.text
    url = f"http://127.0.0.1:{observed.grafana_port}/api/admin/stats"
    basic = httpx.get(url, auth=("admin", "admin"), timeout=10)
    assert basic.status_code in {401, 403}


def test_every_port_is_loopback_only(observed: Stack) -> None:
    published = [
        port
        for line in observed.compose("ps", "--format", "json").splitlines()
        for port in json.loads(line)["Publishers"]
        if port["PublishedPort"]
    ]
    assert len(published) >= 6
    assert {port["URL"] for port in published} == {"127.0.0.1"}


def _until(check: Callable[[], bool], what: str, timeout: float) -> float:
    began = time.monotonic()
    while not check():
        assert time.monotonic() - began < timeout, what
        time.sleep(1)
    return time.monotonic() - began


def _value(stack: Stack, query: str) -> float | None:
    result = _prometheus(stack, "/api/v1/query", query=query).json()["data"]["result"]
    return float(result[0]["value"][1]) if result else None


def test_the_alert_rules_pass_their_own_tests(observed: Stack) -> None:
    for name in ("prometheus-rules.yaml", "prometheus-rules.test.yaml"):
        observed.compose("cp", f"infra/{name}", f"prometheus:/tmp/{name}")
    test = ("promtool", "test", "rules", "/tmp/prometheus-rules.test.yaml")  # noqa: S108 - in the container
    observed.compose("exec", "-T", "prometheus", *test)  # Raises if a test fails.
    loaded = _prometheus(observed, "/api/v1/rules").json()["data"]["groups"][0]["rules"]
    assert len(loaded) == 10
    assert {rule["health"] for rule in loaded} <= {"ok", "unknown"}


def test_a_workload_changes_the_figures(observed: Stack) -> None:
    """P4-1: events sent to the API appear in Prometheus and in the panel's own query."""
    query = 'sum(driftwatch_workload_events_total{event_type="request"})'
    _until(lambda: _value(observed, query) is not None, "the first scrape", 45)
    before = _value(observed, query)
    assert before is not None
    body = "\n".join(event(event_type="request") for _ in range(30)).encode()
    headers = {"Authorization": f"Bearer {observed.token}"}
    answer = httpx.post(
        observed.api + "/v1/events/batch", content=body, headers=headers, timeout=10
    )
    assert answer.json()["accepted"] == 30
    _until(lambda: _value(observed, query) == before + 30, "30 more events", 45)
    assert _value(observed, "driftwatch_stream_entries") is not None


def test_a_real_backlog_is_visible(observed: Stack) -> None:
    """P4-6: with the worker stopped, the gauges equal what Redis itself says."""
    observed.compose("stop", "worker")
    try:
        body = "\n".join(event() for _ in range(40)).encode()
        headers = {"Authorization": f"Bearer {observed.token}"}
        url = observed.api + "/v1/events/batch"
        assert httpx.post(url, content=body, headers=headers, timeout=10).status_code == 202
        poison = ("v", "1", "event_id", "x", "received_at", "2026-12-25T10:00:00Z", "event", "{}")
        observed.redis_cli("XADD", STREAM, "*", *poison)
        observed.redis_cli("HINCRBY", "driftwatch:v1:stats", "accepted", "1")
        assert observed.redis_cli("XLEN", STREAM) == "41"
        for name in ("driftwatch_stream_entries", "driftwatch_stream_undelivered_entries"):
            _until(lambda name=name: _value(observed, name) == 41, name, 45)  # type: ignore[misc]
        age = "driftwatch_stream_oldest_entry_age_seconds"
        _until(lambda: (_value(observed, age) or 0) > 20, "the age grows", 60)
    finally:
        observed.compose("start", "worker")
    _until(lambda: _value(observed, "driftwatch_stream_entries") == 0, "the drain", 60)
    _until(lambda: _value(observed, "driftwatch_dead_letter_entries") == 1, "the dead letter", 45)
    assert observed.redis_cli("XLEN", STREAM + ":dead") == "1"
    assert _value(observed, age) == 0


def test_every_panel_of_every_dashboard_can_be_drawn(observed: Stack) -> None:
    """Through Grafana, as an anonymous viewer. An empty result is allowed, an error is not."""
    files = sorted((ROOT / "infra" / "grafana" / "dashboards").glob("*.json"))
    found = {item["uid"] for item in _grafana(observed, "GET", "/api/search?type=dash-db").json()}
    assert found == {path.stem for path in files}
    asked = 0
    for path in files:
        shown = _grafana(observed, "GET", f"/api/dashboards/uid/{path.stem}").json()
        assert shown["meta"]["canSave"] is False
        for panel in shown["dashboard"]["panels"]:
            queries = [
                {**target, "intervalMs": 10_000, "maxDataPoints": 100}
                for target in panel["targets"]
            ]
            body: dict[str, object] = {"queries": queries, "from": "now-30m", "to": "now"}
            answer = _grafana(observed, "POST", "/api/ds/query", **body)
            assert answer.status_code == 200, (panel["title"], answer.text[:500])
            for result in answer.json()["results"].values():
                assert "error" not in result, (panel["title"], result)
                asked += 1
    assert asked > 60


def test_real_alerts_fire_and_clear(observed: Stack) -> None:
    """P4-6: the worker and PostgreSQL stop for real, and come back."""

    def firing() -> set[str]:
        alerts = _prometheus(observed, "/api/v1/alerts").json()["data"]["alerts"]
        return {item["labels"]["alertname"] for item in alerts if item["state"] == "firing"}

    expected = {"WorkerDown", "DependencyDown"}
    _until(lambda: not firing() & expected, "quiet before the test", 60)
    observed.compose("stop", "worker", "postgres")
    try:
        fired = _until(lambda: expected <= firing(), "both alerts fire", 120)
        assert fired >= 45  # Not at the first failed scrape: the rule waits for a minute.
        assert "ApiDown" not in firing()
    finally:
        observed.compose("start", "postgres")
        observed.compose("start", "worker")
    _until(lambda: not firing() & expected, "both alerts clear", 90)


def test_no_service_leaves_an_unnamed_volume() -> None:
    """A volume that an image declares and Compose does not name outlives ``down`` (audit F11)."""
    with Stack(services=(*SERVICES, "otel-collector", "jaeger")) as stack:
        lines = stack.compose("ps", "--all", "--no-trunc", "--format", "json").splitlines()
        mounts = {item["Service"]: item["Mounts"].split(",") for item in map(json.loads, lines)}
    assert {"jaeger", "postgres", "prometheus"} <= mounts.keys()
    unnamed = {
        service
        for service, names in mounts.items()
        if any(re.fullmatch(r"[0-9a-f]{64}", name) for name in names)
    }
    assert unnamed == set()
