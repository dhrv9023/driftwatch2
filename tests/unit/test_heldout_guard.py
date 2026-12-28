"""The held-out set is used once, by a frozen judge, and never for tuning (gate P5-6, ADR-0006)."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from driftwatch_evaluations import heldout
from driftwatch_evaluations.files import Refused, file_hash, text_hash, value_hash, write_text
from driftwatch_evaluations.judge import Binding

BINDING = Binding("m", "abc", "p" * 64, "1", {"temperature": 0, "seed": 42})
INPUTS = heldout.Inputs("1" * 64, "2" * 64, "3" * 64, BINDING)


def freeze(folder: Path, reason: str | None = None) -> str:
    """The two steps of the command: the line in the ledger, then the record."""
    text = json.dumps(INPUTS.as_dict() | {"prompt_version": "1"})
    heldout.begin_freeze(folder, "f1", INPUTS, text_hash(text), reason)
    write_text(folder / heldout.FREEZE, text)
    return text


@pytest.fixture
def frozen(tmp_path: Path) -> Path:
    freeze(tmp_path)
    return tmp_path


def test_nothing_runs_before_the_freeze(tmp_path: Path) -> None:
    with pytest.raises(Refused, match="freeze the judge first"):
        heldout.begin_held_out(tmp_path, "r1", INPUTS)
    assert heldout.ledger(tmp_path) == []


def test_the_first_run_is_written_down_before_anything_else(frozen: Path) -> None:
    heldout.begin_held_out(frozen, "r1", INPUTS)
    _, line = heldout.ledger(frozen)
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
    assert heldout.held_out_runs(frozen) == []


def test_a_second_run_needs_a_reason_and_leaves_it(frozen: Path) -> None:
    heldout.begin_held_out(frozen, "r1", INPUTS)
    for reason in (None, "", "  \n"):
        with pytest.raises(Refused, match="used already"):
            heldout.begin_held_out(frozen, "r2", INPUTS, reason)
    heldout.begin_held_out(frozen, "r2", INPUTS, "the laptop\nslept")
    assert [line["reason"] for line in heldout.held_out_runs(frozen)] == [None, "the laptop slept"]


def test_tuning_after_the_held_out_run_needs_a_reason(frozen: Path) -> None:
    heldout.begin_tuning(frozen, "t1")
    assert len(heldout.ledger(frozen)) == 1  # The freeze; tuning before the run needs no line.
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
    for broken in ("{broken\n", "[]\n", '{"kind":"other"}\n', "\n"):
        write_text(frozen / heldout.LEDGER, broken)
        with pytest.raises(Refused, match="ledger"):
            heldout.begin_held_out(frozen, "r1", INPUTS)
    write_text(frozen / heldout.FREEZE, "[]")
    with pytest.raises(Refused, match="is not the one in use"):
        heldout.begin_held_out(frozen, "r1", INPUTS)


def test_every_freeze_is_in_the_ledger_with_its_hashes(tmp_path: Path) -> None:
    freeze(tmp_path)
    (line,) = heldout.ledger(tmp_path)
    assert line.pop("at")
    assert line == {
        "kind": "freeze",
        "run_id": "f1",
        "reason": None,
        "after_held_out": False,
        "freeze_sha256": file_hash(tmp_path / heldout.FREEZE),
        "model_digest": "abc",
        "prompt_sha256": "p" * 64,
        "parameters_sha256": value_hash(BINDING.parameters),
    }


def test_a_freeze_after_the_held_out_run_is_refused_or_logged_with_its_reason(frozen: Path) -> None:
    heldout.begin_held_out(frozen, "r1", INPUTS)
    for reason in (None, " \n"):
        with pytest.raises(Refused, match="a reason is needed"):
            freeze(frozen, reason)
    freeze(frozen, "a new held-out set is planned")
    assert [(e["kind"], e.get("after_held_out"), e["reason"]) for e in heldout.ledger(frozen)] == [
        ("freeze", False, None),
        ("held_out", None, None),
        ("freeze_refused", True, None),
        ("freeze_refused", True, None),
        ("freeze", True, "a new held-out set is planned"),
    ]


@pytest.mark.parametrize("labelled_by", ["ai", None, "Human"])
def test_labels_that_are_not_human_never_make_a_judge_trusted(labelled_by: str | None) -> None:
    assert heldout.capped("TRUSTED", labelled_by) == "ADVISORY"
    assert heldout.capped("INCONCLUSIVE", labelled_by) == "INCONCLUSIVE"
    assert heldout.capped("TRUSTED", "human") == "TRUSTED"


def test_a_freeze_that_is_not_in_the_ledger_is_not_used(tmp_path: Path) -> None:
    write_text(tmp_path / heldout.FREEZE, json.dumps(INPUTS.as_dict()))
    with pytest.raises(Refused, match="not in the ledger"):
        heldout.begin_held_out(tmp_path, "r1", INPUTS)
    assert heldout.ledger(tmp_path) == []
