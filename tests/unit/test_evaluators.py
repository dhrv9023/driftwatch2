"""The deterministic evaluators against their pre-registered bars (gate P5-3, EVALUATOR-BARS.md),
and the rules of the shared result contract."""

import json
from pathlib import Path
from typing import Any

import pytest
from driftwatch_evaluations.dataset import Case
from driftwatch_evaluations.evaluators import (
    AnswerRelevance,
    CitationSupport,
    Evaluator,
    LexicalGroundedness,
    Observation,
    Passage,
    ReferenceCorrectness,
    RetrievalRelevance,
    answers_question,
    deterministic,
    lexical_verdict,
)
from driftwatch_evaluations.words import contains, exact_terms, terms
from driftwatch_sample_rag import chunkset
from driftwatch_sample_rag.corpus import load_questions

FIXTURE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "evaluator_cases.json").read_text(encoding="utf-8")
)
BARS = {  # EVALUATOR-BARS.md: the bar and the smallest number of cases
    "retrieval_relevance": (1.00, 20),
    "reference_correctness": (0.95, 40),
    "citation_support": (0.90, 40),
    "groundedness_lexical": (0.85, 60),
    "answer_relevance": (0.80, 40),
}
CHUNKS = {c.source_id: c for c in chunkset.frozen_chunks()}
QUESTIONS = {q.question_id: q for q in load_questions()}
P1 = Passage("doc/a#1", "doc/a", "Samples are kept for 15 days. The port is 9090.")
P2 = Passage("doc/b#1", "doc/b", "Passwords are hashed with bcrypt before they are stored.")


def _case(question_id: str = "q01", **changes: Any) -> Case:
    q = QUESTIONS[question_id]
    return Case.model_validate(
        {
            "case_id": q.question_id,
            "question": q.question,
            "status": "reviewed",
            "provenance": "seeded question",
            "expected_documents": list(q.expected_documents),
            "reference_answer": q.reference_answer,
            "required_facts": [list(group) for group in q.required_facts],
        }
        | changes
    )


def _passages(ids: list[str]) -> tuple[Passage, ...]:
    return tuple(Passage(i, CHUNKS[i].document_id, CHUNKS[i].text) for i in ids)


def _score(name: str) -> tuple[int, int]:
    rows = FIXTURE[name]
    return sum(_verdict(name, row) == row["expected"] for row in rows), len(rows)


def _accuracy(name: str, minimum: int) -> float:
    right, total = _score(name)
    assert total >= minimum
    return right / total


def _verdict(name: str, row: dict[str, Any]) -> object:
    passages = _passages(row.get("passages", []))
    if name == "retrieval_relevance":
        result = RetrievalRelevance().evaluate(
            _case(row["question_id"]), Observation("An answer.", passages=passages)
        )
        return [result.numerator, result.denominator]
    if name == "reference_correctness":
        result = ReferenceCorrectness().evaluate(
            _case(row["question_id"]), Observation(row["answer"])
        )
        return "correct" if result.value == 1 else "incorrect"
    if name == "answer_relevance":
        result = AnswerRelevance().evaluate(
            _case(row["question_id"]), Observation(row["answer"], passages=passages)
        )
        return "relevant" if result.value == 1 else "not_relevant"
    evaluator: Evaluator = (
        CitationSupport(20) if name == "citation_support" else LexicalGroundedness(20)
    )
    seen = Observation(row["claim"], tuple(row.get("citations", [])), passages)
    return "supported" if evaluator.evaluate(_case(), seen).value == 1 else "not_supported"


@pytest.mark.parametrize("name", BARS)
def test_each_evaluator_meets_its_pre_registered_bar(name: str) -> None:
    bar, cases = BARS[name]
    assert _accuracy(name, cases) >= bar


def test_the_fixture_belongs_to_the_frozen_chunks() -> None:
    assert FIXTURE["chunking_id"] == chunkset.CHUNKING_ID


