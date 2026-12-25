"""The document collection, the seeded questions and the chunks (P3-7, P3-8)."""

import re
from importlib.resources import files
from itertools import pairwise

import pytest
from driftwatch_core.settings import Settings
from driftwatch_core.validation import CURRENT_SCHEMA_VERSION, load_event_schema
from driftwatch_providers import ModelIdentity
from driftwatch_sample_rag import corpus
from driftwatch_sample_rag.chunking import Chunk, split_document
from driftwatch_sample_rag.config import RetrievalConfig
from driftwatch_sample_rag.corpus import CorpusError, Document, load_documents, load_questions

EMBEDDING = ModelIdentity("ollama", "m", "d1")


def _normal(text: str) -> str:
    return re.sub(r"\s+", " ", text).casefold()


def _split(text: str, max_chars: int = 200, overlap: int = 0) -> tuple[Chunk, ...]:
    return split_document(Document("doc", text), max_chars, overlap)


# ----- corpus


def test_the_corpus_matches_its_checksums_and_names_its_licence() -> None:
    documents = load_documents()
    assert len(documents) == 14
    record = corpus.manifest()
    assert record["licence"] == "Apache-2.0"
    assert len(record["commit"]) == 40
    data = files("driftwatch_sample_rag") / "data" / "corpus"
    assert "Apache License" in (data / "LICENSE").read_text("utf-8")
    notice = (data / "NOTICE").read_text("utf-8")
    assert "The Prometheus Authors" in notice
    # The repository holds no addresses of people; corpus/NOTICE says what was left out and why.
    texts = [notice, *(document.text for document in documents)]
    assert not any(re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", text) for text in texts)


def test_a_changed_document_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    record = corpus.manifest()
    record["documents"][0]["sha256"] = "0" * 64
    monkeypatch.setattr(corpus, "manifest", lambda: record)
    with pytest.raises(CorpusError):
        load_documents()


def test_every_question_can_be_answered_from_its_documents() -> None:
    texts = {d.document_id: _normal(d.text) for d in load_documents()}
    questions = load_questions()
    assert len({q.question_id for q in questions}) == len(questions) == 20
    for q in questions:
        assert 1 <= len(q.required_facts) <= 3
        assert q.expected_documents
        assert set(q.expected_documents) <= set(texts)
        for facts in q.required_facts:
            assert any(_normal(f) in _normal(q.reference_answer) for f in facts), q.question_id
            for document in q.expected_documents:
                assert any(_normal(f) in texts[document] for f in facts), q.question_id


# ----- chunks


def test_the_real_corpus_gives_stable_valid_chunks() -> None:
    pattern = re.compile(load_event_schema(CURRENT_SCHEMA_VERSION)["$defs"]["source_id"]["pattern"])
    settings = Settings()
    limits = (settings.chunk_max_chars, settings.chunk_overlap_chars)
    chunks = [c for d in load_documents() for c in split_document(d, *limits)]
    again = [c for d in load_documents() for c in split_document(d, *limits)]
    assert chunks == again
    assert len({c.source_id for c in chunks}) == len(chunks) > 80
    assert all(0 < len(c.text) <= settings.chunk_max_chars for c in chunks)
    assert all(pattern.search(c.source_id) and len(c.source_id) <= 128 for c in chunks)


@pytest.mark.parametrize("max_chars", [200, 500, 1200, 8000])
def test_no_word_is_lost(max_chars: int) -> None:
    for document in load_documents():
        body = document.text.split("\n---\n", 1)[1]
        joined = " ".join(c.text for c in split_document(document, max_chars, 0))
        words = {w for w in re.findall(r"[A-Za-z]{4,}", re.sub(r"(?m)^#+.*$", "", body))}
        assert not {w for w in words if w not in joined}


def test_headings_give_context_and_empty_sections_vanish() -> None:
    text = "---\ntitle: T\n---\n# A\n\n## B\n\nbody one\n\n## C\n\nbody two\n\n# D\n"
    assert [c.text for c in _split(text)] == ["T > A > B\n\nbody one", "T > A > C\n\nbody two"]
    assert [c.source_id for c in _split(text)] == ["doc#1", "doc#2"]


def test_a_heading_mark_inside_a_code_fence_is_code() -> None:
    chunks = _split("intro\n\n```bash\n# not a heading\nrun\n\nmore\n```\n\nend")
    assert [c.text for c in chunks] == [
        "intro\n\n```bash\n# not a heading\nrun\n\nmore\n```\n\nend"
    ]


def test_a_code_fence_stays_whole_when_it_fits() -> None:
    fence = "```\n" + "x = 1\n" * 20 + "```"
    chunks = _split("a" * 150 + "\n\n" + fence)
    assert [c.text for c in chunks] == ["a" * 150, fence]


def test_an_open_fence_and_a_long_line_are_still_cut_to_size() -> None:
    chunks = _split("```\n" + "y" * 950)
    assert all(len(c.text) <= 200 for c in chunks)
    assert "".join(c.text for c in chunks).count("y") == 950


def test_the_overlap_repeats_whole_words_and_never_exceeds_the_size() -> None:
    text = "\n\n".join(f"paragraph {n} " + "word " * 20 + "end" for n in range(6))
    chunks = _split(text, 200, 40)
    assert len(chunks) > 2
    for before, after in pairwise(chunks):
        first = after.text.split("\n\n")[0]
        assert before.text.endswith(first)
        assert 0 < len(first) <= 40
        assert len(after.text) <= 200


@pytest.mark.parametrize("text", ["", "\n\n", "# only\n\n## headings\n", "---\ntitle: T\n---\n"])
def test_a_document_without_text_has_no_chunks(text: str) -> None:
    assert _split(text) == ()


def test_windows_line_endings_and_other_scripts_change_nothing() -> None:
    text = "---\ntitle: Tïtle\n---\n# 見出し\n\n本文 \U0001f600\n\nsecond\n"
    assert _split(text) == _split(text.replace("\n", "\r\n"))
    assert _split(text)[0].text.startswith("Tïtle > 見出し\n\n本文")


# ----- versions


def _version(embedding: ModelIdentity = EMBEDDING, **settings: int) -> tuple[str, str]:
    config = RetrievalConfig.from_settings(Settings(**settings), embedding)
    return config.index_version, config.version


def test_the_version_changes_with_everything_that_changes_retrieval() -> None:
    index, version = _version()
    assert _version() == (index, version)
    for changed in (
        _version(chunk_max_chars=1100),
        _version(chunk_overlap_chars=100),
        _version(ModelIdentity("ollama", "m", "d2")),
        _version(ModelIdentity("ollama", "n", "d1")),
        _version(ModelIdentity("stub", "m", "d1")),
    ):
        assert changed[0] != index
        assert changed[1] != version
    for same_index in (_version(retrieval_top_k=5), _version(retrieval_min_similarity_percent=10)):
        assert same_index[0] == index
        assert same_index[1] != version
