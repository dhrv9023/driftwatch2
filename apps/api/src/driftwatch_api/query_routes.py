"""The query endpoints (gates P4-7 and P4-9; docs/phase-4/query-api.md) and the two for
evaluation runs (ADR-0021 D16; docs/phase-5/evaluation.md), and the one for a comparison of two
releases (F-46, gate P6-14; docs/phase-6/release-gate.md)."""

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

import structlog
from driftwatch_core.errors import ErrorCode
from driftwatch_core.settings import Settings
from driftwatch_ingest.metrics import ApiMetrics
from driftwatch_ingest.pricing import Catalog, load_catalog
from driftwatch_ingest.queries import Reader
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from driftwatch_api import answers, evaluation_answers, parameters
from driftwatch_api.auth import Authenticator, Unauthorized
from driftwatch_api.parameters import Parameters, Refused
from driftwatch_api.query import Queries, QueryFailed, RateLimiter
from driftwatch_api.responses import API_VERSION, error_item, retry_headers, status_of

log = structlog.get_logger("driftwatch.api")

_WINDOW: Final = ("from", "to")
_PROJECT: Final = "project_id"
# Figures and content of one project: nothing on the way may keep a copy.
_NO_STORE: Final = {"Cache-Control": "no-store"}


@dataclass(frozen=True, slots=True)
class _Asked:
    project: str
    values: dict[str, str]


def query_router(
    *,
    settings: Settings,
    authenticator: Authenticator,
    queries: Queries,
    metrics: ApiMetrics,
    catalog: Catalog | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> APIRouter:
    prices = catalog or load_catalog()
    limiter = RateLimiter(settings.query_rate_limit_per_second)
    router = APIRouter()

    def asked(request: Request, *names: str) -> _Asked:
        """Who asks, whether they may ask now, and for what: in this order."""
        try:
            principal = authenticator.authenticate(request.headers.get("authorization"))
        except Unauthorized:
            raise Refused(ErrorCode.UNAUTHORIZED) from None
        if not limiter.take(principal.project, int(time.time())):
            raise Refused(ErrorCode.RATE_LIMITED)
        raw = request.scope.get("query_string", b"")
        given = Parameters(raw, request.query_params.multi_items)
        if principal.project is not None:  # The token decides; the parameter does not exist.
            return _Asked(principal.project, given.only(*names))
        values = given.only(*names, _PROJECT)
        if _PROJECT not in values:
            raise Refused(ErrorCode.MISSING_FIELD, f"/{_PROJECT}")
        return _Asked(parameters.identifier(values.pop(_PROJECT), _PROJECT), values)

    async def answered(name: str, answer: Callable[[], Any]) -> JSONResponse:
        """Runs one endpoint and turns each expected failure into its answer."""
        try:
            content = await answer()
        except Refused as refusal:
            response = _refused(refusal)
            detail = refusal.code.value
        except QueryFailed as failure:
            metrics.query_failures.labels(reason=failure.reason).inc()
            response = _error(ErrorCode(failure.reason))
            detail = failure.reason
        else:
            found = content is not None
            response = JSONResponse(content) if found else _error(ErrorCode.NOT_FOUND)
            detail = "answered" if found else "not_found"
        response.headers.update(_NO_STORE)
        log.info("query_handled", query=name, status=response.status_code, outcome=detail)
        return response

    @router.get("/v1/summary")
    async def get_summary(request: Request) -> JSONResponse:
        async def answer() -> dict[str, Any]:
            query = asked(request, *_WINDOW)
            window = parameters.window(query.values, now())

            def work(reader: Reader) -> dict[str, Any]:
                rows = reader.summary(query.project, window.start, window.end)
                return answers.summary(query.project, window, rows, prices)

            return await queries.run(work)

        return await answered("summary", answer)

    @router.get("/v1/timeseries")
    async def get_series(request: Request) -> JSONResponse:
        async def answer() -> dict[str, Any]:
            query = asked(request, *_WINDOW, "step", "event_type")
            series = parameters.series(query.values, now())

            def work(reader: Reader) -> dict[str, Any]:
                window = series.window
                rows = reader.series(
                    query.project, series.event_type, window.start, window.end, series.step
                )
                return answers.series(query.project, series, rows)

            return await queries.run(work)

        return await answered("timeseries", answer)

    @router.get("/v1/requests/{request_id}")
    async def get_request(request: Request, request_id: str) -> JSONResponse:
        async def answer() -> dict[str, Any] | None:
            query = asked(request)
            wanted = parameters.identifier(request_id, "request_id")
            may_show = query.project in settings.capture_allowlist

            def work(reader: Reader) -> dict[str, Any] | None:
                rows = reader.request(query.project, wanted, may_show_content=may_show)
                if not rows:  # Unknown, or another project's: the same answer.
                    return None
                return answers.request(
                    query.project,
                    wanted,
                    rows,
                    prices,
                    may_show_content=may_show,
                    trace_ui_url=settings.trace_ui_url,
                )

            return await queries.run(work)

        return await answered("request", answer)

    @router.get("/v1/evaluations")
    async def get_evaluations(request: Request) -> JSONResponse:
        async def answer() -> dict[str, Any]:
            query = asked(request)

            def work(reader: Reader) -> dict[str, Any]:
                return evaluation_answers.runs(query.project, reader.evaluation_runs(query.project))

            return await queries.run(work)

        return await answered("evaluations", answer)

    @router.get("/v1/evaluations/{run_id}")
    async def get_evaluation(request: Request, run_id: str) -> JSONResponse:
        async def answer() -> dict[str, Any] | None:
            query = asked(request)
            wanted = parameters.run_id(run_id)

            def work(reader: Reader) -> dict[str, Any] | None:
                row = reader.evaluation_run(query.project, wanted)
                return None if row is None else evaluation_answers.one_run(query.project, row)

            return await queries.run(work)

        return await answered("evaluation", answer)

    @router.get("/v1/comparisons/{decision_id}")
    async def get_comparison(request: Request, decision_id: str) -> JSONResponse:
        async def answer() -> dict[str, Any] | None:
            query = asked(request)
            wanted = parameters.decision_id(decision_id)

            def work(reader: Reader) -> dict[str, Any] | None:
                artifact = reader.release_decision(query.project, wanted)
                if artifact is None:  # Unknown, or another project's: the same answer.
                    return None
                return {
                    "api_version": API_VERSION,
                    "project_id": query.project,
                    "comparison": json.loads(artifact),
                }

            return await queries.run(work)

        return await answered("comparison", answer)

    return router


def _refused(refusal: Refused) -> JSONResponse:
    content = {"api_version": API_VERSION, "errors": [error_item(refusal.code, refusal.path)]}
    headers = retry_headers(refusal.code)
    return JSONResponse(content, status_code=status_of(refusal.code), headers=headers)


def _error(code: ErrorCode) -> JSONResponse:
    """A query without an answer. ``error`` is the form of Phase 4 and stays (ADR-0021 D2)."""
    content = {"api_version": API_VERSION, "error": code.value, "errors": [error_item(code)]}
    return JSONResponse(content, status_code=status_of(code), headers=retry_headers(code))
