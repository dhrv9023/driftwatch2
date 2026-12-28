"""``driftwatch release check`` without a database (gates P6-4, P6-8, P6-9, P6-12)."""

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from driftwatch_cli import main, release, releases
from driftwatch_core.settings import Settings, load_settings
from driftwatch_evaluations.files import text_hash
from driftwatch_evaluations.release.saved import parse_run
from driftwatch_ingest.decisions import DecisionRefused
from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_providers import (
    ChatResult,
    ModelIdentity,
    ProviderError,
    StubProvider,
)
from release_support import policy, sealed
from test_release_versions import MemoryRegistry

ROOT = Path(__file__).parents[2]
DATASET = str(ROOT / "datasets" / "rag")
PROMPTS = ROOT / "release" / "prompts"
DEGRADED = json.loads((PROMPTS / "degraded.json").read_text(encoding="utf-8"))["system"]


class MemoryDecisions:
    def __init__(self) -> None:
        self.kept: list[str] = []
        self.error: Exception | None = None

    def refuse_policy(self, project_id: str, policy_id: str, version: str, sha256: str) -> None:
        for text in self.kept:
            used = json.loads(text)["policy"]
            same = (used["policy_id"], used["version"]) == (policy_id, version)
            if same and used["sha256"] != sha256:
                raise DecisionRefused("this policy version was used with other content")

    def add(self, artifact: str) -> bool:
        if self.error is not None:
            raise self.error
        if artifact in self.kept:
            return False
        self.kept.append(artifact)
        return True


class MemoryRuns:
    def __init__(self) -> None:
        self.kept: dict[tuple[str, str], str] = {}

    def add(self, project_id: str, run_id: str, content: str) -> str:
        sha256 = text_hash(content)
        self.kept[project_id, sha256] = content
        return sha256

    def has(self, project_id: str, sha256: str) -> bool:
        return (project_id, sha256) in self.kept


class PromptedStub(StubProvider):
    """Answers off the subject when it is given the degraded prompt."""

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        found = super().chat(system, user, schema)
        if system != DEGRADED:
            return found
        text = json.dumps({"answer": "Bananas are yellow fruit from trees.", "citations": []})
        return ChatResult(text, found.usage, found.finish_reason)


class World:
    def __init__(self) -> None:
        self.registry = MemoryRegistry()
        self.decisions = MemoryDecisions()
        self.runs = MemoryRuns()
        self.provider: Callable[[], StubProvider] = PromptedStub


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> World:
    made = World()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DRIFTWATCH_MODEL_PROVIDER", "stub")

    class Engine:
        def dispose(self) -> None:
            return None

    monkeypatch.setattr(release, "make_engine", lambda settings: Engine())
    monkeypatch.setattr(release, "Registry", lambda engine: made.registry)
    monkeypatch.setattr(release, "DecisionStore", lambda engine: made.decisions)
    monkeypatch.setattr(release, "RunStore", lambda engine: made.runs)
    monkeypatch.setattr(release, "make_provider", lambda settings: made.provider())
    return made


def _settings() -> Settings:
    return load_settings(env_file=None)


def _registered(world: World, *names: str) -> None:
    settings, provider = _settings(), world.provider()
    for name in names:
        releases.register(
            world.registry,
            settings.sample_project_id,
            "sample-rag",
            releases.load_prompt(PROMPTS / f"{name}.json"),
            releases.model_in_use(settings, provider),
            releases.retrieval_in_use(settings, provider),
        )


@pytest.fixture
def policy_file(tmp_path: Path) -> Path:
    path = tmp_path / "policy.json"
    rules = [{"metric": "groundedness_lexical", "max_regression": 0.15, "min_value": 0.3}]
    content = policy(quality=rules, cost={"max_per_request": "0.01"}).content.as_dict()
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


def _check(policy_file: Path, *more: str) -> int:
    given = ["--dataset", DATASET, "--policy", str(policy_file)]
    return main.main(["release", "check", *given, *more])


BOTH = ("--baseline", "sample-rag@1", "--candidate", "sample-rag@2")


def _artifact(folder: str = "release-check") -> dict[str, Any]:
    found: dict[str, Any] = json.loads(Path(folder, "decision.json").read_text(encoding="utf-8"))
    return found


