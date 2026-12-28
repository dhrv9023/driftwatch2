"""The quality signal and the standing of the judge (gates 6A-4 and 6A-6, condition C1)."""

import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from driftwatch_detection.config import load
from driftwatch_detection.detectors import Baseline, Measured, evaluate
from driftwatch_detection.quality import Captured, JudgeOutput, judge_standing, score
from driftwatch_detection.replay import spread
from driftwatch_evaluations import heldout
from driftwatch_evaluations.judge import Binding

ROOT = Path(__file__).parents[2]
CONFIG = load("quality-1.json")
NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
PASSAGE = "The scrape interval is one minute by default. It can be changed in the configuration."
BOUND = Binding("judge:1b", "sha256:abc", "p", "1", {"temperature": 0})


def _row(answer: object, number: int = 0, **changes: Any) -> Captured:
    content: object = {
        "input_text": "What is the scrape interval by default?",
        "output_text": answer,
        "retrieved_passages": [{"source_id": "s1", "text": PASSAGE}],
    }
    given = {"content": content, "citations": [{"source_id": "s1"}]} | changes
    return Captured(f"e{number}", f"r{number}", "t", NOW, given["content"], given["citations"])


def _score(rows: list[Captured]) -> Measured:
    return score(CONFIG, rows, events=len(rows), usable=len(rows), excluded={}, late=0)


def test_an_answer_from_the_passages_scores_and_an_invented_one_does_not() -> None:
    found = _score(
        [
            _row("The scrape interval is one minute by default.", 1),
            _row("Elephants migrate across northern savannas every winter.", 2),
        ]
    )
    assert [point.value for point in found.points] == [1.0, 0.0]
    assert [point.request_id for point in found.points] == ["r1", "r2"]
    assert found.shown["citation_support"]["mean"] == 0.5
    assert found.shown["citation_support"]["version"] == "1"
    assert found.shown["answer_relevance"]["version"] == "2"


def test_a_failed_extraction_counts_as_zero_and_is_counted() -> None:
    found = _score([_row("minute")])
    assert [point.value for point in found.points] == [0.0]
    assert found.shown["without_verdict"] == 1


def test_an_answer_that_abstains_is_left_out_and_counted() -> None:
    found = _score([_row("The passages do not mention that.")])
    assert found.points == () and found.excluded == {"not_applicable": 1}


@pytest.mark.parametrize(
    "content",
    [None, [], "text", {}, {"output_text": None}, {"output_text": 5}],
)
def test_content_that_cannot_be_read_is_counted_and_never_a_score(content: object) -> None:
    found = _score([_row("", content=content)])
    assert found.points == () and found.excluded == {"unreadable": 1}


def test_broken_passages_and_citations_support_nothing() -> None:
    content = {
        "output_text": "The scrape interval is one minute by default.",
        "retrieved_passages": [5, {"source_id": 1}, {"text": PASSAGE}, None],
    }
    found = _score([_row("", content=content, citations=[7, {}, {"source_id": None}])])
    assert [point.value for point in found.points] == [0.0]
    assert _score([_row("", content=content, citations="x")]).points[0].value == 0.0


def test_the_figures_hold_no_text_of_the_request() -> None:
    marks = ("ZEBRA-ANSWER", "ZEBRA-QUESTION", "ZEBRA-PASSAGE")
    content = {
        "input_text": f"{marks[1]} what is it?",
        "output_text": f"The {marks[0]} interval is one minute by default.",
        "retrieved_passages": [{"source_id": "s1", "text": f"{marks[2]} {PASSAGE}"}],
    }
    row = _row("", content=content)
    found = _score([row])
    told = json.dumps(found.as_dict()) + repr(found) + repr(row)
    assert not any(mark in told for mark in marks)


def test_other_evaluator_versions_than_the_configured_ones_are_refused() -> None:
    chosen = CONFIG.evaluators
    assert chosen is not None
    other = chosen.model_copy(update={"basis_version": "2"})
    with pytest.raises(ValueError, match="other versions"):
        score(
            CONFIG.model_copy(update={"evaluators": other}),
            [],
            events=0,
            usable=0,
            excluded={},
            late=0,
        )


# ----- the judge


def _dataset(folder: Path, record: dict[str, Any] | None, labelled_by: str = "human") -> Path:
    """A copy of the repository's dataset whose manifest and record say what a test needs.

    Who edits both files alike passes this check; ``poe check-held-out`` compares them with their
    Git history (ADR-0021, P5-D25). Here that is the way to make a passing record.
    """
    target = folder / "datasets" / "rag"
    shutil.copytree(ROOT / "datasets" / "rag", target)
    path = target / "dataset.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["labelled_by"] = labelled_by
    path.write_text(json.dumps(manifest), encoding="utf-8")
    known = target / heldout.VALIDATION
    if record is None:
        known.unlink()
    else:
        stored = json.loads(known.read_text(encoding="utf-8"))
        known.write_text(json.dumps(stored | record), encoding="utf-8")
    return target


