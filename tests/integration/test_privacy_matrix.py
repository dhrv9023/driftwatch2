"""The privacy channel matrix (AR-5): marker words and secrets, searched for in every channel.

Capture on: the marker may appear where content is stored, a secret nowhere. Capture off: neither
appears anywhere. The counts go to the file named by DW_PRIVACY_OUTPUT, never the texts.
Evidence kind: stub.
"""

import base64
import json
import os
import secrets
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from driftwatch_ingest.keys import StreamKeys
from sample_client import QUESTION, SAMPLE_SERVICES, ask, http, read_logs, rows_of, trace_of
from secret_shapes import SHAPES
from stack import PROJECT_ID, Stack

pytestmark = pytest.mark.integration

KEYS = StreamKeys.from_prefix("driftwatch:v1")
MATRIX: dict[str, dict[str, dict[str, int]]] = {}
# Where captured content may be: the row, and the stream on its way there (Redis writes it to disk).
STORES = {"postgres_dump", "redis_disk"}


@pytest.fixture(scope="module")
def stack() -> Iterator[Stack]:
    with Stack(services=SAMPLE_SERVICES, capture=(PROJECT_ID,)) as running:
        yield running
    target = os.environ.get("DW_PRIVACY_OUTPUT")
    if target:
        payload = {"evidence_kind": "stub", "shapes": len(SHAPES), "hits": MATRIX}
        Path(target).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _get(port: int, path: str) -> str:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=10) as response:
        return str(response.read().decode())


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
    answers = []
    for text in texts:
        status, body = ask(stack, text)
        assert status == 200
        answers.append(body)
    traces = [json.dumps(trace_of(stack, body["trace_id"])) for body in answers]
    rows_of(stack, answers[-1]["request_id"])
    # Error answers: the API refuses the request, and the application an unknown field.
    refused: list[Any] = [
        http(f"http://127.0.0.1:{stack.sample_port}/v1/ask", {"question": text, "x": text})
        for text in texts[:3]
    ]
    refused.append(http(f"{stack.api}/v1/events", {"content": {"input_text": texts[0]}}))
    assert all(status >= 400 for status, _ in refused)
    channels = sweep(stack) | {
        "http_answers": json.dumps(answers),
        "http_errors": json.dumps(refused),
        "jaeger": " ".join(traces),
    }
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


def test_with_capture_on_secrets_are_nowhere_and_text_only_in_the_stores(stack: Stack) -> None:
    _, hits = _run(stack, "capture on")
    assert {name: found["secrets"] for name, found in hits.items() if found["secrets"]} == {}
    assert {name for name, found in hits.items() if found["marker"]} == STORES


def test_with_capture_off_nothing_is_anywhere(stack: Stack) -> None:
    stack.capture = ("another-project",)
    stack.up("api", "worker", "sample-app")
    _, hits = _run(stack, "capture off")
    assert {name: found for name, found in hits.items() if any(found.values())} == {}
