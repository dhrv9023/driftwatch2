"""Response bodies and the registry mapping (ADR-0018 D3, D7).

A body never holds a submitted value or the name of an unknown field: an error is a code, a
JSON Pointer path and the schema keyword, as the registry documents.
"""

from collections.abc import Sequence
from typing import Any, Final

from driftwatch_core.errors import ErrorCode, error_registry
from driftwatch_core.validation import ValidationIssue
from fastapi.responses import JSONResponse

API_VERSION: Final = "1"
MAX_ERRORS_PER_EVENT: Final = 20
RETRY_AFTER_S: Final = "1"


def status_of(code: ErrorCode) -> int:
    """The HTTP status the registry gives an api code."""
    status = error_registry()[code].http_status
    if status is None:  # A dead-letter code is never returned to a client.
        raise ValueError("not an api code")
    return status


def issue_item(issue: ValidationIssue) -> dict[str, Any]:
    return {"code": issue.code.value, "path": issue.path, "keyword": issue.keyword}


def error_item(code: ErrorCode, path: str = "", keyword: str | None = None) -> dict[str, Any]:
    return {"code": code.value, "path": path, "keyword": keyword}


def rejected_event(index: int, errors: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """One rejected event. A long list is cut and says so."""
    shown = list(errors[:MAX_ERRORS_PER_EVENT])
    result: dict[str, Any] = {"index": index, "state": "rejected", "errors": shown}
    if len(errors) > len(shown):
        result["truncated"] = True
        result["total_errors"] = len(errors)
    return result


def queued_event(index: int) -> dict[str, Any]:
    return {"index": index, "state": "queued"}


def body(results: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The same shape for one event and for a batch. "queued" means appended to the stream."""
    queued = sum(1 for result in results if result["state"] == "queued")
    return {
        "api_version": API_VERSION,
        "state": "queued" if queued else "rejected",
        "accepted": queued,
        "rejected": len(results) - queued,
        "results": list(results),
    }


def request_rejection(code: ErrorCode) -> JSONResponse:
    """A failure of the whole request: one error, nothing accepted."""
    content = {
        "api_version": API_VERSION,
        "state": "rejected",
        "accepted": 0,
        "rejected": 0,
        "errors": [error_item(code)],
    }
    return JSONResponse(content, status_code=status_of(code), headers=_retry_headers(code))


def _retry_headers(code: ErrorCode) -> dict[str, str]:
    if error_registry()[code].retryable:
        return {"Retry-After": RETRY_AFTER_S}
    return {}
