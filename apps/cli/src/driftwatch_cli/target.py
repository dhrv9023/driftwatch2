"""The sample application's own pipeline, in this process, as the target of an evaluation.

Its vectors stay in memory, so a run needs no container. No event and no span leaves the process:
an evaluation run is not traffic of the application.
"""

import math
from collections.abc import Sequence
from typing import Any, Final

from driftwatch_core.settings import Settings
from driftwatch_evaluations.dataset import Case
from driftwatch_evaluations.evaluators import Observation, Passage
from driftwatch_evaluations.files import value_hash
from driftwatch_providers import ModelProvider
from driftwatch_sample_rag import prompt
from driftwatch_sample_rag.chunking import Chunk
from driftwatch_sample_rag.config import RetrievalConfig
from driftwatch_sample_rag.pipeline import Pipeline
from driftwatch_sample_rag.store import Passage as Found
from driftwatch_sample_rag.telemetry import EventSender, Tracing

DETERMINISM: Final = (
    "Temperature 0 and a fixed seed. Ollama does not guarantee identical output on a GPU."
)


def parameters(settings: Settings) -> dict[str, int]:
    """The sampling parameters; temperature and seed are fixed in the provider (ADR-0019 D3)."""
    return {
        "temperature": 0,
        "seed": 42,
        "context_tokens": settings.model_context_tokens,
        "max_output_tokens": settings.model_max_output_tokens,
    }


class MemoryStore:
    """The store of the pipeline without a database: an exact search by cosine similarity."""

    def __init__(self) -> None:
        self._indexes: dict[str, list[tuple[Chunk, tuple[float, ...]]]] = {}
        self.last: tuple[Found, ...] = ()

    def forget(self) -> None:
        """An answer without a search must not show the passages of the question before."""
        self.last = ()

    def has_index(self, version: str) -> bool:
        return version in self._indexes

    def save_index(
        self, config: RetrievalConfig, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> None:
        pairs = zip(chunks, map(tuple, vectors), strict=True)
        self._indexes.setdefault(config.index_version, list(pairs))

    def search(
        self, version: str, vector: Sequence[float], top_k: int, min_similarity: float
    ) -> tuple[Found, ...]:
        own = math.hypot(*vector)

        def similarity(other: Sequence[float]) -> float:
            length = own * math.hypot(*other)
            dot = sum(a * b for a, b in zip(vector, other, strict=True))
            return dot / length if length else 0.0

        found = [
            Found(chunk.source_id, chunk.document_id, chunk.text, similarity(other))
            for chunk, other in self._indexes[version]
        ]
        found.sort(key=_nearest_first)
        self.last = tuple(p for p in found[:top_k] if p.similarity >= min_similarity)
        return self.last


def _nearest_first(passage: Found) -> tuple[float, str]:
    """The order of the real store: ties are broken by the source id."""
    return -passage.similarity, passage.source_id


class SampleTarget:
    def __init__(
        self,
        settings: Settings,
        provider: ModelProvider,
        template: prompt.Template = prompt.DEFAULT,
    ) -> None:
        self._template = template
        self._settings = settings
        self._provider = provider
        self._store = MemoryStore()
        self._tracing = Tracing(settings.model_copy(update={"trace_export": "off"}))
        sender = EventSender(settings, None)
        self._pipeline = Pipeline(
            settings, provider, self._store, self._tracing, sender, template=template
        )

    def describe(self) -> dict[str, Any]:
        """Builds the index if there is none. Raises ProviderError when a model is missing."""
        config = self._pipeline.ensure_index()
        chat = self._pipeline.identity(self._provider.chat_model)
        return {
            "application": "sample-rag",
            "provider": chat.provider,
            "model": chat.model,
            "digest": chat.digest,
            "prompt_id": self._template.prompt_id,
            "prompt_version": self._template.version,
            "prompt_sha256": value_hash([self._template.system, prompt.build_prompt("", ())]),
            "retrieval_config_version": config.version,
            "embedding_model": config.embedding.model,
            "embedding_digest": config.embedding.digest,
            "top_k": config.top_k,
            "parameters": parameters(self._settings),
            "determinism": DETERMINISM,
        }

    def observe(self, case: Case) -> Observation:
        self._store.forget()
        outcome = self._pipeline.ask(case.question)
        passages = tuple(Passage(p.source_id, p.document_id, p.text) for p in self._store.last)
        body = outcome.body
        if outcome.status != 200:
            return Observation(passages=passages, error=str(body.get("error", "internal")))
        cited = body["citations"]
        assert isinstance(cited, list)  # noqa: S101 - the pipeline's own answer
        return Observation(
            answer=str(body["answer"]),
            citations=tuple(str(item["source_id"]) for item in cited),
            passages=passages,
        )

    def close(self) -> None:
        self._tracing.shutdown()
