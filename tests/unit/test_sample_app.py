"""The sample application: one question from HTTP to answer, spans and events (P3-1 to P3-6)."""

import asyncio
import json
import threading
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any, get_args

import pytest
from driftwatch_core.events import ErrorType
from driftwatch_core.validation import validate_json_text
from driftwatch_providers import (
    ChatResult,
    EmbeddingResult,
    ModelIdentity,
    ProviderError,
    StubProvider,
    Usage,
)
from driftwatch_providers.base import Purpose
from driftwatch_sample_rag import mapping, prompt
from driftwatch_sample_rag.app import MAX_BODY_BYTES, MAX_QUESTION_CHARS, create_app
from driftwatch_sample_rag.main import build
from driftwatch_sample_rag.pipeline import NOT_FOUND
from driftwatch_sample_rag.telemetry import Tracing
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from pydantic import SecretStr
from sample_support import Http, SampleRig

QUESTION = "How long does Prometheus keep samples by default?"
MARKER = "zebra-7731"  # A word that is in no document.
SPANS = {
    "POST /v1/ask",
    "retrieval",
    "embeddings stub-embedding",
    "prompt_construction",
    "chat stub-chat",
    "response_completion",
}


def _everything_outside_the_answer(rig: SampleRig, logs: str) -> str:
    spans = "".join(span.to_json() for span in rig.spans().values())
    return spans + json.dumps(rig.events) + logs


# ----- one question


def test_an_answer_names_its_sources_and_versions() -> None:
    rig = SampleRig()
    response = rig.ask(QUESTION)
    body = response.json()
    assert response.status_code == 200
    assert response.headers["X-Request-Id"] == body["request_id"]
    assert len(body["retrieved"]) == 4
    assert body["citations"][0]["source_id"] == body["retrieved"][0]["source_id"]
    assert body["model"] == {"provider": "stub", "model": "stub-chat", "digest": "stub-1"}
    assert body["prompt_version"] == prompt.VERSION
    assert body["retrieval_config_version"].startswith("rc1-")


def test_one_question_gives_one_connected_trace() -> None:
    rig = SampleRig()
    body = rig.ask(QUESTION).json()
    spans = rig.spans()
    assert set(spans) == SPANS
    contexts = {name: span.get_span_context() for name, span in spans.items()}
    assert {f"{c.trace_id:032x}" for c in contexts.values() if c} == {body["trace_id"]}
    parents = {
        name: next(
            (n for n, c in contexts.items() if c and s.parent and c.span_id == s.parent.span_id),
            None,
        )
        for name, s in spans.items()
    }
    assert parents == {
        "POST /v1/ask": None,
        "retrieval": "POST /v1/ask",
        "embeddings stub-embedding": "retrieval",
        "prompt_construction": "POST /v1/ask",
        "chat stub-chat": "POST /v1/ask",
        "response_completion": "POST /v1/ask",
    }
    for span in spans.values():
        assert (span.attributes or {})[mapping.REQUEST_ID] == body["request_id"]


def test_three_valid_events_share_the_ids_of_their_spans() -> None:
    rig = SampleRig()
    body = rig.ask(QUESTION).json()
    spans = rig.spans()
    assert len(rig.events) == 3
    for event_type, span_name in (
        ("request", "POST /v1/ask"),
        ("retrieval", "retrieval"),
        ("model_invocation", "chat stub-chat"),
    ):
        event = rig.event(event_type)
        context = spans[span_name].get_span_context()
        assert context is not None
        assert validate_json_text(json.dumps(event)).valid
        assert event["span_id"] == f"{context.span_id:016x}"
        assert event["trace_id"] == body["trace_id"]
        assert event["request_id"] == body["request_id"]
        assert event["status"] == "success"
    call = rig.event("model_invocation")
    assert call["total_tokens"] == call["input_tokens"] + call["output_tokens"]
    assert (call["model_id"], call["model_version"]) == ("stub-chat", "stub-1")
    assert (call["prompt_id"], call["prompt_version"]) == (prompt.PROMPT_ID, prompt.VERSION)
    found = rig.event("retrieval")
    assert found["retrieval_config_version"] == body["retrieval_config_version"]
    assert [c["source_id"] for c in found["content"]["citations"]] == [
        p["source_id"] for p in body["retrieved"]
    ]


