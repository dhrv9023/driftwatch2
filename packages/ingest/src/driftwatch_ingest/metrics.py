"""Prometheus metrics with bounded labels (ADR-0018 D18).

No label ever holds an event_id, project_id, request_id, model name or any submitted value; each
label takes values from a fixed list, so the number of series has a known maximum (tested).
"""

from collections.abc import Mapping
from typing import Any, Final, get_args

from driftwatch_core.errors import ErrorCode, error_registry
from driftwatch_core.events import ErrorType, EventType, Status
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

from driftwatch_ingest.classify import Kind

_REQUEST_DETAIL: Final = "/v1/requests/{request_id}"  # The pattern, never the id itself.
ENDPOINTS: Final = (
    "/v1/events",
    "/v1/events/batch",
    "/v1/summary",
    "/v1/timeseries",
    _REQUEST_DETAIL,
    "/livez",
    "/readyz",
    "other",
)
STATUS_CLASSES: Final = ("2xx", "4xx", "5xx")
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
QUERY_FAILURES: Final = ("database_unavailable", "query_timeout", "query_busy")
# The codes that can refuse an event. The answers of a query are counted in QUERY_FAILURES.
API_CODES: Final = tuple(
    c.value
    for c, e in error_registry().items()
    if e.surface == "api" and c.value not in {*QUERY_FAILURES, "not_found"}
)
EVENT_TYPES: Final[tuple[str, ...]] = get_args(EventType)
STATUSES: Final[tuple[str, ...]] = get_args(Status)
ERROR_TYPES: Final[tuple[str, ...]] = get_args(ErrorType)
DIRECTIONS: Final = ("input", "output")
DATABASE_FAILURES: Final = tuple(kind.value for kind in Kind)
# A model call may take as long as the model timeout, 120 s.
WORKLOAD_BUCKETS: Final = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 20.0, 30.0, 60.0, 120.0)
DELAY_BUCKETS: Final = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 10.0, 60.0, 300.0, 600.0)


def endpoint_label(path: str) -> str:
    """One of ENDPOINTS. Only the exact paths of the API count; anything else is ``other``."""
    prefix, _, name = path.rpartition("/")
    if prefix == "/v1/requests" and name:
        return _REQUEST_DETAIL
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

        self.query_failures = Counter(
            "driftwatch_query_failures_total",
            "Queries without an answer, by reason",
            ["reason"],
            registry=r,
        )
        self.stream_entries = Gauge(
            "driftwatch_stream_entries", "Entries in the stream, not yet acknowledged", registry=r
        )
        self.stream_undelivered = Gauge(
            "driftwatch_stream_undelivered_entries",
            "Consumer lag: entries not yet delivered to a worker",
            registry=r,
        )
        self.stream_pending = Gauge(
            "driftwatch_stream_pending_entries",
            "Entries delivered to a worker and not acknowledged",
            registry=r,
        )
        self.stream_oldest_age = Gauge(
            "driftwatch_stream_oldest_entry_age_seconds",
            "Time since the oldest entry in the stream was accepted",
            registry=r,
        )
        self.dead_letter_entries = Gauge(
            "driftwatch_dead_letter_entries", "Entries in the dead-letter stream", registry=r
        )
        self.database_size = Gauge(
            "driftwatch_database_size_bytes", "Size of the database", registry=r
        )
        self.database_connections = Gauge(
            "driftwatch_database_connections", "Connections to the database", registry=r
        )
        for gauge in (  # Unknown until the first reading: not zero.
            self.stream_entries,
            self.stream_undelivered,
            self.stream_pending,
            self.stream_oldest_age,
            self.dead_letter_entries,
            self.database_size,
            self.database_connections,
        ):
            gauge.set(float("nan"))
        # These series exist from the start, so that a first failure is an increase from zero.
        for reason in QUERY_FAILURES:
            self.query_failures.labels(reason=reason)
        for endpoint in ENDPOINTS:
            for status in STATUS_CLASSES:
                self.requests.labels(endpoint=endpoint, status_class=status)
        for code in API_CODES:
            self.rejected.labels(code=code)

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

        self.database_failures = Counter(
            "driftwatch_database_failures_total",
            "Failed attempts to store events, by kind",
            ["kind"],
            registry=r,
        )
        # The workload: what the stored events say about the observed application (ADR-0020 D4).
        self.workload_events = Counter(
            "driftwatch_workload_events_total",
            "Stored events by type and status",
            ["event_type", "status"],
            registry=r,
        )
        self.workload_errors = Counter(
            "driftwatch_workload_errors_total",
            "Stored events that carry an error type",
            ["error_type"],
            registry=r,
        )
        self.workload_duration = Histogram(
            "driftwatch_workload_duration_seconds",
            "Duration that the stored events report",
            ["event_type"],
            buckets=WORKLOAD_BUCKETS,
            registry=r,
        )
        self.workload_tokens = Counter(
            "driftwatch_workload_tokens_total",
            "Tokens that the stored events report",
            ["event_type", "direction"],
            registry=r,
        )
        self.workload_unknown_tokens = Counter(
            "driftwatch_workload_unknown_tokens_total",
            "Stored events that do not report this token count",
            ["event_type", "direction"],
            registry=r,
        )
        self.ingest_delay = Histogram(
            "driftwatch_ingest_delay_seconds",
            "Time from receipt at the API to storage in PostgreSQL",
            buckets=DELAY_BUCKETS,
            registry=r,
        )
        # Every series exists from the start, so that a first event is an increase from zero.
        for kind in DATABASE_FAILURES:
            self.database_failures.labels(kind=kind)
        for error_type in ERROR_TYPES:
            self.workload_errors.labels(error_type=error_type)
        for event_type in EVENT_TYPES:
            self.workload_duration.labels(event_type=event_type)
            for status in STATUSES:
                self.workload_events.labels(event_type=event_type, status=status)
            for direction in DIRECTIONS:
                labels = {"event_type": event_type, "direction": direction}
                self.workload_tokens.labels(**labels)
                self.workload_unknown_tokens.labels(**labels)
        for result in WORKER_RESULTS:
            self.entries.labels(result=result)
        for failure in FAILURE_CLASSES:
            self.failures.labels(**{"class": failure})
        for reason in DEAD_LETTER_REASONS:
            self.dead_letter.labels(reason=reason)

    def stored(self, event: Mapping[str, Any], delay_s: float) -> None:
        """Counts one event that was added to PostgreSQL. The event has passed the contract."""
        event_type = event["event_type"]
        self.workload_events.labels(event_type=event_type, status=event["status"]).inc()
        if event.get("error_type") is not None:
            self.workload_errors.labels(error_type=event["error_type"]).inc()
        if event.get("duration_ms") is not None:
            seconds = event["duration_ms"] / 1000
            self.workload_duration.labels(event_type=event_type).observe(seconds)
        for direction in DIRECTIONS:
            labels = {"event_type": event_type, "direction": direction}
            tokens = event.get(f"{direction}_tokens")
            if tokens is None:
                self.workload_unknown_tokens.labels(**labels).inc()
            else:
                self.workload_tokens.labels(**labels).inc(tokens)
        self.ingest_delay.observe(max(0.0, delay_s))

    def dead_lettered(self, reason: str) -> None:
        self.entries.labels(result="dead_lettered").inc()
        self.dead_letter.labels(
            reason=reason if reason in DEAD_LETTER_REASONS else "retries_exhausted"
        ).inc()