# ----- whole checks


def test_a_reworded_prompt_passes_and_a_degraded_one_does_not(
    world: World, policy_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _registered(world, "baseline", "reworded", "degraded")
    world.provider = PromptedStub
    assert _check(policy_file, *BOTH, "--output", "same") == main.Exit.GOOD
    code = _check(
        policy_file, "--baseline", "sample-rag@1", "--candidate", "sample-rag@3", "--output", "bad"
    )
    assert code == main.Exit.REGRESSION
    out = capsys.readouterr().out
    assert "evidence kind: stub: a fixed program answered, no model" in out
    assert "reason: quality_regression at quality:groundedness_lexical:regression" in out
    artifact = _artifact("bad")
    assert artifact["evidence_kind"] == "stub"
    assert (artifact["dataset"]["cases"], artifact["dataset"]["unreviewed_draft_cases"]) == (40, 20)
    assert world.decisions.kept[-1] == Path("bad/decision.json").read_text(encoding="utf-8")


def test_the_baseline_against_itself_passes(world: World, policy_file: Path) -> None:
    _registered(world, "baseline")
    same = ("--baseline", "sample-rag@1", "--candidate", "sample-rag@1")
    assert _check(policy_file, *same) == main.Exit.GOOD
    assert _artifact()["same_release"] is True


def test_the_saved_run_holds_every_answer_and_no_text(world: World, policy_file: Path) -> None:
    _registered(world, "baseline", "reworded")
    _check(policy_file, *BOTH)
    text = Path("release-check/saved-run.json").read_text(encoding="utf-8")
    run = parse_run(json.loads(text))
    assert (run.state, run.repeats) == ("completed", 3)
    assert {name: len(arm.answers) for name, arm in run.arms.items()} == {
        "baseline": 120,
        "candidate": 120,
        "repeat": 120,
    }
    assert run.order[:6] == ["baseline", "candidate", "repeat", "candidate", "repeat", "baseline"]
    first = run.arms["baseline"].answers[0]
    assert first.cost.amount is not None
    assert first.input_tokens
    questions = [
        json.loads(line)["question"]
        for name in ("cases-development.jsonl", "cases-held-out.jsonl")
        for line in Path(DATASET, name).read_text(encoding="utf-8").splitlines()
    ]
    everything = text + Path("release-check/decision.md").read_text(encoding="utf-8")
    assert not [question for question in questions if question in everything]
    prompts = [json.loads(p.read_text(encoding="utf-8"))["system"] for p in PROMPTS.glob("*.json")]
    assert not [prompt for prompt in prompts if prompt[:40] in everything]


def test_deciding_again_gives_the_same_bytes(world: World, policy_file: Path) -> None:
    _registered(world, "baseline", "reworded")
    code = _check(policy_file, *BOTH)
    again = ("--saved-run", "release-check/saved-run.json", "--output", "again")
    assert _check(policy_file, *again) == code
    for name in ("decision.json", "decision.md"):
        assert Path("again", name).read_bytes() == Path("release-check", name).read_bytes()
    assert len(world.decisions.kept) == 1  # Not stored without being asked.
    assert _check(policy_file, *again, "--store") == code
    assert len(world.decisions.kept) == 1  # The same decision, stored once.
    assert not Path("again/saved-run.json").exists()


# ----- fails closed


@pytest.mark.parametrize(
    ("registered", "arguments", "reasons"),
    [
        ((), BOTH, ["unknown_baseline", "unknown_candidate", "aa_not_run"]),
        (("baseline",), BOTH, ["unknown_candidate", "aa_not_run"]),
        (
            ("baseline", "reworded"),
            (*BOTH, "--project", "another"),
            ["unknown_baseline", "unknown_candidate", "aa_not_run"],
        ),
        (
            ("baseline", "reworded"),
            (*BOTH, "--repeats", "2"),
            ["insufficient_repeats", "aa_not_run"],
        ),
    ],
)
def test_what_is_known_before_the_run_costs_no_run(
    world: World,
    policy_file: Path,
    registered: tuple[str, ...],
    arguments: tuple[str, ...],
    reasons: list[str],
) -> None:
    _registered(world, *registered)
    asked: list[str] = []

    class Counting(StubProvider):
        def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
            asked.append(system)
            return super().chat(system, user, schema)

    world.provider = Counting
    assert _check(policy_file, *arguments) == main.Exit.INVALID
    assert [reason["code"] for reason in _artifact()["reasons"]] == reasons
    assert asked == []
    assert len(world.decisions.kept) == 1


class Moved(StubProvider):
    digest: str | None = "other"

    def identity(self, model: str) -> ModelIdentity:
        return ModelIdentity(self.name, model, self.digest)


def test_a_model_that_was_pulled_again_is_a_mismatch(world: World, policy_file: Path) -> None:
    _registered(world, "baseline", "reworded")
    world.provider = Moved
    assert _check(policy_file, *BOTH) == main.Exit.INVALID
    assert _artifact()["reasons"][0]["code"] == "metadata_mismatch"


def test_a_digest_that_nobody_knows_cannot_pass(world: World, policy_file: Path) -> None:
    class Silent(Moved):
        digest = None

    world.provider = Silent
    _registered(world, "baseline", "reworded")
    assert _check(policy_file, *BOTH) == main.Exit.INVALID
    assert _artifact()["reasons"][0]["code"] == "metadata_unverified"


def test_a_model_that_moves_during_the_run_makes_it_invalid(
    world: World, policy_file: Path
) -> None:
    _registered(world, "baseline", "reworded")

    class Moving(StubProvider):
        chats = 0

        def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
            Moving.chats += 1
            return super().chat(system, user, schema)

        def runtime(self) -> str | None:
            return "stub" if Moving.chats < 100 else "newer"

    world.provider = Moving
    assert _check(policy_file, *BOTH) == main.Exit.INVALID
    assert _artifact()["reasons"][0]["code"] == "metadata_mismatch"


def test_a_model_that_fails_makes_the_run_invalid_and_not_a_regression(
    world: World, policy_file: Path
) -> None:
    _registered(world, "baseline", "reworded")
    world.provider = lambda: StubProvider(failure=ProviderError("unavailable", "stub-chat", "no"))
    assert _check(policy_file, *BOTH) == main.Exit.INVALID
    codes = {reason["code"] for reason in _artifact()["reasons"]}
    assert "failure_rate_exceeded" in codes
    arm = _artifact()["arms"]["candidate"]
    assert arm["failed"] > 100
    assert arm["failed_answers"][0]["error"] == "model_unavailable"


def test_a_killed_check_leaves_a_run_that_cannot_pass(world: World, policy_file: Path) -> None:
    """Killed in the third pass. What was saved decides to invalid, whoever asks."""
    _registered(world, "baseline", "reworded")

    class Killed(BaseException):
        pass

    class Killing(StubProvider):
        chats = 0

        def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
            Killing.chats += 1
            if Killing.chats > 90:
                raise Killed
            return super().chat(system, user, schema)

    world.provider = Killing
    with pytest.raises(Killed):
        _check(policy_file, *BOTH)
    run = json.loads(Path("release-check/saved-run.json").read_text(encoding="utf-8"))
    assert run["state"] == "running"
    assert len(run["arms"]["baseline"]["answers"]) == 40
    assert world.decisions.kept == []
    code = _check(policy_file, "--saved-run", "release-check/saved-run.json")
    assert code == main.Exit.INVALID
    assert _artifact()["reasons"][0]["code"] == "run_incomplete"


def test_a_database_that_goes_away_loses_nothing(world: World, policy_file: Path) -> None:
    _registered(world, "baseline", "reworded")
    world.decisions.error = WriteFailed("OperationalError")
    assert _check(policy_file, *BOTH) == main.Exit.NOT_READY
    assert not Path("release-check/decision.json").exists()
    world.decisions.error = None
    code = _check(policy_file, "--saved-run", "release-check/saved-run.json", "--store")
    assert code == main.Exit.GOOD
    assert len(world.decisions.kept) == 1


# ----- refused


def test_a_used_policy_version_with_other_content_is_refused_before_the_run(
    world: World, policy_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _registered(world, "baseline", "reworded")
    _check(policy_file, *BOTH)
    value = json.loads(policy_file.read_text(encoding="utf-8")) | {"seed": 99}
    policy_file.write_text(json.dumps(value), encoding="utf-8")
    assert _check(policy_file, *BOTH, "--output", "second") == main.Exit.REFUSED
    assert "--policy: this policy version" in capsys.readouterr().err
    assert not Path("second").exists()


@pytest.mark.parametrize(
    ("more", "where"),
    [
        (("--baseline", "sample-rag", "--candidate", "a@1"), "--baseline"),
        (("--baseline", "a@1", "--candidate", "a@0"), "--candidate"),
        ((*BOTH, "--project", "a b"), "--project"),
        ((*BOTH, "--output", "policy.json"), "--output"),
        ((*BOTH, "--output", DATASET), "--output"),
    ],
)
def test_bad_arguments_are_refused(
    world: World,
    policy_file: Path,
    capsys: pytest.CaptureFixture[str],
    more: tuple[str, ...],
    where: str,
) -> None:
    assert _check(policy_file, *more) == main.Exit.REFUSED
    assert f"refused: {where}" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["saved-run.json", "decision.json", "decision.md"])
def test_a_file_of_somebody_else_is_never_replaced(
    world: World, policy_file: Path, name: str
) -> None:
    Path("mine").mkdir()
    Path("mine", name).write_text("notes", encoding="utf-8")
    assert _check(policy_file, *BOTH, "--output", "mine") == main.Exit.REFUSED
    assert Path("mine", name).read_text(encoding="utf-8") == "notes"


def test_evidence_is_never_replaced(world: World, policy_file: Path) -> None:
    Path("evidence/run").mkdir(parents=True)
    Path("evidence/MANIFEST.md").write_text("x", encoding="utf-8")
    Path("evidence/run/decision.json").write_text(
        '{"format": "driftwatch-decision/1"}', encoding="utf-8"
    )
    assert _check(policy_file, *BOTH, "--output", "evidence/run") == main.Exit.REFUSED


@pytest.mark.parametrize("text", ["", "{}", "[]", '{"format": "driftwatch-run/1"}'])
def test_a_file_that_is_no_saved_run_is_invalid_without_a_decision(
    world: World, policy_file: Path, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    Path("run.json").write_text(text, encoding="utf-8")
    assert _check(policy_file, "--saved-run", "run.json") == main.Exit.INVALID
    assert "invalid: no decision" in capsys.readouterr().err
    assert not Path("release-check").exists()


@pytest.mark.parametrize(
    "more",
    [
        (),
        ("--baseline", "a@1"),
        (*BOTH, "--store"),
        (*BOTH, "--repeats", "0"),
        (*BOTH, "--repeats", "11"),
        ("--saved-run", "x", "--baseline", "a@1"),
        ("--saved-run", "x", "--repeats", "3"),
        ("--saved-run", "x", "--project", "p"),
    ],
)
def test_wrong_usage(policy_file: Path, more: tuple[str, ...]) -> None:
    with pytest.raises(SystemExit) as stop:
        _check(policy_file, *more)
    assert stop.value.code == main.Exit.USAGE


def test_the_exit_codes_of_phase_5_keep_their_meaning() -> None:
    assert {code.name: int(code) for code in main.Exit} == {
        "GOOD": 0,
        "UNEXPECTED": 1,
        "USAGE": 2,
        "NOT_READY": 3,
        "REFUSED": 4,
        "INCOMPLETE": 5,
        "DEGRADED": 6,
        "REGRESSION": 10,
        "INVALID": 11,
        "INCONCLUSIVE": 12,
    }


def test_an_inconclusive_run_has_its_own_code(world: World, policy_file: Path) -> None:
    _registered(world, "baseline", "reworded")
    _check(policy_file, *BOTH)
    run = json.loads(Path("release-check/saved-run.json").read_text(encoding="utf-8"))
    del run["arms"]["repeat"]
    Path("run.json").write_text(json.dumps(sealed(run | {"kind": "fixture"})), encoding="utf-8")
    assert _check(policy_file, "--saved-run", "run.json") == main.Exit.INCONCLUSIVE
    assert re.search(r"A/A status \| NOT_RUN", Path("release-check/decision.md").read_text())
