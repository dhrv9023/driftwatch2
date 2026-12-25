"""Talks to a running sample stack: asks, and reads rows and traces back. For tests and proofs."""

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from stack import Stack

SAMPLE_SERVICES = (
    "redis",
    "postgres",
    "migrate",
    "api",
    "worker",
    "jaeger",
    "otel-collector",
    "sample-app",
)
QUESTION = "How long does Prometheus keep samples by default?"
# Span name to the name of its parent, for one answered question with the stub provider.
SPANS = {
    "POST /v1/ask": None,
    "retrieval": "POST /v1/ask",
    "embeddings stub-embedding": "retrieval",
    "prompt_construction": "POST /v1/ask",
    "chat stub-chat": "POST /v1/ask",
    "response_completion": "POST /v1/ask",
}


def until[T](read: Callable[[], T | None], what: str, timeout: float = 40) -> T:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            value = read()
        except OSError, ValueError:
            value = None
        if value is not None:
            return value
        time.sleep(0.25)
    raise TimeoutError(what)


def http(url: str, body: Any = None) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(  # noqa: S310 - loopback only
        url, data, {"Content-Type": "application/json"} if data else {}
    )
    try:
        with urllib.request.urlopen(request, timeout=200) as response:  # noqa: S310
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        with error:
            return error.code, json.loads(error.read())


def ask(stack: Stack, question: str = QUESTION) -> tuple[int, Any]:
    return http(f"http://127.0.0.1:{stack.sample_port}/v1/ask", {"question": question})


def ready(stack: Stack) -> Any:
    return http(f"http://127.0.0.1:{stack.sample_port}/readyz")[1]


def rows_of(
    stack: Stack, request_id: str, expected: int = 3, timeout: float = 40
) -> dict[str, dict[str, Any]]:
    """The stored events of one request, by event type."""
    assert request_id.removeprefix("req-").isalnum()  # Only then it may be a part of the SQL.
    sql = (
        "SELECT coalesce(json_agg(row_to_json(o)), '[]') FROM ("  # noqa: S608
        "SELECT o.*, m.provider_name, m.model_id, m.model_version, p.prompt_id, p.prompt_version"
        " FROM request_observations o LEFT JOIN model_versions m ON m.id = o.model_version_id"
        " LEFT JOIN prompt_versions p ON p.id = o.prompt_version_id"
        f" WHERE request_id = '{request_id}') o"
    )

    def read() -> dict[str, dict[str, Any]] | None:
        rows = json.loads(stack.psql(sql))
        return {row["event_type"]: row for row in rows} if len(rows) == expected else None

    return until(read, f"{expected} rows of {request_id}", timeout)


def trace_of(stack: Stack, trace_id: str, spans: int = len(SPANS)) -> list[dict[str, Any]]:
    def read() -> list[dict[str, Any]] | None:
        data = http(f"http://127.0.0.1:{stack.jaeger_port}/api/traces/{trace_id}")[1]["data"]
        found: list[dict[str, Any]] = data[0]["spans"] if data else []
        return found if len(found) == spans else None

    return until(read, f"{spans} spans of the trace")


def tags_of(span: dict[str, Any]) -> dict[str, Any]:
    return {tag["key"]: tag["value"] for tag in span["tags"]}


def read_logs(stack: Stack) -> str:
    return stack.compose("logs", "--no-color", *(s for s in SAMPLE_SERVICES if s != "jaeger"))


def restart(stack: Stack, service: str) -> None:
    stack.compose("restart", "--timeout", "10", service)
    stack.up(service)
