"""The held-out set is used once, by a frozen judge, and never for tuning (gate P5-6, ADR-0006)."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from driftwatch_evaluations import heldout
from driftwatch_evaluations.files import Refused, write_text
from driftwatch_evaluations.judge import Binding

BINDING = Binding("m", "abc", "p" * 64, "1", {"temperature": 0, "seed": 42})
INPUTS = heldout.Inputs("1" * 64, "2" * 64, "3" * 64, BINDING)


@pytest.fixture
def frozen(tmp_path: Path) -> Path:
    write_text(tmp_path / heldout.FREEZE, json.dumps(INPUTS.as_dict() | {"prompt_version": "1"}))
    return tmp_path


def test_nothing_runs_before_the_freeze(tmp_path: Path) -> None:
    with pytest.raises(Refused, match="freeze the judge first"):
        heldout.begin_held_out(tmp_path, "r1", INPUTS)
    assert heldout.ledger(tmp_path) == []


def test_the_first_run_is_written_down_before_anything_else(frozen: Path) -> None:
    heldout.begin_held_out(frozen, "r1", INPUTS)
    (line,) = heldout.ledger(frozen)
    assert (line["kind"], line["run_id"], line["reason"]) == ("held_out", "r1", None)
    assert len(line["freeze_sha256"]) == 64


@pytest.mark.parametrize(
    "changed",
    [
        replace(INPUTS, pre_registration_sha256="9" * 64),
        replace(INPUTS, development_sha256="9" * 64),
        replace(INPUTS, held_out_sha256="9" * 64),
        replace(INPUTS, binding=replace(BINDING, digest="abd")),
        replace(INPUTS, binding=replace(BINDING, prompt_sha256="q" * 64)),
        replace(INPUTS, binding=replace(BINDING, parameters={"temperature": 1, "seed": 42})),
    ],
)
def test_any_change_after_the_freeze_is_refused(frozen: Path, changed: heldout.Inputs) -> None:
    with pytest.raises(Refused, match="is not the one in use"):
        heldout.begin_held_out(frozen, "r1", changed)
    assert heldout.ledger(frozen) == []


def test_a_second_run_needs_a_reason_and_leaves_it(frozen: Path) -> None:
    heldout.begin_held_out(frozen, "r1", INPUTS)
    for reason in (None, "", "  \n"):
        with pytest.raises(Refused, match="used already"):
            heldout.begin_held_out(frozen, "r2", INPUTS, reason)
    heldout.begin_held_out(frozen, "r2", INPUTS, "the laptop\nslept")
    assert [line["reason"] for line in heldout.ledger(frozen)] == [None, "the laptop slept"]


def test_tuning_after_the_held_out_run_needs_a_reason(frozen: Path) -> None:
    heldout.begin_tuning(frozen, "t1")
    assert heldout.ledger(frozen) == []
    heldout.begin_held_out(frozen, "r1", INPUTS)
    with pytest.raises(Refused, match="used already"):
        heldout.begin_tuning(frozen, "t2")
    heldout.begin_tuning(frozen, "t2", "a new held-out set is planned")
    assert heldout.ledger(frozen)[-1]["kind"] == "tuning_after_held_out"


def test_a_held_out_item_cannot_be_in_a_development_set() -> None:
    heldout.check_development(["a", "b"], ["c"])
    with pytest.raises(Refused, match="1 held-out items"):
        heldout.check_development(["a", "c"], ["c", "d"])


def test_a_damaged_ledger_or_freeze_stops_the_run(frozen: Path) -> None:
    write_text(frozen / heldout.LEDGER, "{broken\n")
    with pytest.raises(Refused, match="ledger"):
        heldout.begin_held_out(frozen, "r1", INPUTS)
    write_text(frozen / heldout.FREEZE, "[]")
    with pytest.raises(Refused, match="is not the one in use"):
        heldout.begin_held_out(frozen, "r1", INPUTS)


def test_the_status_needs_the_same_judge_and_the_same_labels(tmp_path: Path) -> None:
    assert heldout.judge_status(tmp_path, BINDING, "3" * 64) == "ADVISORY"
    record = {"binding": BINDING.as_dict(), "status": "TRUSTED", "held_out_sha256": "3" * 64}
    record["labelled_by"] = "human"
    write_text(tmp_path / heldout.VALIDATION, json.dumps(record))
    assert heldout.judge_status(tmp_path, BINDING, "3" * 64) == "TRUSTED"
    assert heldout.judge_status(tmp_path, BINDING, "4" * 64) == "ADVISORY"  # Labels edited later.
    assert heldout.judge_status(tmp_path, BINDING, None) == "ADVISORY"
    other = replace(BINDING, evaluator_version="2")
    assert heldout.judge_status(tmp_path, other, "3" * 64) == "ADVISORY"


@pytest.mark.parametrize("labelled_by", ["ai", None, "Human", 1])
def test_labels_that_are_not_human_never_make_a_judge_trusted(
    tmp_path: Path, labelled_by: object
) -> None:
    record = {"binding": BINDING.as_dict(), "status": "TRUSTED", "held_out_sha256": "3" * 64}
    write_text(tmp_path / heldout.VALIDATION, json.dumps(record | {"labelled_by": labelled_by}))
    assert heldout.judge_status(tmp_path, BINDING, "3" * 64) == "ADVISORY"
