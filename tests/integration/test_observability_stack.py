"""Prometheus and Grafana as Compose starts them (gate P4-6; ADR-0020 D21 to D23)."""

import json
import time
from collections.abc import Iterator

import httpx
import pytest
from stack import Stack

pytestmark = pytest.mark.integration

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
