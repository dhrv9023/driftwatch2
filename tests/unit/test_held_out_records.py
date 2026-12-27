"""Changes to the records of the held-out set are detected or refused (gate P5-6, P5-D25).

The first four tests are the bypasses that the independent audit found (F1). They use the real
commands on a small Git repository with the real questions, passages and labels, and the stub.
"""

import json
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import build_dataset
import check_held_out
import judge_validation as jv
import labelling_kit
import pytest
from driftwatch_cli import main
from driftwatch_cli.main import Exit
from driftwatch_evaluations import heldout, judge
from driftwatch_evaluations.files import Refused, read_text, write_text
from driftwatch_providers import ChatResult, StubProvider, Usage

PROMPT, CONTEXT = judge.PROMPTS["1"], 8192


class Judge(StubProvider):
    asked = 0

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        self.asked += 1
        return ChatResult('{"verdict": "supported", "evidence": []}', Usage(1, 1), "stop")


@dataclass
class Repository:
    root: Path

    @property
    def folder(self) -> Path:
        return self.root / "datasets" / "rag"

    @property
    def evidence(self) -> Path:
        return heldout.evidence_of(self.folder)

    @property
    def ledger(self) -> Path:
        return self.folder / heldout.LEDGER

    def git(self, *arguments: str) -> None:
        options = ("-c", "user.name=test", "-c", "user.email=none", "-c", "commit.gpgsign=false")
        command = ["git", *options, *arguments]
        subprocess.run(command, cwd=self.root, check=True, capture_output=True)  # noqa: S603

    def commit(self) -> None:
        self.git("add", "--all")
        self.git("commit", "--quiet", "--allow-empty", "--message", "x")

    def mistakes(self) -> list[str]:
        return check_held_out.mistakes(self.folder, self.evidence)

    def freeze(self, reason: str | None = None) -> None:
        jv.freeze(self.folder, StubProvider(), PROMPT, CONTEXT, reason=reason)

    def held_out(self, name: str, provider: StubProvider, reason: str | None = None) -> None:
        jv.held_out(self.folder, provider, PROMPT, CONTEXT, self.evidence / name, reason=reason)


def _here(root: Path, monkeypatch: pytest.MonkeyPatch) -> Repository:
    """Points the commands at this repository."""
    made = Repository(root)
    monkeypatch.setattr(jv, "PRE_REGISTRATION", root / "JUDGE-VALIDATION.md")
    monkeypatch.setattr(jv, "EVIDENCE", made.evidence)
    return made