def test_the_callers_trace_is_continued() -> None:
    rig = SampleRig()
    header = f"00-{'a' * 32}-{'b' * 16}-01"
    assert rig.ask(QUESTION, {"traceparent": header}).json()["trace_id"] == "a" * 32
    assert rig.event("request")["parent_span_id"] == "b" * 16


@pytest.mark.parametrize("header", ["", "nonsense", f"00-{'0' * 32}-{'0' * 16}-01"])
def test_a_wrong_trace_header_starts_a_new_trace(header: str) -> None:
    rig = SampleRig()
    response = rig.ask(QUESTION, {"traceparent": header})
    assert response.status_code == 200
    assert int(response.json()["trace_id"], 16) != 0


def test_the_callers_tracestate_is_ignored() -> None:
    """It is free text, and it would reach the trace store (audit F7)."""
    rig = SampleRig()
    header = f"00-{'a' * 32}-{'b' * 16}-01"
    answer = rig.ask(QUESTION, {"traceparent": header, "tracestate": f"vendor={MARKER}"}).json()
    assert answer["trace_id"] == "a" * 32
    for span in rig.spans().values():
        context = span.get_span_context()
        assert context is not None
        assert not context.trace_state
        assert MARKER not in span.to_json()


def test_no_passage_means_no_model_call() -> None:
    rig = SampleRig(retrieval_min_similarity_percent=100)
    body = rig.ask(QUESTION).json()
    assert (body["answer"], body["citations"], body["model"]) == (NOT_FOUND, [], None)
    assert {e["event_type"] for e in rig.events} == {"request", "retrieval"}
    assert rig.event("retrieval")["attributes"]["passages_returned"] == 0


def test_a_citation_that_was_not_retrieved_is_dropped_and_counted() -> None:
    answer = json.dumps({"answer": "x", "citations": ["prom/invented.md#1"]})
    rig = SampleRig(StubProvider(answer=answer))
    assert rig.ask(QUESTION).json()["citations"] == []
    completion = rig.spans()["response_completion"].attributes or {}
    assert completion[mapping.UNKNOWN_CITATIONS] == 1


def test_questions_in_other_scripts_and_at_the_limit_are_answered() -> None:
    rig = SampleRig()
    for question in ("数据保留多久 \U0001f600", "é" * MAX_QUESTION_CHARS):
        assert rig.ask(question).status_code == 200


def test_first_questions_at_the_same_time_build_one_index() -> None:
    rig = SampleRig()
    start = threading.Barrier(4)

    def ask(_: int) -> int:
        start.wait(5)
        return rig.pipeline.ask(QUESTION).status

    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(ask, range(4))) == [200] * 4
    assert rig.store.saves == 1


# ----- content stays inside (P3-6)


def test_capture_off_leaves_no_text_anywhere(capfd: pytest.CaptureFixture[str]) -> None:
    rig = SampleRig()
    question = f"{MARKER} {QUESTION}"
    answer = rig.ask(question).json()["answer"]
    assert len(answer) > 20
    out = capfd.readouterr()
    rest = _everything_outside_the_answer(rig, out.out + out.err)
    assert MARKER not in rest
    assert answer[:30] not in rest
    for event in rig.events:
        assert set(event.get("content", {})) <= {"citations"}


