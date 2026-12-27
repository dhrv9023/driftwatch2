"""Selecting, freezing and validating the judge, with the stub and SYNTHETIC labels
(gates P5-6, P5-7, P5-10; docs/phase-5/JUDGE-VALIDATION.md)."""

import json
from collections.abc import Sequence
from dataclasses import replace
from itertools import chain, repeat
from pathlib import Path
from typing import Any

import check_held_out
import judge_validation as jv
import labelling_kit
import pytest
from driftwatch_evaluations import heldout, judge
from driftwatch_evaluations.dataset import JudgeItem
from driftwatch_evaluations.files import Refused, read_text
from driftwatch_providers import ChatResult, ModelIdentity, ProviderError, StubProvider, Usage
from kit_support import labelled_dataset

PROMPT = judge.PROMPTS["1"]
CONTEXT = 8192


class Judge(StubProvider):
    """Answers with a fixed list, again and again."""

    def __init__(self, replies: Sequence[str | ProviderError]) -> None:
        super().__init__()
        self.replies = list(replies)
        self.asked: list[str] = []

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        reply = self.replies[len(self.asked) % len(self.replies)]
        self.asked.append(user)
        if isinstance(reply, ProviderError):
            raise reply
        return ChatResult(reply, Usage(1, 1), "stop")


