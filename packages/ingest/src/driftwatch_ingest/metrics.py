"""Prometheus metrics with bounded labels (ADR-0018 D18).

No label ever holds an event_id, project_id, request_id, model name or any submitted value; each
label takes values from a fixed list, so the number of series has a known maximum (tested).
"""

from typing import Final

from driftwatch_core.errors import ErrorCode, error_registry
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

ENDPOINTS: Final = ("/v1/events", "/v1/events/batch", "/livez", "/readyz", "other")
STATUS_CLASSES: Final = ("2xx", "4xx", "5xx")
API_CODES: Final = tuple(c.value for c, e in error_registry().items() if e.surface == "api")
DEAD_LETTER_REASONS: Final = (
    "persistence_constraint_violation",
    "retries_exhausted",
    "malformed_json",
    "unsupported_schema_version",
    "missing_field",
    "invalid_type",
    "invalid_value",
    "unknown_field",
    "conditional_field_violation",
    "attributes_limit_exceeded",
    "content_capture_disabled",
)
WORKER_RESULTS: Final = ("persisted", "duplicate", "dead_lettered", "retried")
FAILURE_CLASSES: Final = ("transient", "message_specific")
DURATION_BUCKETS: Final = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)


def endpoint_label(path: str) -> str:
    return path if path in ENDPOINTS else "other"


def status_class(status: int) -> str:
    return "2xx" if status < 300 else "4xx" if status < 500 else "5xx"


class ApiMetrics:
    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        r = self.registry
        self.requests = Counter(
            "driftwatch_api_requests_total",
            "API requests",
            ["endpoint", "status_class"],
            registry=r,
        )
        self.duration = Histogram(
            "driftwatch_api_request_duration_seconds",
            "API request duration",
            ["endpoint"],
            buckets=DURATION_BUCKETS,
            registry=r,
        )
        self.events = Counter(
            "driftwatch_events_total", "Events by outcome at the API", ["outcome"], registry=r
        )
        self.rejected = Counter(
            "driftwatch_events_rejected_total", "Rejections by registry code", ["code"], registry=r
        )
        self.queue_depth = Gauge("driftwatch_queue_depth", "Unacknowledged entries", registry=r)
        self.backpressure = Gauge(
            "driftwatch_backpressure_active",
            "1 while the API refuses for back-pressure",
            registry=r,
        )
        self.dependency_up = Gauge(
            "driftwatch_dependency_up", "1 if the dependency answers", ["dependency"], registry=r
        )

    def rejected_code(self, code: ErrorCode) -> None:
        if code.value in API_CODES:
            self.rejected.labels(code=code.value).inc()


class WorkerMetrics:
    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        r = self.registry
        self.entries = Counter(
            "driftwatch_worker_entries_total", "Entries by result", ["result"], registry=r
        )
        self.dead_letter = Counter(
            "driftwatch_worker_dead_letter_total", "Dead-lettered by reason", ["reason"], registry=r
        )
        self.failures = Counter(
            "driftwatch_worker_failures_total", "Failures by class", ["class"], registry=r
        )
        self.pending = Gauge(
            "driftwatch_worker_pending_entries",
            "Entries delivered but not acknowledged",
            registry=r,
        )
        self.oldest_pending_age = Gauge(
            "driftwatch_worker_oldest_pending_age_seconds",
            "Idle time of the oldest pending entry",
            registry=r,
        )
        self.batch_duration = Histogram(
            "driftwatch_worker_batch_duration_seconds",
            "Time to store and acknowledge one batch",
            buckets=DURATION_BUCKETS,
            registry=r,
        )

    def dead_lettered(self, reason: str) -> None:
        self.entries.labels(result="dead_lettered").inc()
        self.dead_letter.labels(
            reason=reason if reason in DEAD_LETTER_REASONS else "retries_exhausted"
        ).inc()
