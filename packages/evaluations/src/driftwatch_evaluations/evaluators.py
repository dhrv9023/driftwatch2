"""The deterministic evaluators and the contract that all evaluators share (ADR-0021 D12, D13).

Each one answers one narrow question and returns a numerator and a denominator, never only a
score. Nothing here knows whether a statement is true: groundedness compares an answer with the
passages it was given, and nothing else. There is no combined score.

==================== ============================================ ==============================
Evaluator            Numerator                                    Denominator
==================== ============================================ ==============================
retrieval_relevance  retrieved passages of an expected document   retrieved passages (at least 1)
citation_support     claims that a cited passage supports         all extracted claims
groundedness_lexical claims that a retrieved passage supports     all extracted claims
answer_relevance     1 when the answer is about the question      1
reference_correctness required facts in the answer                required facts
==================== ============================================ ==============================
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Literal, Protocol

from driftwatch_evaluations import claims as claim_text
from driftwatch_evaluations.claims import Extraction
from driftwatch_evaluations.dataset import Case, Category
from driftwatch_evaluations.files import text_hash
from driftwatch_evaluations.words import contains, exact_terms, negations, share, terms

State = Literal["ok", "incomplete", "not_applicable", "extraction_failed"]

SUPPORTED_SHARE: Final = 0.7  # Of the words of a claim, in one passage.
ON_SUBJECT_SHARE: Final = 0.3
RELEVANT_SHARE: Final = 0.25  # Of the words of a question, in the answer.
AROUND_SHARE: Final = 0.5  # The same, with the sentences of the passages around the answer.


@dataclass(frozen=True, slots=True)
class Passage:
    source_id: str
    document_id: str
    text: str


@dataclass(frozen=True, slots=True)
class Observation:
    """What one question produced. ``error`` is a kind from the event contract, never a text."""

    answer: str | None = None
    citations: tuple[str, ...] = ()
    passages: tuple[Passage, ...] = ()
    error: str | None = None


@dataclass(frozen=True, slots=True)
class Result:
    """One evaluator, one case. ``value`` is numerator / denominator, or None without a verdict.

    An incomplete case and a failed extraction stay in every average, as 0. Only
    ``not_applicable`` is left out, and it is counted.
    """

    evaluator: str
    version: str
    state: State
    numerator: int = 0
    denominator: int = 0
    advisory: bool = False
    reason: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def value(self) -> float | None:
        if self.state != "ok" or self.denominator == 0:
            return None
        return self.numerator / self.denominator


class Evaluator(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def version(self) -> str: ...

    def evaluate(self, case: Case, seen: Observation) -> Result: ...


def relevant(passage: Passage, expected_documents: Sequence[str]) -> bool:
    return passage.document_id in expected_documents


def lexical_verdict(claim: str, passages: Sequence[Passage]) -> tuple[Category, tuple[str, ...]]:
    """(category, source ids). It cannot see a contradiction, so it never reports one."""
    wanted, exact, denied = terms(claim), exact_terms(claim), negations(claim) % 2
    best = 0.0
    evidence = []
    for passage in passages:
        found = share(wanted, terms(passage.text))
        best = max(best, found)
        if (
            found >= SUPPORTED_SHARE
            and exact <= exact_terms(passage.text)
            and _same_polarity(wanted, denied, passage.text)
        ):
            evidence.append(passage.source_id)
    if evidence:
        return "supported", tuple(evidence)
    return ("unsupported" if best >= ON_SUBJECT_SHARE else "insufficient_context"), ()


def _same_polarity(wanted: frozenset[str], denied: int, text: str) -> bool:
    """Whether the sentence of the passage that is closest to the claim denies as the claim does."""
    sentences = claim_text.sentences(text) or [text]
    closest = max(sentences, key=lambda sentence: share(wanted, terms(sentence)))
    return negations(closest) % 2 == denied


def answers_question(question: str, answer: str, passages: Sequence[Passage]) -> bool:
    """Whether the answer is about the question. It says nothing about whether it is right.

    Many good answers are one name and share no word with the question. So the sentences of the
    passages that hold most of the answer's words are read as well.
    """
    if claim_text.abstains(answer):
        return False
    wanted, said = terms(question), terms(answer)
    if share(wanted, said) >= RELEVANT_SHARE:
        return True
    around = set(said)
    for passage in passages:
        for sentence in claim_text.sentences(passage.text):
            words = terms(sentence)
            if share(said, words) >= AROUND_SHARE:
                around |= words
    return share(wanted, around) >= AROUND_SHARE


def facts_present(answer: str, facts: Sequence[Sequence[str]]) -> list[bool]:
    return [any(contains(answer, spelling) for spelling in group) for group in facts]


class RetrievalRelevance:
    name = "retrieval_relevance"
    version = "1"

    def evaluate(self, case: Case, seen: Observation) -> Result:
        if not case.expected_documents:
            return _without(self, "not_applicable", "no_expected_documents")
        if seen.error is not None and not seen.passages:
            return _without(self, "incomplete", seen.error)
        hits = [relevant(p, case.expected_documents) for p in seen.passages]
        found = {p.document_id for p in seen.passages} & set(case.expected_documents)
        return Result(
            self.name,
            self.version,
            "ok",
            sum(hits),
            max(1, len(hits)),  # Nothing retrieved counts as 0 of 1, not as no case.
            details={
                "relevant": [
                    p.source_id for p, hit in zip(seen.passages, hits, strict=True) if hit
                ],
                "retrieved": len(hits),
                "expected_found": len(found),
                "expected": len(set(case.expected_documents)),
                "first_relevant_rank": hits.index(True) + 1 if any(hits) else None,
            },
        )


class CitationSupport:
    name = "citation_support"
    version = "1"

    def __init__(self, max_claims: int) -> None:
        self._max_claims = max_claims

    def evaluate(self, case: Case, seen: Observation) -> Result:
        cited = [p for p in seen.passages if p.source_id in seen.citations]
        result = _by_claim(self, seen, self._max_claims, cited)
        if result.state != "ok":
            return result
        known = {p.source_id for p in seen.passages}
        unknown = sum(source not in known for source in seen.citations)
        result.details.update(cited=len(cited), unknown_citations=unknown)
        return result


class LexicalGroundedness:
    name = "groundedness_lexical"
    version = "1"

    def __init__(self, max_claims: int) -> None:
        self._max_claims = max_claims

    def evaluate(self, case: Case, seen: Observation) -> Result:
        return _by_claim(self, seen, self._max_claims, seen.passages)


class AnswerRelevance:
    """Version 2: a question without a single word that carries meaning cannot be compared with an
    answer. It does not apply; version 1 took every answer for relevant (P5-F13)."""

    name = "answer_relevance"
    version = "2"

    def evaluate(self, case: Case, seen: Observation) -> Result:
        if not terms(case.question):
            return _without(self, "not_applicable", "question_without_terms")
        if seen.error is not None or seen.answer is None:
            return _without(self, "incomplete", seen.error or "no_answer")
        about = answers_question(case.question, seen.answer, seen.passages)
        details = {"abstained": claim_text.abstains(seen.answer)}
        return Result(self.name, self.version, "ok", int(about), 1, details=details)


class ReferenceCorrectness:
    name = "reference_correctness"
    version = "1"

    def evaluate(self, case: Case, seen: Observation) -> Result:
        if not case.required_facts:
            return _without(self, "not_applicable", "no_reference_facts")
        if seen.error is not None or seen.answer is None:
            return _without(self, "incomplete", seen.error or "no_answer")
        present = facts_present(seen.answer, case.required_facts)
        details = {"missing": [n for n, there in enumerate(present, 1) if not there]}
        return Result(self.name, self.version, "ok", sum(present), len(present), details=details)


def deterministic(max_claims: int) -> tuple[Evaluator, ...]:
    """Every evaluator that needs no model."""
    return (
        RetrievalRelevance(),
        CitationSupport(max_claims),
        LexicalGroundedness(max_claims),
        AnswerRelevance(),
        ReferenceCorrectness(),
    )


def checkable(
    evaluator: Evaluator, seen: Observation, max_claims: int
) -> tuple[Extraction, Result | None]:
    """The claims, or the result that says why there are none. Shared by all claim evaluators."""
    if seen.error is not None or seen.answer is None:
        return Extraction(()), _without(evaluator, "incomplete", seen.error or "no_answer")
    if claim_text.abstains(seen.answer):
        return Extraction(()), _without(evaluator, "not_applicable", "abstained")
    extraction = claim_text.extract(seen.answer, max_claims)
    if extraction.failure is not None:
        return extraction, _without(evaluator, "extraction_failed", extraction.failure)
    return extraction, None


def claim_record(position: int, claim: str, **found: object) -> dict[str, Any]:
    """A claim in a result: its place and hash. Its text is never stored (D14)."""
    return {"position": position, "sha256": text_hash(claim), **found}


def _by_claim(
    evaluator: Evaluator, seen: Observation, max_claims: int, passages: Sequence[Passage]
) -> Result:
    extraction, failed = checkable(evaluator, seen, max_claims)
    if failed is not None:
        return failed
    records = []
    for position, claim in enumerate(extraction.claims, 1):
        verdict, evidence = lexical_verdict(claim, passages)
        records.append(claim_record(position, claim, verdict=verdict, evidence=list(evidence)))
    supported = sum(record["verdict"] == "supported" for record in records)
    return Result(
        evaluator.name,
        evaluator.version,
        "ok",
        supported,
        len(records),
        details={"claims": records},
    )


def _without(evaluator: Evaluator, state: State, reason: str) -> Result:
    return Result(evaluator.name, evaluator.version, state, reason=reason)