def test_capture_on_puts_redacted_text_in_the_request_event_only(
    capfd: pytest.CaptureFixture[str],
) -> None:
    secret = "sk-" + "a1" * 12
    rig = SampleRig(capture_allowlist=("sample-rag",))
    rig.ask(f"{MARKER} mail me@example.org with {secret}: {QUESTION}")
    content = rig.event("request")["content"]
    assert content["input_text"].startswith(
        f"{MARKER} mail [REDACTED:email] with [REDACTED:api_key]"
    )
    assert content["output_text"]
    assert len(content["retrieved_passages"]) == 4
    for other in ("retrieval", "model_invocation"):
        assert MARKER not in json.dumps(rig.event(other))
    out = capfd.readouterr()
    spans = "".join(span.to_json() for span in rig.spans().values())
    assert MARKER not in spans + out.out + out.err
    assert secret not in json.dumps(rig.events)


def _event_size(limit: int) -> tuple[dict[str, Any], int]:
    rig = SampleRig(
        StubProvider(answer='{"answer": "' + "é" * 3000 + '", "citations": []}'),
        capture_allowlist=("sample-rag",),
        max_event_bytes=limit,
    )
    assert rig.ask(QUESTION).status_code == 200
    assert len(rig.events) == 3  # Never lost: neither this event nor the two others.
    event = rig.event("request")
    text = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
    return event, len(text.encode("utf-8"))


def test_content_that_is_too_large_is_left_out_and_the_event_is_kept() -> None:
    """At the limit, and one byte above it (register row "oversized captured content")."""
    whole, size = _event_size(262_144)
    assert whole["content"]["output_text"] == "é" * 3000
    assert "content_omitted" not in whole.get("attributes", {})
    # The duration's digits differ between runs, so the exact limit is tried on the text itself.
    small, _ = _event_size(size - 200)
    assert small["attributes"]["content_omitted"] is True
    assert set(small.get("content", {})) <= {"citations"}
    assert small["request_id"].startswith("req-")


@pytest.mark.parametrize(("spare", "kept"), [(1, True), (0, True), (-1, False)])
def test_the_limit_is_exact(spare: int, kept: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    rig = SampleRig(capture_allowlist=("sample-rag",))
    limit = rig.settings.max_event_bytes
    sizes: list[int] = []

    def built(*_: object) -> str:
        sizes.append(1)
        return "é" * ((limit - spare) // 2) + "x" * ((limit - spare) % 2)

    monkeypatch.setattr(rig.sender, "_built", built)
    with rig.tracing.step("s") as step:
        pass
    names = {"event_type": "request", "operation": "o", "request_id": "r"}
    rig.sender.event(step, **names, content={"input_text": "x"})
    assert len(sizes) == (1 if kept else 2)


def test_capture_for_another_project_is_not_capture_for_this_one() -> None:
    rig = SampleRig(capture_allowlist=("other-project",))
    rig.ask(f"{MARKER} {QUESTION}")
    assert MARKER not in json.dumps(rig.events)


def test_a_span_refuses_a_name_outside_the_mapping() -> None:
    rig = SampleRig()
    with rig.tracing.step("x") as step, pytest.raises(ValueError, match="not allowed"):
        step.set("gen_ai.input.messages", "text")


# ----- failures (P3-5)

STATUS = {"timeout": 504, "unavailable": 503, "model_not_installed": 503}


@pytest.mark.parametrize("kind", get_args(ErrorType))
def test_a_model_failure_is_visible_in_the_answer_the_trace_and_the_events(kind: Any) -> None:
    rig = SampleRig(StubProvider(failure=ProviderError(kind, "stub-chat", "planned failure")))
    response = rig.ask(QUESTION)
    body = response.json()
    assert response.status_code == STATUS.get(kind, 502)
    assert "answer" not in body
    status = "timeout" if kind == "timeout" else "error"
    for event_type in ("request", "model_invocation"):
        event = rig.event(event_type)
        assert (event["status"], event["error_type"]) == (status, kind)
        assert (event["request_id"], event["trace_id"]) == (body["request_id"], body["trace_id"])
    assert rig.event("retrieval")["status"] == "success"
    for name in ("POST /v1/ask", "chat stub-chat"):
        span = rig.spans()[name]
        assert (span.attributes or {})[mapping.ERROR_TYPE] == kind
        assert not span.status.is_ok
        assert span.status.description is None
        assert not span.events  # A recorded exception could quote text.


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not json",
        "[]",
        '{"answer": ""}',
        '{"answer": 1, "citations": []}',
        "[" * 5000,
        f'{{"answer": "{MARKER}", "citations": [1]}}',
        f'{{"answer": "{MARKER}',
        f'{{"answer": "{MARKER} \\ud800", "citations": []}}',  # Half a character (audit F2).
        f'{{"answer": "{MARKER} \\u0000", "citations": []}}',
        f'{{"answer": "{MARKER}", "citations": ["\\udfff"]}}',
    ],
)
def test_a_malformed_answer_is_an_error_that_does_not_quote_it(
    text: str, capfd: pytest.CaptureFixture[str]
) -> None:
    rig = SampleRig(StubProvider(answer=text))
    response = rig.ask(QUESTION)
    assert response.status_code == 502
    assert response.json()["error"] == "model_other"
    out = capfd.readouterr()
    rest = response.text + _everything_outside_the_answer(rig, out.out + out.err)
    assert MARKER not in rest
    # The call did happen, so its tokens are still reported.
    assert rig.event("model_invocation")["input_tokens"] > 0


