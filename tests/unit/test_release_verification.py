"""What a saved run must be before it may decide (audit finding F2; P6-D31 to P6-D33).

The rows FC10 to FC16 of the traceability matrix. Every attack goes through the real command, and
the expected exit code stands beside it.
"""

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from driftwatch_evaluations.files import canonical
from driftwatch_evaluations.release.saved import BadRun, parse_run, run_hash
from driftwatch_evaluations.release.verify import kind_of
from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_ingest.registry import Corrupt
from driftwatch_ingest.runs import RunRefused
from release_support import as_format_1, decide, policy, saved_run, sealed
from test_release_check import BOTH, World, _artifact, _check, _registered, policy_file, world

__all__ = ["policy_file", "world"]

Run = dict[str, Any]


@pytest.fixture
def made(world: World, policy_file: Path) -> Run:
    """A run that the runner made: two registered releases, the real dataset, the stub."""
    _registered(world, "baseline", "reworded")
    assert _check(policy_file, *BOTH) == 0
    found: Run = json.loads(Path("release-check/saved-run.json").read_text(encoding="utf-8"))
    return found


def _decided(policy_file: Path, run: Run) -> tuple[int, dict[str, Any]]:
    Path("file.json").write_text(json.dumps(run), encoding="utf-8")
    code = _check(policy_file, "--saved-run", "file.json", "--output", "again")
    return code, _artifact("again")


def _codes(artifact: dict[str, Any]) -> list[tuple[str, str | None]]:
    return [(reason["code"], reason["where"]) for reason in artifact["reasons"]]


# ----- the audit's attack


def test_a_made_up_run_that_calls_itself_live_cannot_pass(world: World, policy_file: Path) -> None:
    """Releases that nobody registered, relabelled as live-model: PASS with exit code 0 before."""
    run = saved_run(metric="groundedness_lexical") | {"project_id": "sample-rag"}
    for one in (as_format_1(run), run):
        code, artifact = _decided(policy_file, sealed(one | {"kind": "live-model"}))
        assert (code, artifact["outcome"], artifact["evidence_kind"]) == (11, "invalid", "fixture")
        found = {code for code, _ in _codes(artifact)}
        assert {"release_not_registered", "evidence_kind_mismatch"} <= found


# ----- where a run comes from


def test_the_run_of_the_runner_is_known_again(made: Run, policy_file: Path) -> None:
    """Also with other line ends, other spaces and another order of the keys."""
    turned = dict(reversed(list(made.items())))
    text = json.dumps(turned, indent=3, ensure_ascii=True).replace("\n", "\r\n")
    Path("file.json").write_bytes(text.encode("utf-8-sig"))
    assert _check(policy_file, "--saved-run", "file.json", "--output", "again") == 0
    assert _artifact("again") == _artifact()
    assert _artifact()["evidence_kind"] == "stub"
    assert _artifact()["verified"] == {
        "origin": "runner",
        "findings": [],
        "run_format": "driftwatch-release-run/2",
        "hash_covers": "whole run",
    }


