"""The provider interface: stub, Ollama over a mock transport, normalised errors (P3-4, P3-5)."""

import json
import math
import secrets
import socket
import traceback
from collections.abc import Callable
from typing import Any, get_args

import httpx
import pytest
from driftwatch_core.events import ErrorType
from driftwatch_core.settings import Settings
from driftwatch_providers import (
    ModelProvider,
    OllamaProvider,
    ProviderError,
    StubProvider,
    Usage,
    make_provider,
)

SCHEMA: dict[str, Any] = {"type": "object"}
Handler = Callable[[httpx.Request], httpx.Response]


def _ollama(handler: Handler, embedding_model: str = "nomic-embed-text:v1.5") -> OllamaProvider:
    return OllamaProvider(
        "http://127.0.0.1:11434",
        chat_model="chat:1b",
        embedding_model=embedding_model,
        timeout_s=1.0,
        context_tokens=4096,
        max_output_tokens=64,
        transport=httpx.MockTransport(handler),
    )


def _reply(value: Any, status: int = 200) -> Handler:
    return lambda request: httpx.Response(status, json=value)


def _chat_error(handler: Handler) -> ProviderError:
    with pytest.raises(ProviderError) as caught:
        _ollama(handler).chat("s", "u", SCHEMA)
    return caught.value


# ----- stub


def test_the_stub_is_deterministic_and_needs_nothing() -> None:
    prompt = '<passage id="prom/a#1">\nRetention is\n15 days.\n</passage>\nQuestion'
    first, second = StubProvider(), StubProvider()
    assert first.chat("s", prompt, SCHEMA) == second.chat("s", prompt, SCHEMA)
    assert json.loads(first.chat("s", prompt, SCHEMA).text) == {
        "answer": "Retention is 15 days.",
        "citations": ["prom/a#1"],
    }
    assert first.embed(["a b", "c"], "query") == second.embed(["a b", "c"], "document")


def test_stub_vectors_are_unit_length_and_similar_for_shared_words() -> None:
    texts = ["storage retention time", "retention time of storage", "alert rules", "", "質問 é"]
    vectors = StubProvider().embed(texts, "document").vectors
    assert all(math.isclose(math.hypot(*v), 1.0) for v in vectors)

    def cosine(a: int, b: int) -> float:
        return sum(x * y for x, y in zip(vectors[a], vectors[b], strict=True))

    assert cosine(0, 1) > 0.8 > cosine(0, 2)


@pytest.mark.parametrize("kind", get_args(ErrorType))
def test_the_stub_can_fail_with_every_contract_error_type(kind: ErrorType) -> None:
    with pytest.raises(ProviderError) as caught:
        StubProvider(failure=ProviderError(kind, "m", "test")).chat("s", "u", SCHEMA)
    assert caught.value.kind == kind


def test_the_stub_does_not_know_other_models() -> None:
    stub = StubProvider()
    assert stub.identity("stub-chat").digest == "stub-1"
    with pytest.raises(ProviderError) as caught:
        stub.identity("granite4:3b")
    assert caught.value.kind == "model_not_installed"


# ----- Ollama: requests


def test_a_chat_request_is_bounded_and_repeatable() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "message": {"content": '{"answer": "é"}'},
                "prompt_eval_count": 12,
                "eval_count": 3,
                "done_reason": "stop",
            },
        )

    result = _ollama(handler).chat("sys", "질문", SCHEMA)
    assert (result.text, result.usage) == ('{"answer": "é"}', Usage(12, 3))
    assert result.finish_reason == "stop"
    body = seen[0]
    assert body["stream"] is False and body["format"] == SCHEMA
    assert body["options"] == {"num_ctx": 4096, "num_predict": 64, "temperature": 0, "seed": 42}
    assert [m["content"] for m in body["messages"]] == ["sys", "질문"]


@pytest.mark.parametrize("bad", [None, -1, 1.5, "7", True])
def test_unreported_usage_is_unknown_not_zero(bad: object) -> None:
    result = _ollama(_reply({"message": {"content": "{}"}, "eval_count": bad})).chat("s", "u", {})
    assert result.usage == Usage(None, None)


def test_the_embedding_prefix_depends_on_the_model_and_purpose() -> None:
    sent: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body)
        return httpx.Response(200, json={"embeddings": [[1, 0.5]] * len(body["input"])})

    provider = _ollama(handler)
    assert provider.embed(["a", "b"], "document").vectors == ((1.0, 0.5), (1.0, 0.5))
    provider.embed(["q"], "query")
    _ollama(handler, "all-minilm:l6-v2").embed(["q"], "query")
    assert [body["input"] for body in sent] == [
        ["search_document: a", "search_document: b"],
        ["search_query: q"],
        ["q"],
    ]
    assert all(body["truncate"] is False for body in sent)


def test_identity_reports_tag_digest_and_capabilities() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            models = [{"name": "other:1b", "digest": "x"}, {"name": "phi:latest", "digest": "abc"}]
            return httpx.Response(200, json={"models": models})
        return httpx.Response(200, json={"capabilities": ["completion", "tools"]})

    provider = _ollama(handler)
    found = provider.identity("phi")  # No tag means :latest, as in Ollama.
    assert (found.provider, found.model, found.digest) == ("ollama", "phi", "abc")
    assert found.capabilities == {"completion", "tools"}
    with pytest.raises(ProviderError) as caught:
        provider.identity("phi:3b")
    assert caught.value.kind == "model_not_installed"
    assert "ollama pull" in str(caught.value)


# ----- Ollama: failures


def _raise(error: type[httpx.TransportError]) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error("quoted request text", request=request)

    return handler