class NoCounts(StubProvider):
    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        text = super().chat(system, user, schema).text
        return ChatResult(text, Usage(None, None), None)


def test_unknown_token_counts_are_left_out_not_zero() -> None:
    rig = SampleRig(NoCounts())
    assert rig.ask(QUESTION).status_code == 200
    call = rig.event("model_invocation")
    assert call.get("input_tokens") is call.get("output_tokens") is call.get("total_tokens") is None


class NoEmbeddings(StubProvider):
    def embed(self, texts: Any, purpose: Any) -> EmbeddingResult:
        raise ProviderError("unavailable", self.embedding_model, "no answer")


def test_a_failed_embedding_fails_the_retrieval_without_a_model_call() -> None:
    rig = SampleRig(NoEmbeddings())
    assert rig.ask(QUESTION).status_code == 503
    assert rig.event("retrieval")["error_type"] == "unavailable"
    assert not [e for e in rig.events if e["event_type"] == "model_invocation"]


def test_a_database_outage_is_reported_and_ends() -> None:
    rig = SampleRig()
    rig.store.down = True
    response = rig.ask(QUESTION)
    assert (response.status_code, response.json()["error"]) == (503, "store_unavailable")
    assert rig.client.get("/readyz").status_code == 503
    rig.store.down = False
    assert rig.ask(QUESTION).status_code == 200


class Broken(StubProvider):
    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        raise RuntimeError(MARKER)


def test_an_unexpected_error_is_internal_and_not_quoted(
    capfd: pytest.CaptureFixture[str],
) -> None:
    rig = SampleRig(Broken())
    response = rig.ask(QUESTION)
    assert (response.status_code, response.json()["error"]) == (500, "internal")
    out = capfd.readouterr()
    assert MARKER not in response.text + _everything_outside_the_answer(rig, out.out + out.err)


# ----- DriftWatch or the collector is away (D13)


@pytest.mark.parametrize("status", [401, 429, 503])
def test_an_answer_does_not_depend_on_driftwatch(status: int) -> None:
    rig = SampleRig()
    rig.api_status = status
    assert rig.ask(QUESTION).status_code == 200
    ready = rig.client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json()["state"] == "degraded"
    assert ready.json()["events"] == {"queued": 0, "failed": 3}
    rig.api_status = 202
    rig.ask(QUESTION)
    assert rig.client.get("/readyz").json()["state"] == "ready"


class BrokenExporter(SpanExporter):
    def export(self, spans: Any) -> SpanExportResult:
        return SpanExportResult.FAILURE