def test_an_imported_run_counts_as_a_fixture_and_says_so(
    made: Run, policy_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, artifact = _decided(policy_file, sealed(made | {"kind": "fixture"}))
    assert (code, artifact["evidence_kind"]) == (0, "fixture")
    assert artifact["verified"]["origin"] == "imported"
    said = "saved run: imported from a file, so it counts as a fixture whatever it says"
    assert said in capsys.readouterr().out
    assert said.capitalize() in Path("again/decision.md").read_text(encoding="utf-8")


def test_a_run_of_another_project_is_not_known_here(
    made: Run, world: World, policy_file: Path
) -> None:
    code, artifact = _decided(policy_file, sealed(made | {"project_id": "another"}))
    assert (code, artifact["verified"]["origin"]) == (11, "imported")
    assert ("release_not_registered", "baseline") in _codes(artifact)


def test_a_release_whose_rows_are_corrupt_is_not_accepted(
    made: Run, policy_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The run itself fits everything; the registry does not fit its own hashes any more."""

    def corrupt(*_: object) -> None:
        raise Corrupt("a registered version does not match its hash")

    monkeypatch.setattr("driftwatch_cli.releases.find", corrupt)
    code, artifact = _decided(policy_file, made)
    assert (code, artifact["outcome"]) == (11, "invalid")
    assert [("release_content_mismatch", arm) for arm in ("baseline", "candidate", "repeat")] == (
        _codes(artifact)[:3]
    )


# ----- everything that must fit

Change = Callable[[Run], object]


def _used(run: Run, arm: str = "candidate") -> Run:
    found: Run = run["arms"][arm]["used"]
    return found


def _other_release(arm: str) -> Change:
    def change(run: Run) -> None:
        run["asked"][arm] = "nobody@1"
        for name in ("baseline", "repeat") if arm == "baseline" else (arm,):
            _used(run, name)["release"].update(name="nobody", version=1)

    return change


ATTACKS: dict[str, tuple[Change, str, str | None]] = {
    "unregistered baseline": (_other_release("baseline"), "release_not_registered", "baseline"),
    "unregistered candidate": (_other_release("candidate"), "release_not_registered", "candidate"),
    "unregistered version": (
        lambda run: (
            _used(run)["release"].update(version=9),
            run["asked"].update(candidate="sample-rag@9"),
        ),
        "release_not_registered",
        "candidate",
    ),
    "other hash of the release": (
        lambda run: _used(run)["release"].update(content_sha256="0" * 64),
        "release_content_mismatch",
        "candidate",
    ),
    "other hash of the prompt": (
        lambda run: _used(run)["prompt"].update(content_sha256="0" * 64),
        "release_content_mismatch",
        "candidate",
    ),
    "other digest of the model": (
        lambda run: _used(run)["model_content"].update(digest="invented"),
        "release_content_mismatch",
        "candidate",
    ),
    "other retrieval": (
        lambda run: _used(run)["retrieval_content"].update(top_k=9),
        "release_content_mismatch",
        "candidate",
    ),
    "asked for another": (
        lambda run: run["asked"].update(candidate="sample-rag@1"),
        "release_content_mismatch",
        "candidate",
    ),
    "other hash of the dataset": (
        lambda run: run["dataset"].update(sha256="0" * 64),
        "dataset_mismatch",
        None,
    ),
    "other version of the dataset": (
        lambda run: run["dataset"].update(version="999"),
        "dataset_mismatch",
        None,
    ),
    "drafts hidden": (lambda run: run["dataset"].update(drafts=[]), "dataset_mismatch", None),
    "other version of an evaluator": (
        lambda run: run["evaluators"][0].update(version="999"),
        "evaluator_mismatch",
        None,
    ),
    "evaluator left out": (lambda run: run["evaluators"].pop(), "evaluator_mismatch", None),
    "evaluator called advisory": (
        lambda run: run["evaluators"][0].update(advisory=True),
        "evaluator_mismatch",
        None,
    ),
    "advisory evaluator added": (
        lambda run: run["evaluators"].append(
            {"name": "a_judge_of_my_own", "version": "1", "advisory": True}
        ),
        "evaluator_mismatch",
        None,
    ),
    "relabelled as live": (
        lambda run: run.update(kind="live-model"),
        "evidence_kind_mismatch",
        None,
    ),
    "still labelled as stub": (
        lambda run: run.update(kind="stub", run_id=run["run_id"][::-1]),
        "evidence_kind_mismatch",
        None,
    ),
    "other model in use": (
        lambda run: run["arms"]["candidate"]["in_use"][1].update(model="0" * 64),
        "metadata_mismatch",
        "candidate",
    ),
    "other retrieval in use": (
        lambda run: run["arms"]["candidate"]["in_use"][0].update(retrieval="0" * 64),
        "metadata_mismatch",
        "candidate",
    ),
    "other prompt in use": (
        lambda run: run["arms"]["candidate"]["in_use"][0].update(prompt="0" * 64),
        "metadata_mismatch",
        "candidate",
    ),
    "not looked at after the run": (
        lambda run: run["arms"]["candidate"]["in_use"].pop(),
        "metadata_unverified",
        "candidate",
    ),
}


@pytest.mark.parametrize("name", ATTACKS)
def test_an_imported_run_that_does_not_fit_is_invalid(
    made: Run, policy_file: Path, name: str
) -> None:
    """Each with hashes that fit, so nothing but the one check can find it."""
    change, code, where = ATTACKS[name]
    run = made | {"kind": "fixture"}
    change(run)
    exit_code, artifact = _decided(policy_file, sealed(run))
    assert (exit_code, artifact["outcome"]) == (11, "invalid")
    assert (code, where) in _codes(artifact)
    assert artifact["evidence_kind"] == "fixture"


def test_even_a_stored_run_is_verified(made: Run, world: World, policy_file: Path) -> None:
    """Somebody with the password of the application can add a run. Its label is not believed."""
    live = {"kind": "live-model"}
    # The last one fits itself; only the registered model says that the stub answers.
    for change in (live, {"provider": "ollama"}, live | {"provider": "ollama"}):
        run = sealed(copy.deepcopy(made) | change)
        world.runs.add("sample-rag", run["run_id"], canonical(run))
        code, artifact = _decided(policy_file, run)
        assert (code, artifact["verified"]["origin"]) == (11, "runner")
        assert ("evidence_kind_mismatch", None) in _codes(artifact)
        assert artifact["evidence_kind"] == "fixture"


@pytest.mark.parametrize(
    "change",
    [
        lambda run: run["arms"]["candidate"]["answers"][0].update(latency_ms=1.0),
        lambda run: _used(run)["release"].update(version=1),
        lambda run: run["dataset"].update(version="3"),
        lambda run: run.update(kind="fixture"),
        lambda run: run.update(provider="ollama"),
        lambda run: run["runtime"].update(python="0"),
        lambda run: run.update(started_at="2020-01-01T00:00:00.000+00:00"),
        lambda run: run.update(order=[]),
    ],
)
def test_the_hash_covers_the_whole_run(made: Run, policy_file: Path, change: Change) -> None:
    change(made)
    code, artifact = _decided(policy_file, made)
    assert code == 11
    assert ("run_corrupt", None) in _codes(artifact)


def test_the_hash_covers_every_field(made: Run) -> None:
    before = run_hash(made)
    assert before == made["run_sha256"]
    for name in made:
        if name != "run_sha256":
            assert run_hash(made | {name: "other"}) != before
    # Text beyond ASCII has one hash, however JSON writes it.
    named = made | {"runtime": made["runtime"] | {"determinism": "gemäß Übung ✓"}}
    assert run_hash(json.loads(json.dumps(named, ensure_ascii=True))) == run_hash(named)


def test_more_hits_than_there_were_is_no_saved_run(
    made: Run, policy_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answer = made["arms"]["candidate"]["answers"][0]
    answer["results"]["groundedness_lexical"] = {"state": "ok", "n": 3, "d": 2}
    Path("file.json").write_text(json.dumps(sealed(made)), encoding="utf-8")
    assert _check(policy_file, "--saved-run", "file.json", "--output", "again") == 11
    assert "invalid: no decision" in capsys.readouterr().err
    assert not Path("again").exists()


# ----- format 1


def test_format_1_is_read_and_says_how_little_its_hash_covers(
    made: Run, policy_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    old = as_format_1(made | {"kind": "fixture"})
    code, artifact = _decided(policy_file, old)
    assert (code, artifact["evidence_kind"]) == (0, "fixture")
    said = "format 1: hash covers answers only"
    assert said in capsys.readouterr().out
    assert said in Path("again/decision.md").read_text(encoding="utf-8")
    assert artifact["verified"]["hash_covers"] == "answers only"
    code, artifact = _decided(policy_file, as_format_1(made | {"kind": "live-model"}))
    assert (code, artifact["evidence_kind"]) == (11, "fixture")


@pytest.mark.parametrize("name", ["provider", "run_sha256"])
def test_the_formats_cannot_be_mixed(made: Run, name: str) -> None:
    without = {key: value for key, value in made.items() if key != name}
    with pytest.raises(BadRun):
        parse_run(without)
    with pytest.raises(BadRun):
        parse_run(as_format_1(made) | {name: made[name]})
    for arm in made["arms"].values():
        del arm["in_use"]
    with pytest.raises(BadRun):
        parse_run(made)


def test_the_engine_does_not_decide_a_run_of_format_2_that_nobody_verified() -> None:
    with pytest.raises(ValueError, match="verified"):
        decide(saved_run(), policy(), None, None)
    old = decide(as_format_1(saved_run()), policy(), None, None).artifact
    assert (old["format"], "verified" in old) == ("driftwatch-decision/1", False)


def test_only_a_known_provider_of_models_makes_live_evidence() -> None:
    kinds = [kind_of(name) for name in ("ollama", "stub", "fixture", "anything")]
    assert kinds == ["live-model", "stub", "fixture", "fixture"]


def test_a_run_whose_storing_failed_cannot_pass_later(
    world: World, policy_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The price of the store: without its row nobody can tell the file from a made-up one."""
    _registered(world, "baseline", "reworded")

    def gone(*_: object) -> str:
        raise WriteFailed("OperationalError")

    with monkeypatch.context() as patch:
        patch.setattr(world.runs, "add", gone)
        assert _check(policy_file, *BOTH) == 3
    assert not Path("release-check/decision.json").exists()
    assert _check(policy_file, "--saved-run", "release-check/saved-run.json") == 11
    assert _codes(_artifact())[0] == ("evidence_kind_mismatch", None)


def test_a_run_that_the_store_refuses_is_not_decided(
    world: World, policy_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _registered(world, "baseline", "reworded")

    def refuse(*_: object) -> str:
        raise RunRefused("run larger than the limit")

    monkeypatch.setattr(world.runs, "add", refuse)
    assert _check(policy_file, *BOTH) == 4
    assert not Path("release-check/decision.json").exists()
    assert world.decisions.kept == []
