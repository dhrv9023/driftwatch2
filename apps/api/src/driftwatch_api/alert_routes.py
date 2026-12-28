"""Alerts and the state of the detectors (gates 6A-8 and 6A-10; docs/phase-6a/live-detection.md).

Read only. The rules of the query API hold: the token decides the project, every answer is
bounded, versioned and not to be cached, and a failure is a code of the registry. The rate budget
is their own, so a dashboard of figures cannot use up that of the alerts.
"""

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import structlog
from driftwatch_core.errors import ErrorCode
from driftwatch_core.settings import Settings
from driftwatch_ingest.detection_store import (
    DETECTION_COLUMNS,
    MAX_ALERTS,
    AlertFilter,
    DetectionReader,
    verified,
    verified_alert,
)
from driftwatch_ingest.metrics import ApiMetrics
from driftwatch_ingest.queries import Reader, Row
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from driftwatch_api import parameters
from driftwatch_api.auth import Authenticator, Unauthorized
from driftwatch_api.parameters import Parameters, Refused
from driftwatch_api.query import Queries, QueryFailed, RateLimiter
from driftwatch_api.responses import API_VERSION, error_item, retry_headers, status_of

log = structlog.get_logger("driftwatch.api")

DEFAULT_ALERTS: Final = 50
HEARTBEAT_STALE_S: Final = 120
SEVERITIES: Final = ("warning", "critical")
_NO_STORE: Final = {"Cache-Control": "no-store"}
_PROJECT: Final = "project_id"


