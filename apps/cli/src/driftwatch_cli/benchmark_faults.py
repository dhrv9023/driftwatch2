"""Faults for live runs: wrappers around the parts of the sample application (P7-D8).

The pipeline itself is unchanged. A wrapper does nothing until its switch is on, so healthy and
faulty requests take the same way through the same objects.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from driftwatch_providers import ChatResult, EmbeddingResult, ModelIdentity, ModelProvider, Usage
from driftwatch_providers.base import Purpose
from driftwatch_sample_rag.chunking import Chunk
from driftwatch_sample_rag.config import RetrievalConfig
from driftwatch_sample_rag.store import Passage, Store


@dataclass(slots=True)
class Switch:
    """What is wrong at the moment. The default is: nothing."""

    delay_ms: float = 0.0
    token_factor: float = 1.0
    # The vector whose passages are given in place of those of the question that was asked.
    other_vector: tuple[float, ...] | None = None

    def off(self) -> None:
        self.delay_ms, self.token_factor, self.other_vector = 0.0, 1.0, None


class FaultyProvider:
    """Adds time to each chat call, or reports more tokens than there were."""

    def __init__(
        self, inner: ModelProvider, switch: Switch, sleep: Callable[[float], None] = time.sleep
    ) -> None:
        self._inner, self._switch, self._sleep = inner, switch, sleep

    @property
    def name(self) -> str:
        return self._inner.name

    @property
    def chat_model(self) -> str:
        return self._inner.chat_model

    @property
    def embedding_model(self) -> str:
        return self._inner.embedding_model

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        if self._switch.delay_ms:
            self._sleep(self._switch.delay_ms / 1000)
        result = self._inner.chat(system, user, schema)
        factor = self._switch.token_factor
        if factor == 1.0:
            return result
        usage = result.usage
        return replace(
            result,
            usage=Usage(_times(usage.input_tokens, factor), _times(usage.output_tokens, factor)),
        )

    def embed(self, texts: Sequence[str], purpose: Purpose) -> EmbeddingResult:
        return self._inner.embed(texts, purpose)

    def identity(self, model: str) -> ModelIdentity:
        return self._inner.identity(model)

    def runtime(self) -> str | None:
        return self._inner.runtime()

    def close(self) -> None:
        self._inner.close()


def _times(count: int | None, factor: float) -> int | None:
    return None if count is None else round(count * factor)  # Unknown stays unknown.


class FaultyStore:
    """Searches for another question than the one that was asked."""

    def __init__(self, inner: Store, switch: Switch) -> None:
        self._inner, self._switch = inner, switch

    def has_index(self, version: str) -> bool:
        return self._inner.has_index(version)

    def save_index(
        self, config: RetrievalConfig, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> None:
        self._inner.save_index(config, chunks, vectors)

    def search(
        self, version: str, vector: Sequence[float], top_k: int, min_similarity: float
    ) -> tuple[Passage, ...]:
        wanted = vector if self._switch.other_vector is None else self._switch.other_vector
        return self._inner.search(version, wanted, top_k, min_similarity)