def test_an_answer_does_not_depend_on_the_collector() -> None:
    rig = SampleRig()
    rig.pipeline._tracing = Tracing(rig.settings, BrokenExporter())
    assert rig.ask(QUESTION).status_code == 200
    assert len(rig.events) == 3


# ----- HTTP input


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"no",
        b"[]",
        b"{}",
        b'{"question": ""}',
        b'{"question": "  "}',
        b'{"question": 1}',
        b'{"question": "a\\u0000b"}',
        b'{"question": "\\ud800"}',
        b'{"question": "a", "model": "b"}',
        b"\xff",
        b"[" * 9000,
        json.dumps({"question": MARKER * 200}).encode(),
    ],
)
def test_a_wrong_question_is_refused_without_quoting_it(
    body: bytes, capfd: pytest.CaptureFixture[str]
) -> None:
    rig = SampleRig()
    response = rig.client.post("/v1/ask", content=body)
    assert (response.status_code, response.json()["error"]) == (422, "invalid_question")
    out = capfd.readouterr()
    assert MARKER not in response.text + out.out + out.err
    assert rig.events == []


def test_a_large_body_is_refused() -> None:
    response = SampleRig().client.post("/v1/ask", content=b"x" * (MAX_BODY_BYTES + 1))
    assert (response.status_code, response.json()["error"]) == (413, "body_too_large")


def test_livez_and_readyz() -> None:
    rig = SampleRig()
    assert rig.client.get("/livez").json() == {"state": "alive"}
    assert rig.client.get("/readyz").json() == {
        "state": "ready",
        "model": "ok",
        "index": "ok",
        "events": {"queued": 0, "failed": 0},
    }


class SlowToLoad(StubProvider):
    """An embedding model that is still being loaded."""

    def __init__(self) -> None:
        super().__init__()
        self.asked, self.loaded = threading.Event(), threading.Event()

    def embed(self, texts: Sequence[str], purpose: Purpose) -> EmbeddingResult:
        self.asked.set()
        assert self.loaded.wait(10)
        return super().embed(texts, purpose)


def test_the_service_is_alive_while_a_slow_model_builds_the_index() -> None:
    provider = SlowToLoad()
    rig = SampleRig(provider)
    app = create_app(rig.pipeline, rig.sender)
    client = Http(app)

    async def start_and_stop() -> None:
        async with app.router.lifespan_context(app):  # Must not wait for the model.
            assert await asyncio.to_thread(provider.asked.wait, 10)
            assert (await asyncio.to_thread(client.get, "/livez")).status_code == 200
            building = await asyncio.to_thread(client.get, "/readyz")
            assert building.status_code == 503
            assert building.json()["index"] == "building"
            provider.loaded.set()
            # A question asked meanwhile waits for the index instead of failing or building twice.
            answer = await asyncio.to_thread(client.post, "/v1/ask", json={"question": QUESTION})
            assert answer.status_code == 200

    asyncio.run(start_and_stop())
    assert client.get("/readyz").json()["state"] == "ready"
    assert rig.store.saves == 1


# ----- versions and assembly


class Moving(StubProvider):
    digest = "one"

    def identity(self, model: str) -> ModelIdentity:
        return ModelIdentity(self.name, model, self.digest)


def test_new_embedding_weights_under_the_same_tag_give_a_new_index() -> None:
    provider = Moving()
    rig = SampleRig(provider)
    now = [0.0]
    rig.pipeline._clock = lambda: now[0]
    first = rig.ask(QUESTION).json()["retrieval_config_version"]
    provider.digest = "two"
    assert rig.ask(QUESTION).json()["retrieval_config_version"] == first  # Cached for a minute.
    now[0] = 61.0
    assert rig.ask(QUESTION).json()["retrieval_config_version"] != first
    assert len(rig.store.indexes) == 2


def test_the_service_does_not_start_without_its_token() -> None:
    rig = SampleRig(database_password=SecretStr("p" * 20))
    with pytest.raises(Exception, match=r"(?i)sample_api_token"):
        build(rig.settings)
