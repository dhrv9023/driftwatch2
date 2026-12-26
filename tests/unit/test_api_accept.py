"""The accept path: statuses, bodies, ordering and the no-leak rule (ADR-0018 D3 to D7)."""

import asyncio
import json
import time
from functools import partial
from types import SimpleNamespace
from typing import Any

import pytest
from accept_support import TOKEN, Client, FakeQueue, event, line, make_settings, run
from driftwatch_core.errors import ErrorCode, error_registry
from driftwatch_core.redaction import redact_text


def _status(code: ErrorCode) -> int:
    status = error_registry()[code].http_status
    assert status is not None
    return status


def test_one_valid_event_is_queued_with_202(monkeypatch: pytest.MonkeyPatch) -> None:
    queue = FakeQueue()

    async def go() -> None:
        async with Client(make_settings(monkeypatch), queue) as client:
            response = await client.post("/v1/events", line())
        assert response.status_code == 202
        assert response.json() == {
            "api_version": "1",
            "state": "queued",
            "accepted": 1,
            "rejected": 0,
            "results": [{"index": 0, "state": "queued"}],
        }
        assert "x-correlation-id" in response.headers

    run(go)
    assert len(queue.entries) == 1
    assert queue.entries[0].text == line().decode()  # Exactly what was validated.


