"""The HTTP service: ``POST /v1/ask``, ``/livez`` and ``/readyz`` (docs/phase-3/sample-rag.md)."""

import json
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Final

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from driftwatch_sample_rag.pipeline import ROUTE, Pipeline
from driftwatch_sample_rag.telemetry import EventSender

log = structlog.get_logger("driftwatch.sample")

MAX_BODY_BYTES: Final = 16_384
MAX_QUESTION_CHARS: Final = 1000


def create_app(
    pipeline: Pipeline, sender: EventSender, *, on_close: Callable[[], None] = lambda: None
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # Build the index early if everything is up. If not, the first question or /readyz will.
        # In the background: loading a real embedding model can take a minute, and /livez must
        # answer meanwhile. A daemon thread, so that a slow model cannot hold up the shutdown.
        threading.Thread(target=_first_check, args=(pipeline,), daemon=True).start()
        try:
            yield
        finally:
            await run_in_threadpool(on_close)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.post(ROUTE)
    async def ask(request: Request) -> JSONResponse:
        # Read by hand: the framework's own validation errors would repeat the question.
        body = bytearray()
        async for part in request.stream():
            body += part
            if len(body) > MAX_BODY_BYTES:
                return _refused(413, "body_too_large", f"at most {MAX_BODY_BYTES} bytes")
        question = _question(bytes(body))
        if question is None:
            return _refused(
                422,
                "invalid_question",
                f'send {{"question": "..."}} with 1 to {MAX_QUESTION_CHARS} characters',
            )
        outcome = await run_in_threadpool(pipeline.ask, question, dict(request.headers))
        return JSONResponse(
            outcome.body,
            status_code=outcome.status,
            headers={"X-Request-Id": outcome.request_id},
            background=BackgroundTask(sender.build_and_send, outcome.events, outcome.request_id),
        )

    @app.get("/livez")
    async def livez() -> dict[str, str]:
        return {"state": "alive"}

    @app.get("/readyz")
    async def readyz() -> JSONResponse:
        parts = await run_in_threadpool(pipeline.check)
        delivery = sender.delivery
        if any(value != "ok" for value in parts.values()):
            state = "not_ready"
        else:  # An answer does not need DriftWatch, so a failed delivery only degrades (D13).
            state = "degraded" if delivery.last_failed else "ready"
        events = {"queued": delivery.queued, "failed": delivery.failed}
        return JSONResponse(
            {"state": state, **parts, "events": events},
            status_code=503 if state == "not_ready" else 200,
        )

    @app.exception_handler(Exception)
    async def internal_error(_: Request, error: Exception) -> JSONResponse:
        log.error("internal_error", error_type=type(error).__name__)
        return _refused(500, "internal", "internal error")

    return app


def _first_check(pipeline: Pipeline) -> None:
    try:
        log.info("sample_started", **pipeline.check())
    except Exception as error:
        log.error("internal_error", error_type=type(error).__name__)


def _question(body: bytes) -> str | None:
    try:
        value = json.loads(body)
    except ValueError, RecursionError:
        return None
    if not isinstance(value, dict) or set(value) != {"question"}:
        return None
    question = value["question"]
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= MAX_QUESTION_CHARS:
        return None
    question = question.strip()
    # PostgreSQL refuses NUL, and a lone surrogate is not text.
    if "\x00" in question or any("\ud800" <= char <= "\udfff" for char in question):
        return None
    return question


def _refused(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": code, "message": message}, status_code=status)
