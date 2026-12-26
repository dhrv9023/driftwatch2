"""Spans, and the events made from them (gates P3-2, P3-3, P3-6; ADR-0019 D11 to D15).

A span never carries content: ``Step.set`` refuses every attribute name that is not in the
mapping. The event of a step is made from its finished span, so both always have the same ids.
"""

import threading
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Final

import structlog
from driftwatch_core.redaction import redact_content
from driftwatch_core.settings import Settings
from driftwatch_providers import ProviderError
from driftwatch_sdk import Client, DeliveryError, InvalidEvent, build_event
from opentelemetry import trace
from opentelemetry.exporter.otlp.json.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from driftwatch_sample_rag import mapping
from driftwatch_sample_rag.store import StoreUnavailable

log = structlog.get_logger("driftwatch.sample")
SERVICE_NAME: Final = "driftwatch-sample-rag"
# An attribute of the event: its captured content was larger than the limit of one event.
CONTENT_OMITTED: Final = "content_omitted"
_Value = str | int | float | bool | Sequence[str]


class Step:
    """One span. After its ``with`` block it can be turned into an event."""

    def __init__(self, span: trace.Span) -> None:
        self._span = span

    def set(self, name: str, value: _Value | None) -> None:
        """Set an attribute. None means unknown and is left out."""
        if name not in mapping.ALLOWED:
            raise ValueError("this attribute name is not allowed on a span")
        if value is not None:
            self._span.set_attribute(name, value)

    def fail(self, kind: str) -> None:
        self.set(mapping.ERROR_TYPE, kind)
        self._span.set_status(Status(StatusCode.ERROR))  # No description: it could quote text.

    @property
    def trace_id(self) -> str:
        return trace.format_trace_id(self._span.get_span_context().trace_id)

    @property
    def finished(self) -> ReadableSpan:
        assert isinstance(self._span, ReadableSpan)  # noqa: S101 - every span is recorded
        return self._span


class Tracing:
    """The spans of this service. It has its own provider: nothing global is changed."""

    def __init__(self, settings: Settings, exporter: SpanExporter | None = None) -> None:
        # Resource(), not Resource.create(): the latter can add host and process details.
        self._provider = TracerProvider(
            sampler=ALWAYS_ON,
            resource=Resource(
                {
                    "service.name": SERVICE_NAME,
                    "deployment.environment.name": settings.environment,
                }
            ),
        )
        if exporter is None and settings.trace_export == "on":
            exporter = OTLPSpanExporter(endpoint=f"{settings.otlp_url}/v1/traces", timeout=5)
        if exporter is not None:
            # Sent in the background; when the collector is away, spans are dropped, not waited on.
            self._provider.add_span_processor(
                BatchSpanProcessor(exporter, schedule_delay_millis=1000)
            )
        self._tracer = self._provider.get_tracer(SERVICE_NAME, mapping.CONVENTIONS_VERSION)

    @contextmanager
    def step(
        self,
        name: str,
        *,
        kind: SpanKind = SpanKind.INTERNAL,
        parent: Mapping[str, str] | None = None,
    ) -> Iterator[Step]:
        """A span that is current inside the block. A failure marks it with the error's kind."""
        # Only the ids are taken from a caller. "tracestate" is free text, and it would be kept
        # with the span and sent on (ADR-0020 B6).
        known = {name: parent[name] for name in ("traceparent",) if parent and name in parent}
        context = TraceContextTextMapPropagator().extract(known) if known else None
        with self._tracer.start_as_current_span(
            name, context=context, kind=kind, record_exception=False, set_status_on_exception=False
        ) as span:
            step = Step(span)
            try:
                yield step
            except Exception as error:
                step.fail(error_kind(error))
                raise

    def flush(self) -> bool:
        return self._provider.force_flush(5000)

    def shutdown(self) -> None:
        self._provider.shutdown()


def error_kind(error: BaseException) -> str:
    """The contract's ``error_type`` for a failure."""
    if isinstance(error, ProviderError):
        return error.kind
    return "unavailable" if isinstance(error, StoreUnavailable) else "internal"


@dataclass(slots=True)
class Delivery:
    """What became of the events since the start."""

    queued: int = 0
    failed: int = 0
    last_failed: bool = False


class EventSender:
    """Builds events from finished steps and hands them to DriftWatch. It never raises (D13)."""

    def __init__(self, settings: Settings, client: Client | None) -> None:
        self._settings = settings
        self._client = client
        self._lock = threading.Lock()
        self.delivery = Delivery()
        # The same list the API and the worker use; empty by default (D14).
        self._capture = settings.sample_project_id in settings.capture_allowlist

    def event(
        self,
        step: Step,
        *,
        event_type: str,
        operation: str,
        request_id: str,
        citations: Sequence[str] = (),
        content: Mapping[str, Any] | None = None,
    ) -> str:
        fields = mapping.event_fields(step.finished.attributes or {})
        sources = [{"source_id": source_id} for source_id in citations]

        def build(captured: Mapping[str, Any]) -> str:
            body = dict(captured) | ({"citations": sources} if sources else {})
            return self._built(step, fields | ({"content": body} if body else {}), names)

        names: dict[str, Any] = {
            "event_type": event_type,
            "operation": operation,
            "request_id": request_id,
        }
        if not (self._capture and content):
            return build({})
        text = build(redact_content(dict(content)))  # Redacted before the event exists (D15).
        if len(text.encode("utf-8")) <= self._settings.max_event_bytes:
            return text
        # DriftWatch would refuse the event, and the observation would be lost with it. It is
        # sent without its content, and says so. Content is never cut in half (ADR-0020 B11).
        fields["attributes"] = {**fields.get("attributes", {}), CONTENT_OMITTED: True}
        log.warning("content_omitted", request_id=request_id)
        return build({})

    def _built(self, step: Step, fields: dict[str, Any], names: dict[str, Any]) -> str:
        span = step.finished
        context = span.get_span_context()
        assert context is not None  # noqa: S101 - every span is recorded
        return build_event(
            project_id=self._settings.sample_project_id,
            environment=self._settings.environment,
            capture_allowlist=self._settings.capture_allowlist,
            trace_id=trace.format_trace_id(context.trace_id),
            span_id=trace.format_span_id(context.span_id),
            parent_span_id=trace.format_span_id(span.parent.span_id) if span.parent else None,
            duration_ms=round(((span.end_time or 0) - (span.start_time or 0)) / 1e6, 3),
            **names,
            **fields,
        )

    def send(self, events: Sequence[str], request_id: str) -> None:
        if self._client is None or not events:
            return
        failure: str | None = None
        accepted = 0
        try:
            result = self._client.send_batch(events)
            accepted = result.accepted
            if result.rejected:
                failure = "rejected"
        except DeliveryError as error:
            failure = error.code
        except Exception as error:  # Observability must not break the application.
            failure = type(error).__name__
        with self._lock:
            self.delivery.queued += accepted
            self.delivery.failed += len(events) - accepted
            self.delivery.last_failed = failure is not None
        if failure is not None:
            log.warning(
                "events_not_delivered",
                request_id=request_id,
                count=len(events) - accepted,
                reason_code=failure,
            )

    def build_and_send(self, build: Any, request_id: str) -> None:
        """Build with ``build()`` and send. A mistake in an event is counted like a failure."""
        try:
            events = build()
        except InvalidEvent as error:
            with self._lock:
                self.delivery.failed += 1
                self.delivery.last_failed = True
            codes = sorted({issue.code.value for issue in error.issues})
            log.error("event_not_built", request_id=request_id, reason_codes=codes)
            return
        self.send(events, request_id)
