"""Every document against the facts of Phase 5 (scripts/phase5_facts.py), and that it can fail.

The audit altered ten statements in the documents and only two were noticed (F2). All ten are here.
"""

import check_docs
import phase5_facts
import pytest

STATUS, REPORT, RESULTS = phase5_facts.STATUS, phase5_facts.REPORT, phase5_facts.RESULTS
GATES, MATRIX = phase5_facts.GATES, phase5_facts.MATRIX
EVALUATION, README = "docs/phase-5/evaluation.md", "README.md"

ALTERED = [
    # The ten of the audit.
    (STATUS, "95 of 98 held-out", "97 of 98 held-out"),
    (STATUS, "the local judge is ADVISORY", "the local judge is TRUSTED"),
    (REPORT, "3,304 passed", "3,404 passed"),
    (REPORT, "accuracy 95 of 98 (0.969", "accuracy 96 of 98 (0.979"),
    (RESULTS, "| changed negation | 13 of 15 |", "| changed negation | 15 of 15 |"),
    (RESULTS, "| 95 of 98, 0.969 |", "| 96 of 98, 0.979 |"),
    (RESULTS, "| **0.938** | 0.933 |", "| **0.938** | 0.953 |"),
    (EVALUATION, "specificity 47 of 49", "specificity 48 of 49"),
    (EVALUATION, "| 35 of 40 |", "| 36 of 40 |"),
    (README, "Runs 15 questions", "Runs 16 questions"),
    # The state of the gates and of the requirements.
    (GATES, "| **P5-7** | OPEN |", "| **P5-7** | CLOSED |"),
    (GATES, "| **P5-2** | CLOSED AS LIMITED |", "| **P5-2** | CLOSED |"),
    (STATUS, "P5-7 and P5-10 are open", "P5-7 and P5-10 are closed"),
    (STATUS, "P5-2 is closed as limited", "P5-2 is closed"),
    (MATRIX, "| open | **open: the held-out labels", "| built | **open: the held-out labels"),
    # The status of the judge and who labelled.
    (README, "so its verdicts are advisory", "so its verdicts are human-validated"),
    (EVALUATION, "so the rule does not allow TRUSTED", "and the rule still gives TRUSTED"),
    (STATUS, "labels are made by an AI", "labels are made by a person"),
    # CI runs: an unknown one, and a known one beside the commits of another.
    (REPORT, "52114925832, 52117127739", "52114925832, 52117127738"),
    (REPORT, "| 52119694411 |", "| 52121854558 |"),
    # Bounds, cells and counts.
    (RESULTS, "0.863 to 1.000", "0.883 to 1.000"),
    (RESULTS, "| contradicted (36) | 2 | 15 |", "| contradicted (36) | 3 | 15 |"),
    (RESULTS, "1,305.6", "1,503.6"),
    (REPORT, "98 labelled held-out claims", "99 labelled held-out claims"),
    (phase5_facts.FACTS, '"hits": 95', '"hits": 96'),
]


def test_the_documents_agree_with_the_facts() -> None:
    assert list(phase5_facts.mistakes(check_docs._read)) == []


@pytest.mark.parametrize(("path", "old", "new"), ALTERED)
def test_an_altered_statement_is_noticed(path: str, old: str, new: str) -> None:
    assert old in check_docs._read(path)

    def read(name: str) -> str:
        text = check_docs._read(name)
        return text.replace(old, new, 1) if name == path else text

    found = list(phase5_facts.mistakes(read))
    assert any(path in mistake for mistake in found), found


def test_the_comparison_is_part_of_the_document_check(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(phase5_facts, "mistakes", lambda _: iter(["altered"]))
    assert "altered" in check_docs.mistakes()


def test_a_list_of_gates_is_read_with_the_ones_between() -> None:
    assert phase5_facts._named("P5-1, P5-3 to P5-5 and P5-8") == [
        "P5-1",
        "P5-3",
        "P5-4",
        "P5-5",
        "P5-8",
    ]
