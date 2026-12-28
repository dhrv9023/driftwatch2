"""The SDK: local validation, retry policy, counters, no silent drop (ADR-0018 D25)."""

import importlib.util
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from driftwatch_sdk import Client, DeliveryError, InvalidEvent, build_event
from driftwatch_sdk.client import RETRYABLE

ROOT = Path(__file__).parents[2]


def _queued(count: int = 1) -> httpx.Response:
    results = [{"index": i, "state": "queued"} for i in range(count)]
    body = {"api_version": "1", "state": "queued", "accepted": count, "rejected": 0}
    return httpx.Response(202, json=body | {"results": results})


def _refused(status: int, code: str, retry_after: str | None = None) -> httpx.Response:
    headers = {"Retry-After": retry_after} if retry_after else {}
    body = {"api_version": "1", "state": "rejected", "accepted": 0, "rejected": 0}
    return httpx.Response(status, json=body | {"errors": [{"code": code}]}, headers=headers)


class Script:
    """A transport that answers from a list, and records what it was sent."""

    def __init__(self, *answers: httpx.Response | Exception) -> None:
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def _client(script: Script, sleeps: list[float] | None = None, **kwargs: Any) -> Client:
    waits = sleeps if sleeps is not None else []
    return Client(
        "http://test",
        "t" * 32,
        transport=httpx.MockTransport(script),
        sleep=waits.append,
        **kwargs,
    )


def _event() -> str:
    return build_event(project_id="sample-rag", request_id="req-1", operation="chat.answer")


def test_build_event_fills_the_contract_fields() -> None:
    event = json.loads(_event())
    assert event["schema_version"] == "1.0"
    assert event["occurred_at"].endswith("Z")
    assert len(event["event_id"]) == 36


def test_build_event_refuses_an_invalid_event_without_its_value() -> None:
    with pytest.raises(InvalidEvent) as raised:
        build_event(project_id="sample-rag", request_id="r", operation="op", status="sk-marker")
    assert "sk-marker" not in str(raised.value)
    assert raised.value.issues


def test_build_event_refuses_content_unless_allowlisted() -> None:
    with pytest.raises(InvalidEvent):
        build_event(
            project_id="sample-rag", request_id="r", operation="op", content={"input_text": "x"}
        )


def test_a_queued_event_is_counted() -> None:
    client = _client(Script(_queued()))
    assert client.send(_event()).accepted == 1
    assert (client.counters.attempted, client.counters.accepted) == (1, 1)


def test_the_token_is_sent_as_a_bearer_header() -> None:
    script = Script(_queued())
    _client(script).send(_event())
    assert script.requests[0].headers["authorization"] == "Bearer " + "t" * 32


@pytest.mark.parametrize("code", sorted(RETRYABLE))
def test_a_retryable_code_is_retried_then_succeeds(code: str) -> None:
    sleeps: list[float] = []
    client = _client(Script(_refused(503, code, "2"), _queued()), sleeps)
    assert client.send(_event()).accepted == 1
    assert sleeps == [2.0]  # The server's Retry-After wins.
    assert client.counters.retried == 1


def test_a_network_error_is_retried_with_backoff() -> None:
    sleeps: list[float] = []
    error = httpx.ConnectError("refused")
    client = _client(Script(error, error, _queued()), sleeps, backoff_base_s=0.5)
    client.send(_event())
    assert sleeps == [0.5, 1.0]


@pytest.mark.parametrize(("status", "code"), [(401, "unauthorized"), (413, "batch_too_large")])
def test_a_non_retryable_refusal_raises_at_once(status: int, code: str) -> None:
    script = Script(_refused(status, code))
    client = _client(script)
    with pytest.raises(DeliveryError) as raised:
        client.send(_event())
    assert (raised.value.code, raised.value.status, raised.value.attempts) == (code, status, 1)
    assert client.counters.failed == 1
    assert len(script.requests) == 1


def test_retries_end_with_a_delivery_error_not_a_silent_drop() -> None:
    client = _client(Script(*[_refused(503, "queue_unavailable")] * 4), max_attempts=4)
    with pytest.raises(DeliveryError) as raised:
        client.send(_event())
    assert raised.value.attempts == 4
    assert (client.counters.retried, client.counters.failed) == (3, 1)


def test_a_rejected_event_is_a_result_not_an_error() -> None:
    body = {
        "api_version": "1",
        "state": "rejected",
        "accepted": 0,
        "rejected": 1,
        "results": [{"index": 0, "state": "rejected", "errors": [{"code": "schema_violation"}]}],
    }
    client = _client(Script(httpx.Response(422, json=body)))
    assert client.send(_event()).rejected == 1
    assert client.counters.rejected == 1


def test_a_batch_is_sent_as_ndjson() -> None:
    script = Script(_queued(2))
    _client(script).send_batch([_event(), _event()])
    assert script.requests[0].url.path == "/v1/events/batch"
    assert script.requests[0].content.count(b"\n") == 1


def test_the_example_sends_one_event(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    spec = importlib.util.spec_from_file_location(
        "send_one_event", ROOT / "examples" / "send_one_event.py"
    )
    assert spec is not None and spec.loader is not None
    example = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(example)
    script = Script(_queued())
    monkeypatch.setattr(
        example,
        "Client",
        lambda url, token: Client(url, token, transport=httpx.MockTransport(script)),
    )
    assert example.main() == 0
    assert capsys.readouterr().out == "queued 1, rejected 0\n"


@pytest.mark.parametrize(
    ("fields", "version"),
    [
        ({}, "1.0"),
        ({"input_tokens": 3}, "1.0"),
        ({"estimated_input_tokens": 3}, "1.1"),
        ({"billed_cost_amount": "0.01", "billed_cost_currency": "USD"}, "1.1"),
    ],
)
def test_an_event_names_1_1_only_when_it_needs_it(fields: dict[str, Any], version: str) -> None:
    text = build_event(project_id="p", request_id="r", operation="o", **fields)
    assert json.loads(text)["schema_version"] == version


def test_half_a_billed_cost_is_refused_locally() -> None:
    with pytest.raises(InvalidEvent, match="conditional_field_violation"):
        build_event(project_id="p", request_id="r", operation="o", billed_cost_amount="1")