def alert_router(
    *,
    settings: Settings,
    authenticator: Authenticator,
    queries: Queries,
    metrics: ApiMetrics,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> APIRouter:
    limiter = RateLimiter(settings.query_rate_limit_per_second)
    router = APIRouter()

    def asked(request: Request, *names: str) -> tuple[str, dict[str, str]]:
        """Who asks, whether they may ask now, and for what: in this order."""
        try:
            principal = authenticator.authenticate(request.headers.get("authorization"))
        except Unauthorized:
            raise Refused(ErrorCode.UNAUTHORIZED) from None
        if not limiter.take(principal.project, int(time.time())):
            raise Refused(ErrorCode.RATE_LIMITED)
        given = Parameters(request.scope.get("query_string", b""), request.query_params.multi_items)
        if principal.project is not None:  # The token decides; the parameter does not exist.
            return principal.project, given.only(*names)
        values = given.only(*names, _PROJECT)
        if _PROJECT not in values:
            raise Refused(ErrorCode.MISSING_FIELD, f"/{_PROJECT}")
        return parameters.identifier(values.pop(_PROJECT), _PROJECT), values

    async def answered(
        request: Request,
        name: str,
        names: tuple[str, ...],
        prepare: Callable[[str, dict[str, str]], Callable[[DetectionReader], Any]],
    ) -> JSONResponse:
        """Runs one endpoint and turns each expected failure into its answer."""
        try:
            project, values = asked(request, *names)
            work = prepare(project, values)

            def with_alerts(reader: Reader) -> Any:
                assert isinstance(reader, DetectionReader)  # noqa: S101 - see create_app
                return work(reader)

            content = await queries.run(with_alerts)
        except Refused as refusal:
            response = _failed(refusal.code, refusal.path)
            detail = refusal.code.value
        except QueryFailed as failure:
            metrics.query_failures.labels(reason=failure.reason).inc()
            response, detail = _failed(ErrorCode(failure.reason)), failure.reason
        else:
            found = content is not None
            response = JSONResponse(content) if found else _failed(ErrorCode.NOT_FOUND)
            detail = "answered" if found else "not_found"
        response.headers.update(_NO_STORE)
        log.info("query_handled", query=name, status=response.status_code, outcome=detail)
        return response

    @router.get("/v1/alerts")
    async def list_alerts(request: Request) -> JSONResponse:
        def prepare(project: str, values: dict[str, str]) -> Callable[[DetectionReader], Any]:
            chosen = alert_filter(values, now())

            def work(reader: DetectionReader) -> dict[str, Any]:
                rows = reader.alerts(project, chosen)
                shown = [_alert(row) for row in rows[: chosen.limit]]
                return {
                    "api_version": API_VERSION,
                    "project_id": project,
                    "from": _stamp(chosen.start),
                    "to": _stamp(chosen.end),
                    "alerts": shown,
                    "next": shown[-1]["alert_id"] if len(rows) > chosen.limit else None,
                }

            return work

        names = ("detector", "severity", "from", "to", "limit", "after")
        return await answered(request, "alerts", names, prepare)

    @router.get("/v1/alerts/{alert_id}")
    async def get_alert(request: Request, alert_id: str) -> JSONResponse:
        def prepare(project: str, _: dict[str, str]) -> Callable[[DetectionReader], Any]:
            wanted = parameters.uuid_of(alert_id, "alert_id")

            def work(reader: DetectionReader) -> dict[str, Any] | None:
                row = reader.alert(project, wanted)
                if row is None:  # Unknown, or another project's: the same answer.
                    return None
                return {"api_version": API_VERSION, "project_id": project, "alert": _alert(row)}

            return work

        return await answered(request, "alert", (), prepare)

    @router.get("/v1/detectors")
    async def get_detectors(request: Request) -> JSONResponse:
        def prepare(project: str, _: dict[str, str]) -> Callable[[DetectionReader], Any]:
            def work(reader: DetectionReader) -> dict[str, Any]:
                return {
                    "api_version": API_VERSION,
                    "project_id": project,
                    "runner": _runner(reader.heartbeat()),
                    "detectors": [_detector(row) for row in reader.detector_status(project)],
                }

            return work

        return await answered(request, "detectors", (), prepare)

    return router


def alert_filter(values: dict[str, str], now: datetime) -> AlertFilter:
    """Without ``from``: the longest window that is allowed, so nothing recent is left out."""
    if "from" not in values:
        end = parameters.window(values, now).end
        try:
            start = end - parameters.MAX_WINDOW
        except OverflowError:
            raise Refused(ErrorCode.INVALID_VALUE, "/to") from None
        window = parameters.Window(start, end)
    else:
        window = parameters.window(values, now)
    limit = values.get("limit", str(DEFAULT_ALERTS))
    if not (limit.isascii() and limit.isdecimal() and len(limit) <= 3):
        raise Refused(ErrorCode.INVALID_VALUE, "/limit")
    if not 1 <= int(limit) <= MAX_ALERTS:
        raise Refused(ErrorCode.INVALID_VALUE, "/limit")
    severity = values.get("severity")
    if severity is not None and severity not in SEVERITIES:
        raise Refused(ErrorCode.INVALID_VALUE, "/severity")
    detector, after = values.get("detector"), values.get("after")
    return AlertFilter(
        window.start,
        window.end,
        int(limit),
        None if detector is None else parameters.identifier(detector, "detector"),
        severity,
        None if after is None else parameters.uuid_of(after, "after"),
    )


def _alert(row: Row) -> dict[str, Any]:
    """The stored record. One that was changed is named and not shown."""
    record = verified_alert(row)
    if record is None:
        return {"alert_id": str(row["alert_id"]), "integrity": "failed"}
    return {**record, "integrity": "verified"}


def _runner(beat: Row | None) -> dict[str, Any]:
    if beat is None:  # It never finished a cycle: silence, and it must look like that.
        return {"stale": True, "last_heartbeat": None, "age_s": None, "failures": None}
    return {
        "stale": beat["age_s"] > HEARTBEAT_STALE_S,
        "last_heartbeat": _stamp(beat["beat_at"]),
        "age_s": round(beat["age_s"], 1),
        "failures": beat["failures"],
        "projects_left_out": beat["projects_left_out"],
    }


def stale_after(configuration: Any) -> timedelta:
    """Two steps, the settling time and the age of a stale heartbeat (PREREGISTRATION 1)."""
    window = configuration["window"]
    return timedelta(seconds=2 * window["step_s"] + window["settle_s"] + HEARTBEAT_STALE_S)


def _detector(row: Row) -> dict[str, Any]:
    known: dict[str, Any] = {
        "detector_id": row["known_id"],
        "detector_version": row["known_version"],
        "last_detected_window_end": _stamp(row["last_detected"]),
    }
    if row["detection_id"] is None:
        return known | {"stale": True, "last_window_end": None, "state": None, "reason": None}
    record = verified(row, DETECTION_COLUMNS)
    if record is None:
        return known | {"stale": True, "integrity": "failed"}
    configuration = json.loads(row["configuration"])
    return known | {
        "stale": row["now"] - row["window_end"] > stale_after(configuration),
        "integrity": "verified",
        "last_window_end": _stamp(row["window_end"]),
        "evaluated_at": _stamp(row["created_at"]),
        "revision": row["revision"],
        "state": row["state"],
        "reason": row["reason"],
        "evidence": record["evidence"],
    }


def _stamp(moment: datetime | None) -> str | None:
    return None if moment is None else moment.isoformat(timespec="microseconds")


def _failed(code: ErrorCode, path: str = "") -> JSONResponse:
    content = {
        "api_version": API_VERSION,
        "error": code.value,
        "errors": [error_item(code, path)],
    }
    return JSONResponse(content, status_code=status_of(code), headers=retry_headers(code))
