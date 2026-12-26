"""The scoring rules of the model selection (docs/phase-3/MODEL-SELECTION.md section 4)."""

from typing import Any

import pytest
from driftwatch_sample_rag.corpus import load_questions
from select_model import Scored, facts_found, judge, score


@pytest.mark.parametrize(
    ("answer", "share"),
    [
        ("It keeps samples for 15 days.", 0.5),
        ("15d; use  --FLAG\nname here", 1.0),
        ("nothing useful", 0.0),
        ("", 0.0),
    ],
)
def test_facts_ignore_case_and_white_space(answer: str, share: float) -> None:
    assert facts_found(answer, [["15d", "15 days"], ["--flag name"]]) == share


def test_the_reference_answers_get_full_marks() -> None:
    for question in load_questions():
        assert facts_found(question.reference_answer, question.required_facts) == 1.0


def test_an_answer_is_judged_on_facts_and_expected_documents() -> None:
    question = load_questions()[0]
    good: dict[str, Any] = {
        "answer": question.reference_answer,
        "citations": [{"source_id": "x#1", "document_id": question.expected_documents[0]}],
    }
    other = good | {"citations": [{"source_id": "x#1", "document_id": "prom/other"}]}
    assert judge(question, 200, good, 1.0) == Scored(question.question_id, True, 1.0, True, 1.0)
    assert not judge(question, 200, other, 1.0).cited
    assert judge(question, 502, good, 1.0) == Scored(question.question_id, False, 0.0, False, 1.0)


def test_the_score_weighs_facts_and_citations() -> None:
    results = [Scored("a", True, 1.0, True, 1), Scored("b", True, 0.5, False, 1)]
    assert score(results) == pytest.approx(0.7 * 0.75 + 0.3 * 0.5)
    assert score([Scored("a", False, 0.0, False, 1)]) == 0.0
