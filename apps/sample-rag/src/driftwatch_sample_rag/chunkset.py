"""The frozen chunking (gate condition C2, ADR-0021 D7).

A label belongs to the exact text that a person read. ``CHUNKING_ID`` names the algorithm, the
corpus and both settings; ``data/chunks.json`` holds the SHA-256 of every chunk. A test compares
all of it, so neither a changed text nor a moved source id can go unnoticed. Labelled data and
run records carry the id, and a dataset with another id is refused.
"""

import hashlib
import json
from importlib.resources import files
from typing import Any, Final

from driftwatch_sample_rag.chunking import ALGORITHM, Chunk, split_document
from driftwatch_sample_rag.corpus import corpus_version, load_documents

MAX_CHARS: Final = 1200
OVERLAP_CHARS: Final = 150
# Written out, not calculated: a change of the inputs must fail, not produce a new name.
CHUNKING_ID: Final = "ck1-502a9c2e3d73a75c"


def chunking_id(max_chars: int = MAX_CHARS, overlap_chars: int = OVERLAP_CHARS) -> str:
    """The name of one chunking of the corpus in use."""
    parts = {
        "algorithm": ALGORITHM,
        "corpus": corpus_version(),
        "max_chars": max_chars,
        "overlap": overlap_chars,
    }
    text = json.dumps(parts, sort_keys=True, separators=(",", ":"))
    return "ck1-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def frozen_chunks() -> tuple[Chunk, ...]:
    """Every chunk of the frozen chunking, in the order of the corpus."""
    return tuple(
        chunk
        for document in load_documents()
        for chunk in split_document(document, MAX_CHARS, OVERLAP_CHARS)
    )


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def recorded() -> dict[str, Any]:
    """The committed list: the id, both settings, and the hash of each chunk by source id."""
    path = files("driftwatch_sample_rag") / "data" / "chunks.json"
    value: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return value
