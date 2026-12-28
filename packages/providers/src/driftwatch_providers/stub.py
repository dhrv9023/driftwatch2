"""The deterministic stub (ADR-0010 item 3). No model, no network, the same answer every time.

Its embeddings count hashed words, so texts that share words are similar. Its answer quotes the
start of the first passage in the prompt. Asked for a verdict, it looks for the claim word by
word in the passages: a fixed rule, not a judgement. Results made with it are labelled ``stub``.
"""

import hashlib
import json
import math
import re
from collections.abc import Sequence
from typing import Any, Final

from driftwatch_providers.base import (
    ChatResult,
    EmbeddingResult,
    ModelIdentity,
    ProviderError,
    Purpose,
    Usage,
)

DIMENSIONS: Final = 256
_WORD: Final = re.compile(r"[^\W_]+")
_PASSAGE: Final = re.compile(r'<passage id="([^"]+)">\n(.*?)\n</passage>', re.DOTALL)
_CLAIM: Final = re.compile(r"<claim>\n(.*?)\n</claim>", re.DOTALL)


class StubProvider:
    name = "stub"
    chat_model = "stub-chat"
    embedding_model = "stub-embedding"

    def __init__(self, *, failure: ProviderError | None = None, answer: str | None = None) -> None:
        """``failure`` is raised by ``chat``; ``answer`` replaces its text. Both are for tests."""
        self._failure = failure
        self._answer = answer

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        if self._failure is not None:
            raise self._failure
        passage = _PASSAGE.search(user)
        text = self._answer
        if text is None and "verdict" in schema.get("properties", {}):
            text = _verdict(user)
        elif text is None:
            answer = " ".join(passage.group(2).split())[:200] if passage else "No passage given."
            citations = [passage.group(1)] if passage else []
            text = json.dumps({"answer": answer, "citations": citations}, ensure_ascii=False)
        usage = Usage(_words(system) + _words(user), _words(text))
        return ChatResult(text, usage, "stop")

    def embed(self, texts: Sequence[str], purpose: Purpose) -> EmbeddingResult:
        return EmbeddingResult(tuple(map(_vector, texts)), Usage(sum(map(_words, texts))))

    def identity(self, model: str) -> ModelIdentity:
        kinds = {self.chat_model: "completion", self.embedding_model: "embedding"}
        if model not in kinds:
            raise ProviderError("model_not_installed", model, "the stub has no such model")
        return ModelIdentity(self.name, model, "stub-1", frozenset({kinds[model]}))

    def runtime(self) -> str | None:
        return "stub"

    def close(self) -> None:
        return None


def _verdict(user: str) -> str:
    claim = _CLAIM.search(user)
    words = _WORD.findall(claim.group(1).casefold()) if claim else []
    wanted = " ".join(words)
    found = [
        source
        for source, text in _PASSAGE.findall(user)
        if wanted and f" {wanted} " in f" {' '.join(_WORD.findall(text.casefold()))} "
    ]
    verdict = "supported" if found else "unsupported"
    return json.dumps({"verdict": verdict, "evidence": found})


def _words(text: str) -> int:
    return len(_WORD.findall(text))


def _vector(text: str) -> tuple[float, ...]:
    counts = [0.0] * DIMENSIONS
    for word in _WORD.findall(text.casefold()):
        digest = hashlib.sha256(word.encode("utf-8")).digest()
        counts[int.from_bytes(digest[:4]) % DIMENSIONS] += 1.0
    length = math.sqrt(sum(value * value for value in counts))
    if length == 0.0:  # No word at all: any fixed unit vector will do.
        return (1.0, *([0.0] * (DIMENSIONS - 1)))
    return tuple(value / length for value in counts)
