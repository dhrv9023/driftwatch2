"""Metrics: bounded label sets and no submitted value in any label (ADR-0018 D18, D29)."""

import json
import secrets

import pytest
from accept_support import Client, FakeQueue, event, make_settings, run
from driftwatch_core.errors import ErrorCode, error_registry
from driftwatch_ingest.metrics import (
    API_CODES,
    DEAD_LETTER_REASONS,
    ENDPOINTS,
    FAILURE_CLASSES,
    STATUS_CLASSES,
    WORKER_RESULTS,
    ApiMetrics,
    WorkerMetrics,
)
from prometheus_client import CollectorRegistry

# Planned maximum number of series per metric family (PLAN D18). A histogram's series are its
# 11 buckets plus +Inf, _count and _sum, per label value; _created series are counted apart.
API_MAX = {
    "driftwatch_api_requests": 15,
    "driftwatch_api_request_duration_seconds": 5 * 14,
    "driftwatch_events": 2,
    "driftwatch_events_rejected": 15,
    "driftwatch_queue_depth": 1,
    "driftwatch_backpressure_active": 1,
    "driftwatch_dependency_up": 2,
}
WORKER_MAX = {
    "driftwatch_worker_entries": 4,
    "driftwatch_worker_dead_letter": 11,
    "driftwatch_worker_failures": 2,
    "driftwatch_worker_pending_entries": 1,
    "driftwatch_worker_oldest_pending_age_seconds": 1,
    "driftwatch_worker_batch_duration_seconds": 14,
}


def _series(registry: CollectorRegistry) -> dict[str, list[dict[str, str]]]:
    found: dict[str, list[dict[str, str]]] = {}
    for family in registry.collect():
        samples = [s.labels for s in family.samples if not s.name.endswith("_created")]
        found[family.name] = samples
    return found


def test_the_fixed_label_lists_have_the_planned_sizes() -> None:
    assert len(ENDPOINTS) == 5
    assert len(STATUS_CLASSES) == 3
    assert len(API_CODES) == 15
    assert set(API_CODES) == {c.value for c, e in error_registry().items() if e.surface == "api"}
    assert len(DEAD_LETTER_REASONS) == 11
    assert set(DEAD_LETTER_REASONS) <= {c.value for c in ErrorCode}
    assert (len(WORKER_RESULTS), len(FAILURE_CLASSES)) == (4, 2)


def test_every_api_label_value_at_once_stays_within_the_maximum() -> None:
    metrics = ApiMetrics()
    for endpoint in ENDPOINTS:
        for status in STATUS_CLASSES:
            metrics.requests.labels(endpoint=endpoint, status_class=status).inc()
        metrics.duration.labels(endpoint=endpoint).observe(0.1)
    for outcome in ("queued", "rejected"):
        metrics.events.labels(outcome=outcome).inc()
    for code in ErrorCode:
        metrics.rejected_code(code)  # Dead-letter codes are ignored here.
    for dependency in ("redis", "postgres"):
        metrics.dependency_up.labels(dependency=dependency).set(1)
    metrics.queue_depth.set(3)
    metrics.backpressure.set(0)
    series = _series(metrics.registry)
    for name, limit in API_MAX.items():
        assert 0 < len(series[name]) <= limit, name
    assert set(series) == set(API_MAX)


def test_every_worker_label_value_at_once_stays_within_the_maximum() -> None:
    metrics = WorkerMetrics()
    for result in WORKER_RESULTS:
        metrics.entries.labels(result=result).inc()
    for reason in (*DEAD_LETTER_REASONS, "not-a-registry-code"):
        metrics.dead_lettered(reason)
    for kind in FAILURE_CLASSES:
        metrics.failures.labels(**{"class": kind}).inc()
    metrics.pending.set(1)
    metrics.oldest_pending_age.set(1)
    metrics.batch_duration.observe(0.1)
    series = _series(metrics.registry)
    for name, limit in WORKER_MAX.items():
        assert 0 < len(series[name]) <= limit, name
    assert set(series) == set(WORKER_MAX)


def test_no_submitted_value_reaches_a_metric(monkeypatch: pytest.MonkeyPatch) -> None:
    canary = "canary" + secrets.token_hex(8)
    queue = FakeQueue()

    async def go() -> str:
        async with Client(make_settings(monkeypatch), queue) as client:
            await client.post("/v1/events", json.dumps(event(request_id=canary)).encode())
            await client.post("/v1/events", json.dumps(event(status=canary)).encode())
            await client.post("/v1/" + canary, b"{}")
            await client.post("/v1/events", b"{", token=canary)
            return (await client.get("/metrics")).text

    text = run(go)
    assert canary not in text
    assert 'driftwatch_events_total{outcome="queued"} 1.0' in text
    assert 'driftwatch_api_requests_total{endpoint="other",status_class="4xx"} 1.0' in text