def say(verdict: str) -> str:
    return json.dumps({"verdict": verdict, "evidence": []})


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A dataset with SYNTHETIC labels and a pre-registration that records its hash."""
    made = labelled_dataset(tmp_path)
    text = read_text(jv.PRE_REGISTRATION)
    held_out = jv.dataset_in(made).file("judge_items", "held_out").sha256
    copy = tmp_path / "JUDGE-VALIDATION.md"
    copy.write_text(f"{text}\nheld-out file: {held_out}\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(jv, "PRE_REGISTRATION", copy)
    return made


def rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in read_text(path).splitlines()]


def _run(folder: Path, provider: StubProvider, output: Path, **more: Any) -> dict[str, Any]:
    more = {"committed": lambda _: True} | more
    return jv.held_out(folder, provider, PROMPT, CONTEXT, output, **more)


def test_tuning_sees_development_items_only(folder: Path, tmp_path: Path) -> None:
    (folder / "judge-items-held-out.jsonl").unlink()  # It must not even be opened.
    provider = Judge([say("supported"), say("unsupported")])
    found = jv.tune(folder, provider, PROMPT, CONTEXT, tmp_path / "dev.jsonl")
    assert (found["calls"], len(provider.asked)) == (60, 60)
    assert found["balanced_accuracy"] == 1.0  # The SYNTHETIC labels alternate in the same way.
    assert found["filters"] == {
        "J1_licence": False,
        "J2_memory": None,
        "J3_form": True,
        "J4_speed": True,
    }
    header, *calls, last = rows(tmp_path / "dev.jsonl")
    assert (header["kind"], header["split"], len(calls)) == ("stub", "development", 60)
    assert last["summary"]["calls"] == 60


def test_a_held_out_item_in_the_development_file_stops_the_tuning(
    folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(labelling_kit, "split", lambda: frozenset({"q01"}))
    provider = Judge([say("supported")])
    with pytest.raises(Refused, match="held-out items in a development set"):
        jv.tune(folder, provider, PROMPT, CONTEXT, tmp_path / "dev.jsonl")
    assert provider.asked == []


def test_the_order_of_the_steps_is_enforced(folder: Path, tmp_path: Path) -> None:
    provider = Judge([say("supported")])
    with pytest.raises(Refused, match="freeze the judge first"):
        _run(folder, provider, tmp_path / "a.jsonl")
    jv.freeze(folder, provider, PROMPT, CONTEXT)
    with pytest.raises(Refused, match="not committed"):
        _run(folder, provider, tmp_path / "a.jsonl", committed=lambda _: False)
    assert provider.asked == []
    assert heldout.held_out_runs(folder) == []


def test_the_freeze_needs_the_hash_in_the_pre_registration(folder: Path) -> None:
    jv.PRE_REGISTRATION.write_text("no hash here", encoding="utf-8")
    with pytest.raises(Refused, match="hash of the held-out file is not recorded"):
        jv.freeze(folder, StubProvider(), PROMPT, CONTEXT)


def test_a_passing_run_makes_exactly_this_judge_trusted(folder: Path, tmp_path: Path) -> None:
    provider = Judge([say("supported"), say("unsupported")])
    jv.freeze(folder, provider, PROMPT, CONTEXT)
    found = _run(folder, provider, tmp_path / "held-out-1.jsonl")
    assert (found["status"], found["calls"], found["labelled"]) == ("TRUSTED", 300, 100)
    bound = judge.binding(provider.identity(provider.chat_model), PROMPT, CONTEXT)
    dataset = jv.dataset_in(folder)
    assert heldout.judge_status(dataset, bound, tmp_path) == "TRUSTED"
    other = judge.binding(ModelIdentity("stub", "stub-chat", "x", frozenset()), PROMPT, CONTEXT)
    assert heldout.judge_status(dataset, other, tmp_path) == "ADVISORY"
    record = json.loads(read_text(folder / heldout.VALIDATION))
    assert record["annotators"] == 1
    # A second run and later tuning need a reason; both leave it in the ledger.
    with pytest.raises(Refused, match="a reason is needed"):
        _run(folder, provider, tmp_path / "again.jsonl")
    with pytest.raises(Refused, match="a reason is needed"):
        jv.tune(folder, provider, PROMPT, CONTEXT, tmp_path / "late.jsonl")
    assert len(provider.asked) == 300
    assert not (tmp_path / "again.jsonl").exists()


def test_the_status_needs_the_same_judge_and_the_same_labels(folder: Path, tmp_path: Path) -> None:
    provider = Judge([say("supported"), say("unsupported")])
    dataset = jv.dataset_in(folder)
    bound = judge.binding(provider.identity(provider.chat_model), PROMPT, CONTEXT)
    assert heldout.judge_status(dataset, bound, tmp_path) == "ADVISORY"  # No validation yet.
    jv.freeze(folder, provider, PROMPT, CONTEXT)
    _run(folder, provider, tmp_path / "held-out-1.jsonl")
    assert heldout.judge_status(dataset, bound, tmp_path) == "TRUSTED"
    other = replace(bound, evaluator_version="2")
    assert heldout.judge_status(dataset, other, tmp_path) == "ADVISORY"
    path = folder / heldout.VALIDATION  # A validation for labels that were edited later.
    record = json.loads(read_text(path)) | {"held_out_sha256": "4" * 64}
    path.write_text(json.dumps(record), encoding="utf-8")
    assert heldout.judge_status(dataset, bound, tmp_path) == "ADVISORY"


def test_a_passing_run_on_ai_labels_stays_advisory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = labelled_dataset(tmp_path, "ai")
    copy = tmp_path / "JUDGE-VALIDATION.md"
    held = jv.dataset_in(folder).file("judge_items", "held_out").sha256
    copy.write_text(held, encoding="utf-8")
    monkeypatch.setattr(jv, "PRE_REGISTRATION", copy)
    provider = Judge([say("supported"), say("unsupported")])
    jv.freeze(folder, provider, PROMPT, CONTEXT)
    found = _run(folder, provider, tmp_path / "held.jsonl")
    assert (found["status"], found["rule_outcome"]) == ("ADVISORY", "TRUSTED")
    record = json.loads(read_text(folder / heldout.VALIDATION))
    assert (record["status"], record["labelled_by"]) == ("ADVISORY", "ai")


def test_a_judge_that_always_agrees_stays_advisory(folder: Path, tmp_path: Path) -> None:
    provider = Judge([say("supported")])
    jv.freeze(folder, provider, PROMPT, CONTEXT)
    assert _run(folder, provider, tmp_path / "held.jsonl")["status"] == "ADVISORY"


def test_a_killed_run_has_used_the_held_out_set(folder: Path, tmp_path: Path) -> None:
    class Killed(Exception):
        pass

    class Dying(Judge):
        def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
            if len(self.asked) == 5:
                raise Killed
            return super().chat(system, user, schema)

    provider = Dying([say("supported")])
    jv.freeze(folder, provider, PROMPT, CONTEXT)
    with pytest.raises(Killed):
        _run(folder, provider, tmp_path / "held.jsonl")
    assert len(rows(tmp_path / "held.jsonl")) == 1 + 5  # What was made is kept.
    assert len(heldout.held_out_runs(folder)) == 1
    assert not (folder / heldout.VALIDATION).exists()
    with pytest.raises(Refused, match="a reason is needed"):
        _run(folder, Judge([say("supported")]), tmp_path / "second.jsonl")


def test_failed_calls_are_rows_and_count_as_wrong(folder: Path) -> None:
    items = jv.dataset_in(folder).judge_items("held_out")[:4]
    provider = Judge(["no json", ProviderError("timeout", "m", "constructed"), say("supported")])
    made = jv.calls(provider, PROMPT, items, 3, lambda _: None)
    assert (len(provider.asked), len(made)) == (12, 12)  # None is repeated and none is left out.
    found = jv.summary(items, made)
    assert found["failed_calls"] == {"malformed": 4, "timeout": 4}
    assert (found["without_verdict"], found["metrics"]["accuracy"]["value"]) == (4, 0.0)
    assert made[0]["raw"] == "no json"
    assert made[1]["raw"] is None


def test_an_unsure_item_is_counted_and_not_scored(folder: Path) -> None:
    items = list(jv.dataset_in(folder).judge_items("held_out")[:4])
    items[0] = JudgeItem.model_validate(items[0].model_dump() | {"label": "unsure"})
    found = jv.summary(items, jv.calls(Judge([say("supported")]), PROMPT, items, 1, lambda _: None))
    assert (found["labelled"], found["unsure"], found["status"]) == (3, 1, "INCONCLUSIVE")


def test_an_older_run_is_never_overwritten(folder: Path, tmp_path: Path) -> None:
    (tmp_path / "dev.jsonl").write_text("older", encoding="utf-8")
    with pytest.raises(Refused, match="every run keeps its own file"):
        jv.tune(folder, Judge([say("supported")]), PROMPT, CONTEXT, tmp_path / "dev.jsonl")
    assert (tmp_path / "dev.jsonl").read_text(encoding="utf-8") == "older"


def _candidate(score: float | None, **failed: bool | None) -> dict[str, Any]:
    filters: dict[str, bool | None] = dict.fromkeys(("a", "b"), True)
    return {"balanced_accuracy": score, "filters": filters | failed}


def test_the_model_is_chosen_by_the_written_rule() -> None:
    small, large, writer = "granite4:3b", "qwen2.5:7b", jv.AUTHOR
    assert jv.choose({small: (_candidate(0.70), 2), large: (_candidate(0.80), 5)}) == large
    assert jv.choose({small: (_candidate(0.78), 2), large: (_candidate(0.80), 5)}) == small
    assert jv.choose({small: (_candidate(0.779), 2), large: (_candidate(0.80), 5)}) == large
    assert jv.choose({writer: (_candidate(0.80), 1), large: (_candidate(0.79), 5)}) == large
    assert (
        jv.choose({writer: (_candidate(0.80), 1), large: (_candidate(0.99, b=None), 5)}) == writer
    )
    assert jv.choose({small: (_candidate(None), 2), large: (_candidate(0.9, a=False), 5)}) is None


def test_the_memory_is_sampled_and_a_gap_makes_the_run_invalid() -> None:
    import time

    # A busy computer may read more than three times; the later readings do not matter.
    readings = chain([5000.0, 900.0, 4000.0], repeat(4000.0))
    with jv.watched(lambda: next(readings)) as memory:
        time.sleep(2.5)
    found = memory.as_dict()
    assert (found["samples_mb"][:3], found["lowest_mb"], found["valid"]) == (
        [5000, 900, 4000],
        900,
        True,
    )
    assert jv.Memory([5000.0] * 89, 100.0).as_dict()["valid"] is False
    assert jv.Memory([5000.0] * 90, 100.0).as_dict()["valid"] is True


def test_the_git_check_sees_an_untracked_file(tmp_path: Path) -> None:
    assert check_held_out.in_git([jv.ROOT / "CLAUDE.md"]) or not (jv.ROOT / ".git").exists()
    assert not check_held_out.in_git([jv.ROOT / "no-such-file"])