EVIDENCE = heldout.evidence_of(ROOT / "datasets" / "rag")
OUTPUT = JudgeOutput(BOUND, [1.0, 0.0])
TRUSTED = {"status": "TRUSTED", "labelled_by": "human", "binding": BOUND.as_dict()}


def test_the_judge_of_the_repository_is_advisory() -> None:
    folder = ROOT / "datasets" / "rag"
    stored = json.loads((folder / heldout.VALIDATION).read_text(encoding="utf-8"))
    assert stored["labelled_by"] == "ai"
    for output in (None, OUTPUT):
        found = judge_standing(folder, output)
        assert (found["status"], found["advisory"], found["basis"]) == ("ADVISORY", True, False)


def test_a_passing_record_of_exactly_this_judge_is_not_advisory(tmp_path: Path) -> None:
    folder = _dataset(tmp_path, TRUSTED)
    found = judge_standing(folder, OUTPUT, EVIDENCE)
    assert found == {
        "status": "TRUSTED",
        "advisory": False,
        "basis": False,  # Not even then does it decide (A6-D14).
        "reason": "record_of_this_judge",
        "model": "judge:1b",
        "answers": 2,
        "mean": 0.5,
    }
    # The record is read each time: what it says now counts.
    path = folder / heldout.VALIDATION
    stored = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(stored | {"status": "ADVISORY"}), encoding="utf-8")
    assert judge_standing(folder, OUTPUT, EVIDENCE)["advisory"] is True


def test_a_passing_record_of_another_judge_is_advisory(tmp_path: Path) -> None:
    folder = _dataset(tmp_path, TRUSTED)
    for change in ({"model": "judge:2b"}, {"digest": None}, {"prompt_sha256": "q"}):
        given = {name: getattr(BOUND, name) for name in Binding.__slots__} | change
        found = judge_standing(folder, JudgeOutput(Binding(**given), [1.0]), EVIDENCE)
        assert found["advisory"] is True and found["reason"] == "record_does_not_validate"


@pytest.mark.parametrize(
    ("record", "labelled_by", "reason"),
    [
        (TRUSTED | {"run_id": "made-up"}, "human", "record_refused_or_missing"),
        (TRUSTED | {"labelled_by": "ai"}, "human", "record_refused_or_missing"),
        (TRUSTED | {"held_out_sha256": "0" * 64}, "human", "no_record"),
        ({"status": "TRUSTED"}, "ai", "record_refused_or_missing"),
        (TRUSTED, "ai", "record_refused_or_missing"),
        ({"status": "GREAT"}, "ai", "record_refused_or_missing"),
        (None, "ai", "no_record"),
    ],
)
def test_a_record_that_was_edited_by_hand_proves_nothing(
    tmp_path: Path, record: dict[str, Any] | None, labelled_by: str, reason: str
) -> None:
    found = judge_standing(_dataset(tmp_path, record, labelled_by), OUTPUT, EVIDENCE)
    assert (found["advisory"], found["basis"], found["reason"]) == (True, False, reason)


@pytest.mark.parametrize("labelled_by", ["ai", None, "Human"])
def test_a_passing_record_without_a_person_is_advisory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, labelled_by: str | None
) -> None:
    """The second guard: also if the check of the record itself let such a one through."""
    folder = _dataset(tmp_path, TRUSTED)
    record = json.loads((folder / heldout.VALIDATION).read_text(encoding="utf-8"))
    monkeypatch.setattr(heldout, "verified_record", lambda *_: record)
    assert judge_standing(folder, OUTPUT, EVIDENCE)["advisory"] is False
    record["labelled_by"] = labelled_by
    assert judge_standing(folder, OUTPUT, EVIDENCE)["advisory"] is True


def test_no_dataset_at_all_is_advisory(tmp_path: Path) -> None:
    assert judge_standing(tmp_path / "nowhere")["advisory"] is True


def test_the_judge_never_changes_the_state(tmp_path: Path) -> None:
    """Judge scores of 0 beside good lexical ones, and a record that passes: still quiet."""
    standing = judge_standing(_dataset(tmp_path, TRUSTED), JudgeOutput(BOUND, [0.0] * 60), EVIDENCE)
    assert standing["advisory"] is False and standing["mean"] == 0.0
    good = spread([0.8] * 60, NOW, CONFIG.length)
    seen = Measured(good.events, good.usable, good.points, shown={"judge": standing})
    usual = spread([0.8] * 180, NOW - timedelta(hours=1), timedelta(minutes=30))
    baseline = Baseline("b", NOW - timedelta(hours=1), NOW - timedelta(minutes=30))
    found = evaluate(CONFIG, NOW, lambda: seen, baseline, lambda _: usual, capture=True)
    assert found.state == "ok"
