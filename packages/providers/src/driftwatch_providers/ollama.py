"""Ollama through its native API (ADR-0010, ADR-0019 D2 to D5).

The native API is used because it reports the model's digest. No request or answer text is put in
an error or a log. ``trust_env=False``: a proxy variable must not route prompts off this machine.
"""

import math
from collections.abc import Sequence
from typing import Any, Final, NoReturn

import httpx

from driftwatch_providers.base import (
    ChatResult,
    EmbeddingResult,
    ModelIdentity,
    ProviderError,
    Purpose,
    Usage,
)

_MAX_OUTPUT_CHARS: Final = 200_000
_KEEP_ALIVE: Final = "10m"
# Models trained with a task prefix. It belongs here: applications must not know it.
_PREFIXES: Final[dict[str, dict[Purpose, str]]] = {
    "nomic-embed-text": {"document": "search_document: ", "query": "search_query: "},
}


class OllamaProvider:
    name = "ollama"

    def __init__(
        self,
        url: str,
        *,
        chat_model: str,
        embedding_model: str,
        timeout_s: float,
        context_tokens: int,
        max_output_tokens: int,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.chat_model = chat_model
        self.embedding_model = embedding_model
        self._options = {
            "num_ctx": context_tokens,
            "num_predict": max_output_tokens,
            "temperature": 0,
            "seed": 42,
        }
        # A refused connection should fail at once; generation may take the whole timeout.
        timeout = httpx.Timeout(timeout_s, connect=min(timeout_s, 5.0))
        self._http = httpx.Client(
            base_url=url, timeout=timeout, transport=transport, trust_env=False
        )

    def close(self) -> None:
        self._http.close()

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        reply = self._call(
            "POST",
            "/api/chat",
            self.chat_model,
            {
                "model": self.chat_model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "format": schema,
                "stream": False,
                "keep_alive": _KEEP_ALIVE,
                "options": self._options,
            },
        )
        message = reply.get("message")
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str):
            _malformed(self.chat_model)
        if not text.strip():
            raise ProviderError("other", self.chat_model, "the model returned an empty answer")
        if len(text) > _MAX_OUTPUT_CHARS:
            raise ProviderError("other", self.chat_model, "the answer is too long")
        reason = reply.get("done_reason")
        usage = Usage(_count(reply, "prompt_eval_count"), _count(reply, "eval_count"))
        return ChatResult(text, usage, reason if isinstance(reason, str) else None)

    def embed(self, texts: Sequence[str], purpose: Purpose) -> EmbeddingResult:
        prefix = _PREFIXES.get(self.embedding_model.partition(":")[0], {}).get(purpose, "")
        reply = self._call(
            "POST",
            "/api/embed",
            self.embedding_model,
            {
                "model": self.embedding_model,
                "input": [prefix + text for text in texts],
                "truncate": False,  # A text that does not fit is an error, not a silent cut.
                "keep_alive": _KEEP_ALIVE,
            },
        )
        return EmbeddingResult(
            _vectors(reply.get("embeddings"), len(texts), self.embedding_model),
            Usage(_count(reply, "prompt_eval_count")),
        )

    def identity(self, model: str) -> ModelIdentity:
        wanted = model if ":" in model else f"{model}:latest"
        listed = self._call("GET", "/api/tags", model).get("models")
        for item in listed if isinstance(listed, list) else []:
            if isinstance(item, dict) and item.get("name") == wanted:
                digest = item.get("digest")
                shown = self._call("POST", "/api/show", model, {"model": model})
                found = shown.get("capabilities")
                return ModelIdentity(
                    self.name,
                    model,
                    digest if isinstance(digest, str) and digest else None,
                    frozenset(map(str, found)) if isinstance(found, list) else frozenset(),
                )
        raise ProviderError("model_not_installed", model, "run `ollama pull` for this model")

    def runtime(self) -> str | None:
        version = self._call("GET", "/api/version", self.chat_model).get("version")
        return version if isinstance(version, str) and 0 < len(version) <= 200 else None

    def _call(
        self, method: str, path: str, model: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        # The errors are raised outside the handlers: an httpx error can quote the request.
        failure: ProviderError | None = None
        response: httpx.Response | None = None
        try:
            response = self._http.request(method, path, json=body)
        # The order matters: each is a kind of one further down (P5-F14).
        except httpx.ConnectTimeout:  # Nobody took the call; the model was never asked.
            failure = ProviderError("unavailable", model, "Ollama cannot be reached")
        except httpx.TimeoutException:
            failure = ProviderError("timeout", model, "no answer within the time limit")
        except httpx.TransportError:
            failure = ProviderError("unavailable", model, "Ollama cannot be reached")
        except httpx.InvalidURL:
            failure = ProviderError("invalid_request", model, "the address of Ollama is not a URL")
        except httpx.HTTPError:  # DecodingError and TooManyRedirects: an answer, but not one.
            failure = ProviderError("other", model, "the reply cannot be read")
        if response is None:
            assert failure is not None  # noqa: S101 - one of the two is always set
            raise failure
        if response.status_code != httpx.codes.OK:
            raise _from_status(response.status_code, path, model)
        try:
            value = response.json()
        except ValueError:
            value = None
        if not isinstance(value, dict):
            _malformed(model)
        return value


def _from_status(status: int, path: str, model: str) -> ProviderError:
    if status == httpx.codes.NOT_FOUND and path != "/api/tags":
        return ProviderError("model_not_installed", model, "run `ollama pull` for this model")
    if status in (httpx.codes.TOO_MANY_REQUESTS, httpx.codes.SERVICE_UNAVAILABLE):
        return ProviderError("unavailable", model, "Ollama is busy")
    if status < 500:
        return ProviderError("invalid_request", model, f"Ollama refused the request ({status})")
    # Out of GPU or system memory, or a crashed runner, arrives as a 500.
    return ProviderError("internal", model, f"Ollama failed ({status})")


def _malformed(model: str) -> NoReturn:
    raise ProviderError("other", model, "the reply does not have the expected form") from None


def _count(reply: dict[str, Any], name: str) -> int | None:
    value = reply.get(name)
    return value if type(value) is int and value >= 0 else None


def _vectors(value: object, expected: int, model: str) -> tuple[tuple[float, ...], ...]:
    if not isinstance(value, list) or len(value) != expected:
        _malformed(model)
    vectors = []
    for row in value:
        if not isinstance(row, list) or not row or len(row) != len(value[0]):
            _malformed(model)
        if any(type(x) not in (int, float) or not math.isfinite(x) for x in row):
            _malformed(model)
        vectors.append(tuple(float(x) for x in row))
    return tuple(vectors)