@pytest.mark.parametrize("evaluator", deterministic(20), ids=lambda e: e.name)
def test_a_failed_case_is_incomplete_and_never_left_out(evaluator: Evaluator) -> None:
    result = evaluator.evaluate(_case(), Observation(error="model_timeout"))
    assert (result.state, result.reason, result.value) == ("incomplete", "model_timeout", None)


def test_retrieval_is_judged_even_when_the_model_failed_afterwards() -> None:
    seen = Observation(passages=(P1, P2), error="model_timeout")
    result = RetrievalRelevance().evaluate(_case(expected_documents=["doc/a", "doc/c"]), seen)
    assert (result.state, result.numerator, result.denominator) == ("ok", 1, 2)
    assert result.details["expected_found"] == 1
    assert result.details["expected"] == 2
    assert result.details["first_relevant_rank"] == 1


def test_nothing_retrieved_counts_as_zero_of_one() -> None:
    result = RetrievalRelevance().evaluate(_case(), Observation("An answer."))
    assert (result.numerator, result.denominator, result.value) == (0, 1, 0.0)


def test_a_case_without_expectations_is_not_applicable() -> None:
    case = _case(expected_documents=[], required_facts=[], reference_answer=None)
    seen = Observation("An answer.", passages=(P1,))
    assert RetrievalRelevance().evaluate(case, seen).state == "not_applicable"
    assert ReferenceCorrectness().evaluate(case, seen).state == "not_applicable"


@pytest.mark.parametrize(
    ("answer", "state", "reason"),
    [
        ("SIGHUP.", "extraction_failed", "no_claim"),
        ("It is so. " + "It is so too. It is not so. " * 1, "extraction_failed", "too_many_claims"),
        ("The passages do not contain the answer.", "not_applicable", "abstained"),
    ],
)
def test_a_failed_extraction_is_a_state_of_its_own(answer: str, state: str, reason: str) -> None:
    result = LexicalGroundedness(2).evaluate(_case(), Observation(answer, passages=(P1,)))
    assert (result.state, result.reason, result.value) == (state, reason, None)


def test_a_claim_keeps_its_evidence_and_not_its_text() -> None:
    seen = Observation("Samples are kept for 15 days. Samples are kept for 30 days.", (), (P1, P2))
    result = LexicalGroundedness(20).evaluate(_case(), seen)
    first, second = result.details["claims"]
    assert (result.numerator, result.denominator) == (1, 2)
    assert (first["verdict"], first["evidence"]) == ("supported", ["doc/a#1"])
    assert (second["verdict"], second["evidence"]) == ("unsupported", [])
    assert "Samples" not in json.dumps(result.details)


@pytest.mark.parametrize(
    ("claim", "verdict"),
    [
        ("Samples are kept for 15 days.", "supported"),
        ("Samples are kept for fifteen days.", "supported"),
        ("Samples are kept for fourteen days.", "unsupported"),
        ("The days that samples are kept: fourteen.", "unsupported"),
        ("Samples are not kept for 15 days.", "unsupported"),
        ("Samples are kept for 150 days.", "unsupported"),
        ("Kangaroos live in Australia.", "insufficient_context"),
    ],
)
def test_the_lexical_verdict(claim: str, verdict: str) -> None:
    assert lexical_verdict(claim, [P1, P2])[0] == verdict


def test_no_passage_supports_nothing() -> None:
    assert lexical_verdict("Samples are kept for 15 days.", []) == ("insufficient_context", ())


def test_a_citation_counts_only_when_the_cited_passage_holds_the_claim() -> None:
    answer = "Samples are kept for 15 days."
    for cited, value, unknown in (
        (("doc/a#1",), 1.0, 0),
        (("doc/b#1",), 0.0, 0),
        ((), 0.0, 0),
        (("doc/a#1", "doc/z#9"), 1.0, 1),
    ):
        result = CitationSupport(20).evaluate(_case(), Observation(answer, cited, (P1, P2)))
        assert (result.value, result.details["unknown_citations"]) == (value, unknown)


def test_a_part_of_the_facts_is_a_part_of_the_value() -> None:
    result = ReferenceCorrectness().evaluate(_case("q06"), Observation("Use the --agent flag."))
    assert (result.numerator, result.denominator) == (1, 2)
    assert result.details["missing"] == [2]