@pytest.mark.parametrize(
    ("handler", "kind"),
    [
        (_raise(httpx.ReadTimeout), "timeout"),
        (_raise(httpx.ConnectTimeout), "unavailable"),
        (_raise(httpx.ConnectError), "unavailable"),
        (_raise(httpx.RemoteProtocolError), "unavailable"),
        (_raise(httpx.ReadError), "unavailable"),
        (_reply({"error": "model 'chat:1b' not found"}, 404), "model_not_installed"),
        (_reply({"error": "bad"}, 400), "invalid_request"),
        (_reply({"error": "busy"}, 503), "unavailable"),
        (_reply({"error": "out of memory"}, 500), "internal"),
        (lambda request: httpx.Response(200, content=b"<html>"), "other"),
        (_reply([1]), "other"),
        (_reply({}), "other"),
        (_reply({"message": None}), "other"),
        (_reply({"message": {"content": 5}}), "other"),
        (_reply({"message": {"content": "  \n"}}), "other"),
        (_reply({"message": {"content": "x" * 200_001}}), "other"),
    ],
)
def test_every_chat_failure_is_normalised(handler: Handler, kind: str) -> None:
    error = _chat_error(handler)
    assert error.kind == kind
    assert error.model == "chat:1b"


@pytest.mark.parametrize(
    "embeddings",
    [None, [], [[1.0]], [[1.0], []], [[1.0], [1.0, 2.0]], [[1.0], ["x"]], [[1.0], [True]], [1, 2]],
)
def test_malformed_vectors_are_refused(embeddings: object) -> None:
    with pytest.raises(ProviderError) as caught:
        _ollama(_reply({"embeddings": embeddings})).embed(["a", "b"], "document")
    assert caught.value.kind == "other"


def test_a_vector_that_is_not_finite_is_refused() -> None:
    handler: Handler = lambda request: httpx.Response(200, content=b'{"embeddings": [[NaN]]}')  # noqa: E731
    with pytest.raises(ProviderError) as caught:
        _ollama(handler).embed(["a"], "document")
    assert caught.value.kind == "other"


@pytest.mark.parametrize("status", [None, 400, 404, 500])
def test_an_error_never_holds_the_prompt_or_the_reply(status: int | None) -> None:
    canary = "canary" + secrets.token_hex(12)

    def handler(request: httpx.Request) -> httpx.Response:
        if status is None:
            raise httpx.ConnectError(canary, request=request)
        return httpx.Response(status, json={"error": canary})

    with pytest.raises(ProviderError) as caught:
        _ollama(handler).chat(canary, canary, SCHEMA)
    shown = "".join(traceback.format_exception(caught.value))
    assert canary not in shown + repr(caught.value)
    assert caught.value.__context__ is None


def test_a_proxy_variable_does_not_route_prompts_elsewhere(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example.org:1")
    monkeypatch.setenv("ALL_PROXY", "http://proxy.example.org:1")
    provider = OllamaProvider(
        "http://127.0.0.1:11434",
        chat_model="c",
        embedding_model="e",
        timeout_s=1,
        context_tokens=512,
        max_output_tokens=1,
    )
    try:
        assert provider._http._mounts == {}
    finally:
        provider.close()


# ----- choice


def test_the_stub_is_the_default_and_ollama_an_explicit_choice() -> None:
    chosen: ModelProvider = make_provider(Settings())
    assert isinstance(chosen, StubProvider)
    chosen.close()
    live = make_provider(Settings(model_provider="ollama", chat_model="phi4-mini"))
    assert isinstance(live, OllamaProvider)
    assert (live.name, live.chat_model) == ("ollama", "phi4-mini")
    live.close()


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (httpx.DecodingError, "other"),
        (httpx.TooManyRedirects, "other"),
        (httpx.UnsupportedProtocol, "unavailable"),
        (httpx.ProxyError, "unavailable"),
        (httpx.WriteError, "unavailable"),
        (httpx.PoolTimeout, "timeout"),
    ],
)
def test_every_request_error_of_httpx_has_a_kind(
    error: type[httpx.RequestError], kind: str
) -> None:
    """P5-F14."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise error("secret detail", request=request)

    found = _chat_error(handler)
    assert found.kind == kind
    assert "secret detail" not in str(found)
    assert found.__cause__ is None and found.__context__ is None


def test_a_runtime_that_is_not_running_is_unavailable_with_a_short_limit() -> None:
    """Windows repeats a refused connection for about 2 s, so a short limit ends it first."""
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))  # Bound and not listening: nobody answers here.
        port = taken.getsockname()[1]
        provider = OllamaProvider(
            f"http://127.0.0.1:{port}",
            chat_model="chat:1b",
            embedding_model="embed:1b",
            timeout_s=1.0,
            context_tokens=512,
            max_output_tokens=16,
        )
        with pytest.raises(ProviderError) as caught:
            provider.chat("s", "u", {})
        provider.close()
    assert caught.value.kind == "unavailable"


def test_an_address_that_is_no_url_has_a_kind() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.InvalidURL("secret detail")

    assert _chat_error(handler).kind == "invalid_request"


def test_no_class_of_httpx_errors_is_forgotten() -> None:
    """All errors of a request are HTTPError. The rest is listed here with its reason."""
    raised = {
        name
        for name in httpx.__all__
        if isinstance(found := getattr(httpx, name), type)
        and issubclass(found, Exception)
        and not issubclass(found, httpx.HTTPError)
    }
    assert raised == {
        "InvalidURL",  # Mapped on its own.
        "CookieConflict",  # Only when a caller reads a cookie by name.
        "StreamError",  # Only when a caller streams a body; the provider never does.
        "StreamConsumed",
        "StreamClosed",
        "ResponseNotRead",
        "RequestNotRead",
    }
