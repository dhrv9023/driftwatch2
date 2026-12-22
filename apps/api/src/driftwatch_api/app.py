"""The FastAPI application (ADR-0018 D3 to D7, D17)."""

import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import structlog
from driftwatch_core.errors import ErrorCode
from driftwatch_core.settings import Settings
from driftwatch_ingest.queue import AcceptQueue
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from driftwatch_api import intake
from driftwatch_api.auth import Authenticator, Unauthorized
from driftwatch_api.middleware import BodyLimitMiddleware
from driftwatch_api.readiness import PROBE_INTERVAL_S, PostgresProbe, Readiness
from driftwatch_api.responses import request_rejection

log = structlog.get_logger("driftwatch.api")


def create_app(
    *,
    settings: Settings,
    queue: AcceptQueue,
    postgres_probe: PostgresProbe,
    probe_interval: float = PROBE_INTERVAL_S,
) -> FastAPI:
    authenticator = Authenticator(settings)
    readiness = Readiness(queue, postgres_probe)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await readiness.start(probe_interval)
        try:
            yield
        finally:
            await readiness.stop()

    # No interactive documentation: this is a local service and the contract is docs/CONTRACT.md.
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(BodyLimitMiddleware, limit=settings.max_body_bytes)

    async def ingest(request: Request, *, batch: bool) -> Response:
        received_at = datetime.now(UTC)
        correlation_id = uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(correlation_id=correlation_id)
        try:
            principal = authenticator.authenticate(request.headers.get("authorization"))
        except Unauthorized:
            log.info("request_rejected", code=ErrorCode.UNAUTHORIZED.value)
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
        headers = {"Retry-After": "1"} if outcome.retry_after else {}
        response = JSONResponse(outcome.content, status_code=outcome.status, headers=headers)
        return _tagged(response, correlation_id)

    @app.post("/v1/events")
    async def post_event(request: Request) -> Response:
        return await ingest(request, batch=False)

    @app.post("/v1/events/batch")
    async def post_batch(request: Request) -> Response:
        return await ingest(request, batch=True)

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


def _tagged(response: Response, correlation_id: str) -> Response:
    response.headers["X-Correlation-Id"] = correlation_id
    return response
