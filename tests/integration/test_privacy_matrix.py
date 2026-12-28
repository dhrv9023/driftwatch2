"""The privacy channel matrix (AR-5): marker words and secrets, searched for in every channel.

Capture on: the marker may appear where content is stored, a secret nowhere. Capture off: neither
appears anywhere. The counts go to the file named by DW_PRIVACY_OUTPUT, never the texts.
Evidence kind: stub.
"""

import base64
import json
import os
import secrets
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import pytest
from driftwatch_ingest.keys import StreamKeys
from driftwatch_sdk import build_event
from sample_client import QUESTION, SAMPLE_SERVICES, ask, http, read_logs, rows_of, trace_of, until
from secret_shapes import SHAPES
from stack import PROJECT_ID, Stack

pytestmark = pytest.mark.integration

KEYS = StreamKeys.from_prefix("driftwatch:v1")
MATRIX: dict[str, dict[str, dict[str, int]]] = {}
# Where captured content may be: the row, the stream on its way there (Redis writes it to disk), a
# dead letter, and the detail of a request, which only a token of the project can read.
STORES = {"postgres_dump", "redis_disk", "dead_letter", "query_detail"}
SERVICES = (*SAMPLE_SERVICES, "prometheus", "grafana")


@pytest.fixture(scope="module")
def stack() -> Iterator[Stack]:
    with Stack(services=SERVICES, capture=(PROJECT_ID,)) as running:
        yield running
    target = os.environ.get("DW_PRIVACY_OUTPUT")
    if target:
        payload = {"evidence_kind": "stub", "shapes": len(SHAPES), "hits": MATRIX}
        Path(target).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _get(port: int, path: str, token: str = "") -> str:
    """The body, whatever the status. "Host" and the like are no secrets; the token is not shown."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    answer = httpx.get(f"http://127.0.0.1:{port}{path}", headers=headers, timeout=30)
    return f"{answer.status_code} {dict(answer.headers)} {answer.text}"


def _prometheus(stack: Stack) -> str:
    """Every series with its labels and value, the targets, the rules and the alerts."""
    everything = '/api/v1/query?query={__name__=~".%2B"}'
    paths = (everything, "/api/v1/targets", "/api/v1/rules", "/api/v1/alerts")
    return " ".join(_get(stack.prometheus_port, path) for path in paths)


def _grafana(stack: Stack) -> str:
    """What an anonymous viewer gets: the list, the dashboards, and all figures."""
    base = "/api/datasources/proxy/uid/prometheus/api/v1/query?query="
    pages = [_get(stack.grafana_port, "/api/search")]
    pages += [
        _get(stack.grafana_port, f"/api/dashboards/uid/driftwatch-{name}")
        for name in ("api", "queue", "database", "workload")
    ]
    return " ".join([*pages, _get(stack.grafana_port, base + '{__name__=~"driftwatch.%2B"}')])


def _query_errors(stack: Stack, texts: list[str]) -> str:
    """Refusals of the query API, asked with the texts themselves."""
    found = []
    for text in texts[:5]:
        odd = quote(text[:900])
        paths = (f"/v1/summary?from={odd}", f"/v1/summary?{odd}=1", f"/v1/requests/{odd}")
        for path in (*paths, f"/v1/timeseries?event_type={odd}"):
            found.append(_get(stack.api_port, path, stack.token))
            assert not found[-1].startswith("200")
            time.sleep(0.06)  # Under the limit of 20 queries a second.
    return " ".join(found)


def _poison(stack: Stack, texts: list[str]) -> None:
    """Content in an event that PostgreSQL refuses, so that it ends as a dead letter."""
    before = int(stack.redis_cli("XLEN", KEYS.dead))
    event = build_event(
        project_id=PROJECT_ID,
        request_id="req-poison",
        operation="matrix",
        attributes={"note": "a\0b"},
        content={"input_text": "\n".join(texts)},
        capture_allowlist=frozenset({PROJECT_ID}),
    )
    headers = {"Authorization": f"Bearer {stack.token}"}
    answer = httpx.post(
        f"{stack.api}/v1/events", content=event.encode(), headers=headers, timeout=30
    )
    if PROJECT_ID not in stack.capture:
        assert answer.status_code == 422
        return
    assert answer.status_code == 202
    until(lambda: int(stack.redis_cli("XLEN", KEYS.dead)) > before or None, "the dead letter", 60)


def _attributes(stack: Stack, texts: list[str]) -> None:
    """Every text as an attribute, which is accepted with and without content capture (F3)."""
    before = int(stack.psql("SELECT count(*) FROM request_observations"))
    events = [
        build_event(
            project_id=PROJECT_ID,
            request_id="req-attributes",
            operation="matrix",
            attributes={"note": text},
        )
        for text in texts
    ]
    headers = {"Authorization": f"Bearer {stack.token}", "Content-Type": "application/x-ndjson"}
    for start in range(0, len(events), 50):
        answer = httpx.post(
            f"{stack.api}/v1/events/batch",
            content="\n".join(events[start : start + 50]).encode(),
            headers=headers,
            timeout=30,
        )
        assert answer.json()["rejected"] == 0
    count = "SELECT count(*) FROM request_observations"
    until(lambda: int(stack.psql(count)) >= before + len(events) or None, "the attributes")


def _shell(stack: Stack, service: str, script: str) -> str:
    """The output of a command in a container; as base64, because it may be binary."""
    encoded = stack.compose("exec", "-T", service, "sh", "-c", f"{script} | base64 -w0")
    return base64.b64decode(encoded).decode("utf-8", "replace")


def sweep(stack: Stack) -> dict[str, str]:
    """Everything that can be read from the stack from outside, by channel."""
    return {
        "logs": read_logs(stack),
        "api_metrics": _get(stack.api_port, "/metrics"),
        "worker_metrics": _get(stack.worker_metrics_port, "/metrics"),
        "redis_disk": _shell(stack, "redis", "cat /data/appendonlydir/*"),
        "redis_stream": stack.redis_cli("XRANGE", KEYS.events, "-", "+"),
        "dead_letter": stack.redis_cli("XRANGE", KEYS.dead, "-", "+"),
        "postgres_dump": _shell(stack, "postgres", "pg_dump -U driftwatch driftwatch"),
    }


def _questions(marker: str) -> tuple[list[str], list[str]]:
    """Every shape once, each with a secret of its own."""
    words = {name: "Z" + secrets.token_hex(8) for name in SHAPES}
    texts = [
        f"{marker} {QUESTION}\n{shape.format(s=words[name])}" for name, shape in SHAPES.items()
    ]
    return texts, list(words.values())


def _run(stack: Stack, condition: str) -> tuple[str, dict[str, dict[str, int]]]:
    marker = "marker" + secrets.token_hex(6)
    texts, words = _questions(marker)
    # The same shapes with secrets of their own, without the marker: attributes are always stored.
    notes = {name: "Z" + secrets.token_hex(8) for name in SHAPES}
    _attributes(stack, [shape.format(s=notes[name]) for name, shape in SHAPES.items()])
    words += notes.values()
    answers = []
    for text in texts:
        status, body = ask(stack, text)
        assert status == 200
        answers.append(body)
    traces = [json.dumps(trace_of(stack, body["trace_id"])) for body in answers]
    rows_of(stack, answers[-1]["request_id"])
    details = []
    for body in answers:
        details.append(_get(stack.api_port, f"/v1/requests/{body['request_id']}", stack.token))
        assert details[-1].startswith("200")
        time.sleep(0.06)
    # Error answers: the API refuses the request, and the application an unknown field.
    refused: list[Any] = [
        http(f"http://127.0.0.1:{stack.sample_port}/v1/ask", {"question": text, "x": text})
        for text in texts[:3]
    ]
    _poison(stack, texts)
    refused.append(http(f"{stack.api}/v1/events", {"content": {"input_text": texts[0]}}))
    assert all(status >= 400 for status, _ in refused)
    channels = sweep(stack) | {
        "http_answers": json.dumps(answers),
        "http_errors": json.dumps(refused),
        "jaeger": " ".join(traces),
        "query_detail": " ".join(details),
        "query_figures": " ".join(
            _get(stack.api_port, path, stack.token) for path in ("/v1/summary", "/v1/timeseries")
        ),
        "query_errors": _query_errors(stack, texts),
        "prometheus": _prometheus(stack),
        "grafana": _grafana(stack),
        "observe_logs": stack.compose("logs", "--no-color", "prometheus", "grafana", "jaeger"),
    }
    assert "driftwatch_workload_events_total" in channels["prometheus"]
    assert "driftwatch_workload_events_total" in channels["grafana"]
    assert all(channels[name] for name in ("logs", "api_metrics", "redis_disk", "postgres_dump"))
    hits = {
        channel: {
            "marker": text.count(marker),
            "secrets": sum(text.count(word) for word in words),
        }
        for channel, text in channels.items()
    }
    MATRIX[condition] = hits
    return marker, hits


def _capture(stack: Stack, *projects: str) -> None:
    """Each test sets its own condition, so that their order does not matter."""
    if stack.capture != projects:
        stack.capture = projects
        stack.up("api", "worker", "sample-app")


def test_with_capture_on_secrets_are_nowhere_and_text_only_in_the_stores(stack: Stack) -> None:
    _capture(stack, PROJECT_ID)
    _, hits = _run(stack, "capture on")
    assert {name: found["secrets"] for name, found in hits.items() if found["secrets"]} == {}
    assert {name for name, found in hits.items() if found["marker"]} == STORES


def test_with_capture_off_nothing_is_anywhere(stack: Stack) -> None:
    _capture(stack, "another-project")
    _, hits = _run(stack, "capture off")
    assert {name: found for name, found in hits.items() if any(found.values())} == {}