def test_the_response_never_echoes_the_event(monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> str:
        async with Client(make_settings(monkeypatch), FakeQueue()) as client:
            return (await client.post("/v1/events", line())).text

    text = run(go)
    assert event()["event_id"] not in text
    assert "processed" not in text
    assert "persisted" not in text


def test_a_batch_queues_the_good_lines_and_reports_the_bad(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    queue = FakeQueue()
    body = b"\n".join([line(), b"{not json", line(), b""]) + b"\n"
    body = body.replace(b"\n\n", b"\n")  # No blank line: that case has its own test.

    async def go() -> dict[str, object]:
        async with Client(make_settings(monkeypatch), queue) as client:
            response = await client.post("/v1/events/batch", body)
        assert response.status_code == 202
        return response.json()  # type: ignore[no-any-return]

    result = run(go)
    assert (result["accepted"], result["rejected"]) == (2, 1)
    states = [item["state"] for item in result["results"]]  # type: ignore[attr-defined]
    assert states == ["queued", "rejected", "queued"]
    assert len(queue.entries) == 2


def test_a_batch_with_a_blank_line_rejects_that_line_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def go() -> dict[str, object]:
        async with Client(make_settings(monkeypatch), FakeQueue()) as client:
            return (await client.post("/v1/events/batch", line() + b"\n\n" + line())).json()  # type: ignore[no-any-return]

    result = run(go)
    errors = result["results"][1]["errors"]  # type: ignore[index]
    assert errors[0]["code"] == "malformed_json"


def test_the_same_event_id_twice_in_a_batch_is_queued_twice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    queue = FakeQueue()

    async def go() -> None:
        async with Client(make_settings(monkeypatch), queue) as client:
            await client.post("/v1/events/batch", line() + b"\n" + line())

    run(go)
    assert len(queue.entries) == 2  # The worker's unique key makes the second a no-op.


def test_an_all_invalid_request_uses_the_registry_status(monkeypatch: pytest.MonkeyPatch) -> None:
    queue = FakeQueue()

    async def go() -> tuple[int, dict[str, object]]:
        async with Client(make_settings(monkeypatch), queue) as client:
            response = await client.post("/v1/events", line(status="nope"))
            return response.status_code, response.json()

    status, body = run(go)
    first = body["results"][0]["errors"][0]  # type: ignore[index]
    assert status == _status(ErrorCode(first["code"]))
    assert body["state"] == "rejected"
    assert queue.entries == []
    assert queue.enqueue_calls == 1  # Called with nothing; no write happens.


def test_no_error_body_holds_a_submitted_value_or_an_unknown_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "sk-live-do-not-leak"  # noqa: S105 - a marker, not a secret
    bad = event(status=secret, **{"unknown_" + "marker_key": secret})

    async def go() -> str:
        async with Client(make_settings(monkeypatch), FakeQueue()) as client:
            return (await client.post("/v1/events", json.dumps(bad).encode())).text

    text = run(go)
    assert secret not in text
    assert "marker_key" not in text


@pytest.mark.parametrize("body", [b"", b"\n"])
def test_an_empty_body_is_malformed_json(monkeypatch: pytest.MonkeyPatch, body: bytes) -> None:
    async def go() -> tuple[int, dict[str, object]]:
        async with Client(make_settings(monkeypatch), FakeQueue()) as client:
            response = await client.post("/v1/events/batch", body)
            return response.status_code, response.json()

    status, payload = run(go)
    assert status == _status(ErrorCode.MALFORMED_JSON)
    # An empty body has no events (whole-request error); one newline is one blank line (per index).
    errors: Any = payload["errors"] if body == b"" else payload["results"][0]["errors"]  # type: ignore[index]
    assert errors[0]["code"] == "malformed_json"


def test_the_batch_limit_is_enforced_before_any_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    queue = FakeQueue()
    body = b"\n".join(b"{not json" for _ in range(51))

    async def go() -> int:
        async with Client(make_settings(monkeypatch), queue) as client:
            return (await client.post("/v1/events/batch", body)).status_code

    assert run(go) == _status(ErrorCode.BATCH_TOO_LARGE)
    assert queue.enqueue_calls == 0


def test_a_body_over_the_limit_is_refused_by_content_length(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def go() -> int:
        async with Client(make_settings(monkeypatch, max_body_bytes="1024"), FakeQueue()) as client:
            return (await client.post("/v1/events", b"x" * 2000)).status_code

    assert run(go) == _status(ErrorCode.PAYLOAD_TOO_LARGE)


def test_an_event_over_the_event_limit_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> int:
        settings = make_settings(monkeypatch, max_event_bytes="1024")
        async with Client(settings, FakeQueue()) as client:
            return (await client.post("/v1/events", line(operation="x" * 2000))).status_code

    assert run(go) == _status(ErrorCode.PAYLOAD_TOO_LARGE)


@pytest.mark.parametrize("token", [None, "wrong-" + "w" * 32, ""])
def test_a_missing_or_wrong_token_is_unauthorized(
    monkeypatch: pytest.MonkeyPatch, token: str | None
) -> None:
    queue = FakeQueue()

    async def go() -> tuple[int, dict[str, object]]:
        async with Client(make_settings(monkeypatch), queue) as client:
            response = await client.post("/v1/events", line(), token=token)
            return response.status_code, response.json()

    status, body = run(go)
    assert status == _status(ErrorCode.UNAUTHORIZED)
    assert body["errors"][0]["code"] == "unauthorized"  # type: ignore[index]
    assert queue.enqueue_calls == 0
    assert TOKEN not in json.dumps(body)


def test_a_token_for_another_project_is_unauthorized_at_project_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def go() -> tuple[int, dict[str, object]]:
        async with Client(make_settings(monkeypatch), FakeQueue()) as client:
            response = await client.post("/v1/events", line(project_id="other"))
            return response.status_code, response.json()

    status, body = run(go)
    assert status == _status(ErrorCode.UNAUTHORIZED)
    assert body["results"][0]["errors"][0]["path"] == "/project_id"  # type: ignore[index]


def test_the_rate_limit_returns_429_with_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    """The limit counts per wall-clock second, so the test holds the clock still."""
    now = [1000.9]
    monkeypatch.setattr("driftwatch_api.app.time", SimpleNamespace(time=lambda: now[0]))

    async def go() -> tuple[int, str | None]:
        settings = make_settings(monkeypatch, rate_limit_events_per_second="50")
        async with Client(settings, FakeQueue()) as client:
            first = await client.post("/v1/events/batch", b"\n".join([line()] * 50))
            assert first.status_code == 202
            second = await client.post("/v1/events", line())
            now[0] = 1001.0  # The next second has its own allowance.
            assert (await client.post("/v1/events", line())).status_code == 202
            return second.status_code, second.headers.get("retry-after")

    status, retry_after = run(go)
    assert status == _status(ErrorCode.RATE_LIMITED)
    assert retry_after == "1"


def test_back_pressure_refuses_before_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    queue = FakeQueue()
    queue.depth_value = 100_000

    async def go() -> tuple[int, str | None]:
        async with Client(make_settings(monkeypatch), queue) as client:
            response = await client.post("/v1/events", line())
            return response.status_code, response.headers.get("retry-after")

    status, retry_after = run(go)
    assert status == _status(ErrorCode.BACKPRESSURE)
    assert retry_after == "1"
    assert queue.enqueue_calls == 0


def test_an_unavailable_queue_never_says_queued(monkeypatch: pytest.MonkeyPatch) -> None:
    queue = FakeQueue()
    queue.down = True

    async def go() -> tuple[int, dict[str, object]]:
        async with Client(make_settings(monkeypatch), queue) as client:
            response = await client.post("/v1/events", line())
            return response.status_code, response.json()

    status, body = run(go)
    assert status == _status(ErrorCode.QUEUE_UNAVAILABLE)
    assert body["accepted"] == 0
    assert "queued" not in json.dumps(body["errors"])


def test_a_memory_refusal_from_the_queue_is_backpressure(monkeypatch: pytest.MonkeyPatch) -> None:
    queue = FakeQueue()
    queue.full = True

    async def go() -> int:
        async with Client(make_settings(monkeypatch), queue) as client:
            return (await client.post("/v1/events", line())).status_code

    assert run(go) == _status(ErrorCode.BACKPRESSURE)


def test_readiness_states(monkeypatch: pytest.MonkeyPatch) -> None:
    queue = FakeQueue()

    async def go() -> list[tuple[int, str]]:
        seen = []
        async with Client(make_settings(monkeypatch), queue) as client:
            for redis_down, postgres_up in ((False, True), (False, False), (True, True)):
                queue.down = redis_down
                client.postgres_up = postgres_up
                import asyncio

                await asyncio.sleep(0.15)  # More than one probe interval.
                response = await client.get("/readyz")
                seen.append((response.status_code, response.json()["state"]))
            assert (await client.get("/livez")).status_code == 200
        return seen

    assert run(go) == [(200, "ready"), (200, "degraded"), (503, "not_ready")]


def test_the_accept_path_does_not_wait_for_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> int:
        async with Client(make_settings(monkeypatch), FakeQueue(), postgres_up=False) as client:
            return (await client.post("/v1/events", line())).status_code

    assert run(go) == 202


def test_a_long_error_list_is_cut_to_twenty_and_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    # Thirty citations with a wrong type: thirty errors, each at its own path.
    bad = event(content={"citations": [{"source_id": 123} for _ in range(30)]})

    async def go() -> dict[str, Any]:
        async with Client(make_settings(monkeypatch), FakeQueue()) as client:
            return (await client.post("/v1/events", json.dumps(bad).encode())).json()  # type: ignore[no-any-return]

    result = run(go)["results"][0]
    assert len(result["errors"]) == 20
    assert result["truncated"] is True
    assert result["total_errors"] == 30
    assert "123" not in json.dumps(result)  # The submitted value never appears.


def test_content_is_refused_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """Capture is off unless the project is on the allowlist (ADR-0017 G5); enforced at the API."""
    queue = FakeQueue()
    canary = "canary-content-" + "q" * 8

    async def go() -> tuple[int, str]:
        async with Client(make_settings(monkeypatch), queue) as client:
            response = await client.post("/v1/events", line(content={"input_text": canary}))
            return response.status_code, response.text

    status, text = run(go)
    assert status == _status(ErrorCode.CONTENT_CAPTURE_DISABLED)
    assert '"content_capture_disabled"' in text
    assert canary not in text
    assert queue.entries == []


def test_content_is_queued_for_an_allowlisted_project(monkeypatch: pytest.MonkeyPatch) -> None:
    queue = FakeQueue()

    async def go() -> int:
        settings = make_settings(monkeypatch, capture_allowlist=json.dumps([event()["project_id"]]))
        async with Client(settings, queue) as client:
            response = await client.post("/v1/events", line(content={"input_text": "allowed"}))
            return response.status_code

    assert run(go) == 202
    assert len(queue.entries) == 1


def test_credentials_in_captured_content_never_reach_the_queue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Redis writes its stream to disk, so the text is redacted before it is queued (P3-6)."""

    async def test() -> None:
        queue = FakeQueue()
        secret = "ghp_" + "a1B2" * 8
        settings = make_settings(monkeypatch, capture_allowlist=json.dumps([event()["project_id"]]))
        passage = {"source_id": "s#1", "text": "from someone@example.org"}
        content = {"input_text": f"my key is {secret}", "retrieved_passages": [passage]}
        clean = line(content={"input_text": "nothing to hide"})
        async with Client(settings, queue) as client:
            assert (await client.post("/v1/events", line(content=content))).status_code == 202
            assert (await client.post("/v1/events", clean)).status_code == 202
        stored = json.loads(queue.entries[0].text)["content"]
        assert stored["input_text"] == "my key is [REDACTED:api_key]"
        assert stored["retrieved_passages"][0] == {
            "source_id": "s#1",
            "text": "from [REDACTED:email]",
        }
        assert queue.entries[1].text == clean.decode()  # Untouched when nothing was found.

    run(test)


@pytest.mark.parametrize("code", [c for c, e in error_registry().items() if e.surface == "api"])
def test_every_api_code_maps_to_its_registry_status(code: ErrorCode) -> None:
    """Rule 3: the status comes from the registry, never from a second table."""
    from driftwatch_api.responses import request_rejection, status_of

    entry = error_registry()[code]
    assert status_of(code) == entry.http_status
    response = request_rejection(code)
    assert response.status_code == entry.http_status
    assert ("retry-after" in response.headers) == entry.retryable


def test_a_failed_stream_write_is_never_reported_as_queued(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rule 6: 202 only after the stream write has returned. Here every check passes and only
    the write itself fails."""
    queue = FakeQueue()
    queue.write_down = True

    async def go() -> tuple[int, dict[str, Any]]:
        async with Client(make_settings(monkeypatch), queue) as client:
            response = await client.post("/v1/events/batch", line() + b"\n" + line())
            return response.status_code, response.json()

    status, body = run(go)
    assert queue.enqueue_calls == 1
    assert status == _status(ErrorCode.QUEUE_UNAVAILABLE)
    assert body["accepted"] == 0
    assert "results" not in body


def _with_input(text: str) -> bytes:
    return line(content={"input_text": text})


def test_the_event_limit_holds_after_redaction(monkeypatch: pytest.MonkeyPatch) -> None:
    """A marker can be longer than what it replaces (closing audit F10): limit-1, limit, limit+1."""
    secret = "://:" + "p" + "@"  # One character becomes [REDACTED:url_credentials].
    text = secret * 40
    grown = len(_with_input(redact_text(text)))
    assert grown > len(_with_input(text)) + 500

    async def go(limit: int) -> tuple[int, dict[str, Any], int]:
        queue = FakeQueue()
        settings = make_settings(
            monkeypatch,
            capture_allowlist=json.dumps([event()["project_id"]]),
            max_event_bytes=str(limit),
        )
        async with Client(settings, queue) as client:
            response = await client.post("/v1/events", _with_input(text))
        return response.status_code, response.json(), len(queue.entries)

    # The queued text is written without spaces, so measure it once with room to spare.
    queue = FakeQueue()

    async def measure() -> None:
        settings = make_settings(monkeypatch, capture_allowlist=json.dumps([event()["project_id"]]))
        async with Client(settings, queue) as client:
            await client.post("/v1/events", _with_input(text))

    run(measure)
    size = len(queue.entries[0].text.encode())
    assert size > len(_with_input(text))
    for limit, status in ((size - 1, 413), (size, 202), (size + 1, 202)):
        got, body, queued = run(partial(go, limit))
        assert (got, queued) == (status, int(status == 202))
        if status == 413:
            assert body["results"][0]["errors"][0]["code"] == "payload_too_large"


def test_a_slow_check_does_not_block_the_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    """Validation and redaction run beside the loop (closing audit F10)."""
    from driftwatch_api import intake

    def slow(*_: object) -> tuple[str, str]:
        time.sleep(0.5)
        return "id", "{}"

    monkeypatch.setattr(intake, "_check_line", slow)

    async def go() -> tuple[int, float]:
        async with Client(make_settings(monkeypatch), FakeQueue()) as client:
            waiting = asyncio.create_task(client.post("/v1/events", line()))
            await asyncio.sleep(0.05)
            began = time.perf_counter()
            await client.get("/livez")
            took = time.perf_counter() - began
            return (await waiting).status_code, took

    status, took = run(go)
    assert status == 202
    assert took < 0.3  # Blocked, it would wait about 0.45 s.


def test_a_lone_surrogate_in_content_is_refused_not_an_internal_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = _with_input("x").replace(b'"x"', b'"\\ud800 password=abcdefgh"')

    async def go() -> int:
        settings = make_settings(monkeypatch, capture_allowlist=json.dumps([event()["project_id"]]))
        async with Client(settings, FakeQueue()) as client:
            return (await client.post("/v1/events", body)).status_code

    assert run(go) in (400, 422)
