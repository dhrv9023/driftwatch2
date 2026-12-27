"""Condition C2: the chunk texts and source ids that labels refer to never change unnoticed."""

import hashlib
from dataclasses import replace

import pytest
from driftwatch_core.settings import Settings
from driftwatch_sample_rag import chunking, chunkset
from driftwatch_sample_rag.chunking import Chunk


def _listed(chunks: tuple[Chunk, ...]) -> dict[str, str]:
    return {chunk.source_id: chunkset.text_hash(chunk.text) for chunk in chunks}


def test_the_id_is_the_one_that_the_labels_carry() -> None:
    assert chunkset.chunking_id() == chunkset.CHUNKING_ID == "ck1-502a9c2e3d73a75c"
    assert chunkset.recorded()["chunking_id"] == chunkset.CHUNKING_ID


def test_every_chunk_is_the_recorded_one() -> None:
    chunks = chunkset.frozen_chunks()
    record = chunkset.recorded()
    assert _listed(chunks) == record["chunks"]
    assert list(_listed(chunks)) == list(record["chunks"])
    assert len(chunks) == len(record["chunks"]) == 137


def test_the_recorded_list_itself_is_unchanged() -> None:
    lines = "\n".join(f"{k} {v}" for k, v in chunkset.recorded()["chunks"].items())
    assert hashlib.sha256(lines.encode()).hexdigest() == (
        "9ba275551a16619e170a110015f0d431536466b6d5419c8caedc807882177434"
    )


def test_the_defaults_of_the_application_are_the_frozen_settings() -> None:
    settings = Settings()
    assert settings.chunk_max_chars == chunkset.MAX_CHARS == chunkset.recorded()["max_chars"]
    assert settings.chunk_overlap_chars == chunkset.OVERLAP_CHARS
    assert chunkset.recorded()["overlap_chars"] == chunkset.OVERLAP_CHARS


@pytest.mark.parametrize("size", [(1199, 150), (1200, 149), (600, 0)])
def test_other_settings_have_another_id(size: tuple[int, int]) -> None:
    assert chunkset.chunking_id(*size) != chunkset.CHUNKING_ID


def test_a_new_algorithm_or_corpus_has_another_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chunkset, "ALGORITHM", chunking.ALGORITHM + 1)
    assert chunkset.chunking_id() != chunkset.CHUNKING_ID
    monkeypatch.undo()
    monkeypatch.setattr(chunkset, "corpus_version", lambda: "0" * 64)
    assert chunkset.chunking_id() != chunkset.CHUNKING_ID


def test_one_changed_character_or_one_moved_id_is_noticed() -> None:
    first, second, *rest = chunkset.frozen_chunks()
    recorded = chunkset.recorded()["chunks"]
    assert _listed((replace(first, text=first.text + " "), second, *rest)) != recorded
    moved = (replace(first, source_id=second.source_id), replace(second, source_id=first.source_id))
    assert _listed((*moved, *rest)) != recorded