@pytest.fixture(scope="module")
def templates(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """(before any freeze, after the one held-out run); made once and copied for each test."""
    folder = tmp_path_factory.mktemp("templates")
    with pytest.MonkeyPatch.context() as patch:
        made = _here(folder / "empty", patch)
        shutil.copytree(build_dataset.FOLDER, made.folder)
        for name in (heldout.FREEZE, heldout.LEDGER, heldout.VALIDATION):
            (made.folder / name).unlink()
        shutil.copy(labelling_kit.ROOT / "docs/phase-5/JUDGE-VALIDATION.md", made.root)
        made.git("init", "--quiet")
        made.commit()
        shutil.copytree(made.root, folder / "used")
        made = _here(folder / "used", patch)
        made.freeze()
        made.commit()
        provider = Judge()
        made.held_out("held-out-1.jsonl", provider)
        assert provider.asked == 300
        made.commit()
        assert made.mistakes() == []
    return folder / "empty", folder / "used"


@pytest.fixture
def empty(
    templates: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Repository:
    """The dataset as it is committed here, before any freeze and any held-out run."""
    shutil.copytree(templates[0], tmp_path / "repository")
    return _here(tmp_path / "repository", monkeypatch)


@pytest.fixture
def used(
    templates: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Repository:
    """After one freeze and the one held-out run, everything committed."""
    shutil.copytree(templates[1], tmp_path / "repository")
    return _here(tmp_path / "repository", monkeypatch)


# ----- the four bypasses of the audit


@pytest.mark.parametrize("committed", [False, True])
def test_ledger_and_raw_output_deleted_together_are_noticed(
    used: Repository, committed: bool
) -> None:
    used.ledger.unlink()
    (used.evidence / "held-out-1.jsonl").unlink()
    (used.folder / heldout.VALIDATION).unlink()
    if committed:
        used.commit()
    assert f"{heldout.LEDGER}: was committed and is missing" in used.mistakes()
    assert "held-out-1.jsonl: was committed and is missing" in used.mistakes()
    provider = Judge()
    with pytest.raises(Refused, match="was committed and is missing"):
        used.held_out("held-out-1.jsonl", provider)
    with pytest.raises(Refused, match="was committed and is missing"):
        used.freeze()
    with pytest.raises(Refused, match="was committed and is missing"):
        jv.tune(used.folder, provider, PROMPT, CONTEXT, used.evidence / "dev.jsonl")
    assert provider.asked == 0


@pytest.mark.parametrize("committed", [False, True])
def test_the_ledger_deleted_alone_is_noticed(used: Repository, committed: bool) -> None:
    used.ledger.unlink()
    if committed:
        used.commit()
    assert f"{heldout.LEDGER}: was committed and is missing" in used.mistakes()
    provider = Judge()
    with pytest.raises(Refused, match="was committed and is missing"):
        used.held_out("held-out-2.jsonl", provider)
    assert provider.asked == 0


def test_a_second_freeze_is_refused_or_logged_and_never_silent(used: Repository) -> None:
    before = read_text(used.folder / heldout.FREEZE)
    with pytest.raises(Refused, match="a reason is needed"):
        used.freeze()
    assert read_text(used.folder / heldout.FREEZE) == before
    assert heldout.ledger(used.folder)[-1]["kind"] == "freeze_refused"
    used.freeze("a new held-out set is planned")
    last = heldout.ledger(used.folder)[-1]
    assert (last["kind"], last["after_held_out"]) == ("freeze", True)
    used.commit()
    assert used.mistakes() == []
    # By hand, without the command: the freeze has no line.
    write_text(used.folder / heldout.FREEZE, before.replace('"seed": 42', '"seed": 43'))
    used.commit()
    assert f"{heldout.FREEZE}: this freeze is not in the ledger" in used.mistakes()


@pytest.mark.parametrize(
    "changes",
    [
        {"status": "TRUSTED", "labelled_by": "human"},
        {"status": "TRUSTED"},
        {"labelled_by": "human"},
        {"status": "TRUSTED", "labelled_by": "human", "held_out_sha256": "0" * 64},
        {"status": "GOOD"},
        {"run_id": "another"},
    ],
)
@pytest.mark.parametrize("judge_model", ["none", "any"])
def test_an_edited_validation_record_stops_the_engine(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    changes: dict[str, str],
    judge_model: str,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DRIFTWATCH_JUDGE_MODEL", judge_model)
    shutil.copytree(build_dataset.FOLDER, tmp_path / "own")
    path = tmp_path / "own" / heldout.VALIDATION
    path.write_text(json.dumps(json.loads(read_text(path)) | changes), encoding="utf-8")
    assert main.main(["eval", "run", "--dataset", "own"]) == Exit.REFUSED
    said = capsys.readouterr().err
    assert heldout.VALIDATION in said
    assert not Path("evaluation-run.json").exists()


def test_an_edited_validation_record_is_noticed_by_the_check(used: Repository) -> None:
    path = used.folder / heldout.VALIDATION
    original = json.loads(read_text(path))
    for changes in (
        {"status": "TRUSTED", "labelled_by": "human"},
        {"rule_outcome": "TRUSTED"},
        {"labelled": 99},
        {"metrics": original["metrics"] | {"recall": original["metrics"]["accuracy"]}},
    ):
        path.write_text(json.dumps(original | changes), encoding="utf-8")
        used.commit()
        assert any(heldout.VALIDATION in mistake for mistake in used.mistakes()), changes


# ----- the boundaries of the ledger rule


def _removed(text: str) -> str:
    return text.split("\n", 1)[1]


def _altered(text: str) -> str:
    return text.replace('"reason":null', '"reason":"later"', 1)  # Longer than before.


@pytest.mark.parametrize("change", [_removed, _altered, lambda _: ""])
def test_a_ledger_with_a_removed_or_changed_entry_is_noticed(
    used: Repository, change: Callable[[str], str]
) -> None:
    write_text(used.ledger, change(read_text(used.ledger)))
    used.commit()
    expected = f"{heldout.LEDGER}: an entry that was committed is changed or missing"
    assert expected in used.mistakes()


def test_the_ledger_may_grow_and_must_then_be_committed(used: Repository) -> None:
    provider = StubProvider()
    jv.tune(used.folder, provider, PROMPT, CONTEXT, used.evidence / "dev.jsonl", reason="planned")
    assert check_held_out.history(used.folder, used.evidence) == []
    assert used.mistakes() == [f"{heldout.LEDGER}: not committed as it is now"]
    with pytest.raises(Refused, match="not committed as it is now"):
        used.held_out("held-out-2.jsonl", Judge(), "planned")
    used.commit()
    assert used.mistakes() == []


def test_a_ledger_with_one_entry_and_none_before_any_run_are_good(empty: Repository) -> None:
    assert empty.mistakes() == []
    empty.freeze()
    empty.commit()
    assert len(heldout.ledger(empty.folder)) == 1
    assert empty.mistakes() == []


# ----- raw outputs and the history itself


def test_a_changed_or_unlogged_raw_output_is_noticed(used: Repository) -> None:
    path = used.evidence / "held-out-1.jsonl"
    before = read_text(path)
    write_text(path, before.replace('"verdict":"supported"', '"verdict":"unsupported"', 1))
    used.commit()
    assert "held-out-1.jsonl: differs from a committed version" in used.mistakes()
    write_text(path, before)
    header = json.loads(before.split("\n", 1)[0]) | {"run_id": "unlogged"}
    write_text(used.evidence / "held-out-2.jsonl", json.dumps(header) + "\n")
    used.commit()
    assert "held-out-2.jsonl: its run is not in the ledger" in used.mistakes()


def test_without_the_whole_history_the_check_fails(used: Repository, tmp_path: Path) -> None:
    clone = Repository(tmp_path / "clone")
    used.git("clone", "--quiet", "--depth", "1", used.root.as_uri(), str(clone.root))
    assert any("shallow clone" in mistake for mistake in clone.mistakes())
    shutil.copytree(used.folder, tmp_path / "copy")
    assert check_held_out.mistakes(tmp_path / "copy", tmp_path) == [
        "there is no Git history to compare with"
    ]


def test_a_trusted_record_needs_the_raw_output_that_gives_it(used: Repository) -> None:
    """With human labels in the manifest as well: the record alone is not believed."""
    manifest = used.folder / "dataset.json"
    write_text(
        manifest, read_text(manifest).replace('"labelled_by": "ai"', '"labelled_by": "human"')
    )
    path = used.folder / heldout.VALIDATION
    record = json.loads(read_text(path)) | {"status": "TRUSTED", "labelled_by": "human"}
    path.write_text(json.dumps(record), encoding="utf-8")
    dataset = jv.dataset_in(used.folder)
    for evidence in (used.evidence, used.root):  # A judge that always agrees; no raw output.
        with pytest.raises(Refused, match="the raw output of the run does not give it"):
            heldout.verified_record(dataset, evidence)
