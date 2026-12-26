"""The three query endpoints (gates P4-7 and P4-9; docs/phase-4/query-api.md)."""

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

from driftwatch_api import answers, parameters
from driftwatch_api.auth import Authenticator, Unauthorized
from driftwatch_api.parameters import Parameters, Refused
from driftwatch_api.query import Queries, QueryFailed, RateLimiter
from driftwatch_api.responses import API_VERSION, RETRY_AFTER_S, error_item, status_of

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
            response = _error(503, failure.reason, retry=True)
            detail = failure.reason
        else:
            found = content is not None
            response = JSONResponse(content) if found else _error(404, "not_found")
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

    return router


def _refused(refusal: Refused) -> JSONResponse:
    content = {"api_version": API_VERSION, "errors": [error_item(refusal.code, refusal.path)]}
    headers = {"Retry-After": RETRY_AFTER_S} if refusal.code is ErrorCode.RATE_LIMITED else {}
    return JSONResponse(content, status_code=status_of(refusal.code), headers=headers)


def _error(status: int, name: str, *, retry: bool = False) -> JSONResponse:
    """A condition that the released error registry has no code for (ADR-0020 D18)."""
    headers = {"Retry-After": RETRY_AFTER_S} if retry else {}
    content = {"api_version": API_VERSION, "error": name}
    return JSONResponse(content, status_code=status, headers=headers)
