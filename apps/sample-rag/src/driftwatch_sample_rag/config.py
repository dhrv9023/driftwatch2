"""Version strings: what an index was built from, and how retrieval was configured (P3-7)."""

import hashlib
import json
from dataclasses import dataclass

from driftwatch_core.settings import Settings
from driftwatch_providers import ModelIdentity

from driftwatch_sample_rag.chunking import ALGORITHM
from driftwatch_sample_rag.corpus import corpus_version


@dataclass(frozen=True, slots=True)
class RetrievalConfig:
    chunk_max_chars: int
    chunk_overlap_chars: int
    top_k: int
    min_similarity: float
    embedding: ModelIdentity

    @classmethod
    def from_settings(cls, settings: Settings, embedding: ModelIdentity) -> RetrievalConfig:
        return cls(
            settings.chunk_max_chars,
            settings.chunk_overlap_chars,
            settings.retrieval_top_k,
            settings.retrieval_min_similarity_percent / 100,
            embedding,
        )

    @property
    def index_version(self) -> str:
        """Names one stored index. A different corpus, chunking or embedding model needs another."""
        return "idx1-" + _digest(self._index_parts())

    @property
    def version(self) -> str:
        """The event field ``retrieval_config_version``."""
        return "rc1-" + _digest(
            self._index_parts() | {"top_k": self.top_k, "min_similarity": self.min_similarity}
        )

    def _index_parts(self) -> dict[str, object]:
        return {
            "algorithm": ALGORITHM,
            "corpus": corpus_version(),
            "max_chars": self.chunk_max_chars,
            "overlap": self.chunk_overlap_chars,
            "provider": self.embedding.provider,
            "model": self.embedding.model,
            "digest": self.embedding.digest,
        }


def _digest(parts: dict[str, object]) -> str:
    text = json.dumps(parts, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
