"""The FastAPI application (ADR-0018 D3 to D7, D17)."""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import structlog
from driftwatch_core.errors import ErrorCode
from driftwatch_core.log_config import asyncio_exception_handler
from driftwatch_core.settings import Settings
from driftwatch_ingest.detection_store import DetectionReader
from driftwatch_ingest.metrics import ApiMetrics
from driftwatch_ingest.queries import Reader
from driftwatch_ingest.queue import AcceptQueue
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from driftwatch_api import intake
from driftwatch_api.alert_routes import alert_router
from driftwatch_api.auth import Authenticator, Unauthorized
from driftwatch_api.heartbeat import HeartbeatMonitor, ReadHeartbeat
from driftwatch_api.middleware import BodyLimitMiddleware, MetricsMiddleware
from driftwatch_api.monitor import Monitor, ReadBacklog, ReadDatabase
from driftwatch_api.query import Queries
from driftwatch_api.query_routes import query_router
from driftwatch_api.readiness import PROBE_INTERVAL_S, PostgresProbe, Readiness
from driftwatch_api.responses import request_rejection

log = structlog.get_logger("driftwatch.api")


def create_app(
    *,
    settings: Settings,
    queue: AcceptQueue,
    postgres_probe: PostgresProbe,
    probe_interval: float = PROBE_INTERVAL_S,
    reader: Reader | None = None,
    monitored: tuple[ReadBacklog, ReadDatabase] | None = None,
    heartbeat: ReadHeartbeat | None = None,
) -> FastAPI:
    """Without ``reader`` there are no query endpoints, without ``monitored`` no queue figures."""
    authenticator = Authenticator(settings)
    metrics = ApiMetrics()
    readiness = Readiness(queue, postgres_probe, metrics)
    monitor = Monitor(metrics, *monitored) if monitored is not None else None
    beats = HeartbeatMonitor(metrics.registry, heartbeat) if heartbeat is not None else None
    queries = None
    if reader is not None:
        queries = Queries(
            reader,
            timeout_ms=settings.query_timeout_ms,
            database_up=lambda: readiness.postgres_up,
        )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # An exception nobody awaited is logged by type and frames, never by message (D19).
        asyncio.get_running_loop().set_exception_handler(asyncio_exception_handler)
        await readiness.start(probe_interval)
        if monitor is not None:
            monitor.start()
        if beats is not None:
            beats.start()
        try:
            yield
        finally:
            if queries is not None:
                queries.close()
            if monitor is not None:
                await monitor.stop()
            if beats is not None:
                await beats.stop()
            await readiness.stop()

    # No interactive documentation: this is a local service and the contract is docs/CONTRACT.md.
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        BodyLimitMiddleware, limit=settings.max_body_bytes, on_refuse=metrics.rejected_code
    )
    app.add_middleware(MetricsMiddleware, metrics=metrics)  # Added last: outermost, sees all.
    app.state.metrics = metrics

    async def ingest(request: Request, *, batch: bool) -> Response:
        received_at = datetime.now(UTC)
        correlation_id = uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(correlation_id=correlation_id)
        try:
            principal = authenticator.authenticate(request.headers.get("authorization"))
        except Unauthorized:
            log.info("request_rejected", code=ErrorCode.UNAUTHORIZED.value)
            metrics.rejected_code(ErrorCode.UNAUTHORIZED)
            return _tagged(request_rejection(ErrorCode.UNAUTHORIZED), correlation_id)
        body = await request.body()
        outcome = await intake.accept(
            body=body,
            batch=batch,
            principal=principal,
            settings=settings,
            queue=queue,
            received_at=received_at,
            now_second=int(time.time()),
        )
        log.info(
            "request_handled",
            status=outcome.status,
            queued=outcome.queued,
            rejected_codes=sorted(code.value for code in outcome.rejected_codes),
        )
        _count(metrics, outcome)
        headers = {"Retry-After": "1"} if outcome.retry_after else {}
        response = JSONResponse(outcome.content, status_code=outcome.status, headers=headers)
        return _tagged(response, correlation_id)

    @app.post("/v1/events")
    async def post_event(request: Request) -> Response:
        return await ingest(request, batch=False)

    @app.post("/v1/events/batch")
    async def post_batch(request: Request) -> Response:
        return await ingest(request, batch=True)

    if queries is not None:
        app.include_router(
            query_router(
                settings=settings, authenticator=authenticator, queries=queries, metrics=metrics
            )
        )
    if queries is not None and isinstance(reader, DetectionReader):
        app.include_router(
            alert_router(
                settings=settings, authenticator=authenticator, queries=queries, metrics=metrics
            )
        )

    @app.get("/metrics")
    async def metrics_endpoint() -> Response:
        return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)

    @app.get("/livez")
    async def livez() -> dict[str, str]:
        return {"state": "alive"}

    @app.get("/readyz")
    async def readyz() -> JSONResponse:
        state, parts = await readiness.state()
        return JSONResponse(
            {"state": state, **parts}, status_code=503 if state == "not_ready" else 200
        )

    @app.exception_handler(Exception)
    async def internal_error(_: Request, error: Exception) -> JSONResponse:
        # The type only: a message can quote the value that failed.
        log.error("internal_error", error_type=type(error).__name__)
        return JSONResponse({"error": "internal"}, status_code=500)

    return app


def _count(metrics: ApiMetrics, outcome: intake.Outcome) -> None:
    metrics.events.labels(outcome="queued").inc(outcome.queued)
    # Events rejected one by one; a whole-request refusal is counted by its code only.
    metrics.events.labels(outcome="rejected").inc(int(outcome.content.get("rejected", 0)))
    for code, times in outcome.rejected_codes.items():
        for _ in range(times):
            metrics.rejected_code(code)
    if outcome.depth is not None:
        metrics.queue_depth.set(outcome.depth)
    metrics.backpressure.set(int(ErrorCode.BACKPRESSURE in outcome.rejected_codes))


def _tagged(response: Response, correlation_id: str) -> Response:
    response.headers["X-Correlation-Id"] = correlation_id
    return response
