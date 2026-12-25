"""The fixed document collection and the seeded questions (gate P3-8, ADR-0019 D6)."""

import hashlib
import json
from dataclasses import dataclass
from importlib.resources import files
from typing import Any, Final

_DATA: Final = files("driftwatch_sample_rag") / "data"


class CorpusError(Exception):
    """A document does not match its recorded checksum."""


@dataclass(frozen=True, slots=True)
class Document:
    document_id: str
    text: str


@dataclass(frozen=True, slots=True)
class Question:
    question_id: str
    question: str
    expected_documents: tuple[str, ...]
    reference_answer: str
    # Each fact is a group of accepted spellings; one of them must appear.
    required_facts: tuple[tuple[str, ...], ...]


def manifest() -> dict[str, Any]:
    value: dict[str, Any] = json.loads((_DATA / "corpus.json").read_text(encoding="utf-8"))
    return value


def load_documents() -> tuple[Document, ...]:
    """Every document, after its SHA-256 has been compared with the manifest."""
    documents = []
    for item in manifest()["documents"]:
        raw = (_DATA / item["file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise CorpusError(f"{item['document_id']} does not match its checksum")
        documents.append(Document(item["document_id"], raw.decode("utf-8")))
    return tuple(documents)


def corpus_version() -> str:
    """Changes when any document changes."""
    parts = [f"{d['document_id']}:{d['sha256']}" for d in manifest()["documents"]]
    return hashlib.sha256("\n".join(sorted(parts)).encode("utf-8")).hexdigest()


def load_questions() -> tuple[Question, ...]:
    data = json.loads((_DATA / "questions.json").read_text(encoding="utf-8"))
    return tuple(
        Question(
            item["id"],
            item["question"],
            tuple(item["expected_documents"]),
            item["reference_answer"],
            tuple(tuple(group) for group in item["required_facts"]),
        )
        for item in data["questions"]
    )