@pytest.mark.parametrize(
    ("text", "phrase", "there"),
    [
        ("port 9095.", "9095", True),
        ("port 90950", "9095", False),
        ("Use `--agent` now", "--agent", True),
        ("the match[] parameter", "match[]", True),
        ("80\u201385 percent", "80-85", True),
        ("STRASSE", "stra\u00dfe", True),
        ("anything", "", False),
    ],
)
def test_a_phrase_is_found_as_whole_words(text: str, phrase: str, there: bool) -> None:
    assert contains(text, phrase) is there


def test_words_and_exact_terms() -> None:
    assert terms("evaluated evaluation evaluates") == terms("evaluate")
    assert terms("the and of") == frozenset()
    assert exact_terms("keeps 128MB for three days in keep_firing_for") == {
        "128",
        "3",
        "keep_firing_for",
    }


def test_no_evaluator_claims_to_find_hallucinations() -> None:
    names = [evaluator.name for evaluator in deterministic(20)]
    assert len(set(names)) == 5
    assert not any("halluc" in name for name in names)


def test_the_documented_figures_are_the_ones_of_the_fixture() -> None:
    text = (Path(__file__).parents[2] / "docs/phase-5/evaluation.md").read_text(encoding="utf-8")
    for name in BARS:
        right, total = _score(name)
        line = f"| `{name}` | {right} of {total} | {right / total:.3f} | {BARS[name][0]:.2f} |"
        assert line in text, name


# ----- the thresholds, on both sides (audit P5-F10, AR-17)

_WORDS = [f"q{letter}k" for letter in "abcdefghijklmnopqrstuvwxyz"]


def _text(count: int) -> str:
    return " ".join(_WORDS[:count])


@pytest.mark.parametrize(
    ("shared", "verdict"),
    [
        (8, "supported"),
        (7, "supported"),
        (6, "unsupported"),
        (3, "unsupported"),
        (2, "insufficient_context"),
    ],
)
def test_the_share_of_words_that_supports_a_claim(shared: int, verdict: str) -> None:
    """Ten words: 0.7 of them support, 0.3 are about the subject."""
    passage = Passage("d#1", "d", _text(shared))
    assert lexical_verdict(_text(10), [passage])[0] == verdict


@pytest.mark.parametrize(("shared", "relevant"), [(4, False), (5, True), (6, True)])
def test_the_share_of_a_question_that_an_answer_needs(shared: int, relevant: bool) -> None:
    """A quarter of twenty words."""
    assert answers_question(_text(20), _text(shared), ()) is relevant


@pytest.mark.parametrize(("shared", "relevant"), [(4, False), (5, True), (6, True)])
def test_the_share_of_a_question_that_the_passages_around_need(shared: int, relevant: bool) -> None:
    """Half of ten words, with a sentence that holds the whole answer."""
    passage = Passage("d#1", "d", f"kangaroo {_text(shared)}")
    assert answers_question(_text(10), "kangaroo", [passage]) is relevant


@pytest.mark.parametrize(("held", "relevant"), [(4, False), (5, True), (6, True)])
def test_the_share_of_an_answer_that_a_sentence_around_needs(held: int, relevant: bool) -> None:
    """A sentence counts from half of the ten words of the answer on."""
    answer = " ".join(f"x{word}" for word in _WORDS[:10])
    part = " ".join(answer.split()[:held])
    passage = Passage("d#1", "d", f"{part} {_text(10)}")
    assert answers_question(_text(10), answer, [passage]) is relevant


@pytest.mark.parametrize("answer", ["Kangaroos live in Australia.", "Yes."])
def test_a_question_of_stop_words_does_not_apply(answer: str) -> None:
    """P5-F13: any answer was relevant to it."""
    case = Case(case_id="c", question="What is it, and why?", status="reviewed", provenance="test")
    result = AnswerRelevance().evaluate(case, Observation(answer))
    assert (result.state, result.reason, result.value) == (
        "not_applicable",
        "question_without_terms",
        None,
    )
