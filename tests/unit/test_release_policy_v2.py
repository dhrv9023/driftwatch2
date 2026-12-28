"""The second policy version (owner decisions O2 and O3; PREREGISTRATION-v2 sections 2 and 3).

The rows FC17 to FC25 of the traceability matrix, and the mutants of the audit that no test found.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from driftwatch_cli import main, release, releases
from driftwatch_evaluations.files import Refused, file_hash
from driftwatch_evaluations.release.policy import Policy, load_policy, policy_of
from driftwatch_evaluations.release.report import json_text, markdown_text
from driftwatch_ingest.pricing import Catalog
from driftwatch_providers import ChatResult, ModelIdentity, ProviderError, StubProvider
from release_support import as_format_1, decide, policy, saved_run, score
from test_release_check import (
    BOTH,
    DATASET,
    PromptedStub,
    World,
    _artifact,
    _check,
    _registered,
    policy_file,
    world,
)

__all__ = ["policy_file", "world"]

ROOT = Path(__file__).parents[2]
POLICIES = ROOT / "release" / "policies"
METRICS = ("groundedness_lexical", "citation_support", "answer_relevance")
Fails = Callable[[str, int, int], bool]  # (arm, number of the case, repeat)


def _version_2() -> Policy:
    return load_policy(POLICIES / "sample-rag-2.json")


# ----- O3: 0.10 instead of 0.15


def test_version_1_is_byte_for_byte_what_decided_test_1() -> None:
    """Text with LF line ends. PREREGISTRATION.md and its policy never change."""
    assert file_hash(POLICIES / "sample-rag-1.json") == (
        "8539e02151df8f708c0d44343eddd4b545e5dbac6df8400a819172505a5bbbdc"
    )
    assert file_hash(ROOT / "docs" / "phase-6" / "PREREGISTRATION.md") == (
        "3a47ea67014376205d4413abadee403c4abb90c2b900cf4edf0d8f49f0daa919"
    )
    kept = json.loads(
        (ROOT / "docs/evidence/phase-6/release/i2-degraded/decision.json").read_text("utf-8")
    )
    assert load_policy(POLICIES / "sample-rag-1.json").sha256 == kept["policy"]["sha256"]


def test_version_2_is_the_registered_one() -> None:
    assert file_hash(POLICIES / "sample-rag-2.json") == (
        "8c18abf7029da034056defab28e0595a07293f8de863c43359080c8e6e5dcf45"
    )
    old = load_policy(POLICIES / "sample-rag-1.json").content.as_dict()
    new = _version_2().content.as_dict()
    changed = {name for name in new if new[name] != old.get(name)}
    assert changed == {"format", "version", "block_always_failing", "quality"}
    assert [rule["max_regression"] for rule in new["quality"]] == [0.1, 0.1, 0.1]


def _with_loss(metric: str, candidate: int) -> dict[str, Any]:
    """Every case of the candidate at ``candidate`` millionths, everything else at 0.8."""

    def more(arm: str, case: int, repeat: int) -> dict[str, Any]:
        lost = arm == "candidate"
        return {
            "results": {
                name: score(candidate / 1e6 if lost and name == metric else 0.8, 1_000_000)
                for name in METRICS
            }
        }

    evaluators = [{"name": name, "version": "1", "advisory": False} for name in METRICS]
    return saved_run(more=more, evaluators=evaluators)


@pytest.mark.parametrize("metric", METRICS)
@pytest.mark.parametrize(
    ("candidate", "outcome"),
    [(700_001, "pass"), (700_000, "pass"), (699_999, "regression"), (650_000, "regression")],
)
def test_the_tolerance_is_one_tenth(metric: str, candidate: int, outcome: str) -> None:
    """At 0.10 exactly it passes. 0.65 would have passed under version 1."""
    run = _with_loss(metric, candidate)
    decision = decide(run, _version_2())
    assert (decision.outcome, decision.exit_code) == (outcome, 0 if outcome == "pass" else 10)
    assert decision.artifact["policy"]["version"] == "2"
    assert decide(run, load_policy(POLICIES / "sample-rag-1.json")).outcome == "pass"


def test_the_command_uses_version_2_unless_told_otherwise(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _registered(world, "baseline", "reworded")
    monkeypatch.setattr(main, "DEFAULT_POLICY", ROOT / main.DEFAULT_POLICY)
    main.main(["release", "check", *BOTH, "--dataset", DATASET])
    assert (_artifact()["policy"]["policy_id"], _artifact()["policy"]["version"]) == (
        "sample-rag",
        "2",
    )
    assert "policy sample-rag 2" in capsys.readouterr().out
    assert "sample-rag 2" in Path("release-check/decision.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "change",
    [
        lambda value: value.pop("block_always_failing"),
        lambda value: value.update(format="driftwatch-policy/1"),
        lambda value: value.update(block_always_failing=None),
        lambda value: value.update(block_always_failing="yes"),
        lambda value: value.update(format="driftwatch-policy/3"),
    ],
)
def test_a_policy_says_everything_that_its_format_has(change: Callable[[Any], object]) -> None:
    value = _version_2().content.as_dict()
    change(value)
    with pytest.raises(Refused):
        policy_of(value, "policy")


# ----- O2: a question that always fails


def _run(fails: Fails, repeats: int = 3) -> dict[str, Any]:
    def more(arm: str, case: int, repeat: int) -> dict[str, Any]:
        if not fails(arm, case, repeat):
            return {}
        cost = {"amount": None, "state": "unknown", "basis": "none", "currency": "USD"}
        return {
            "error": "timeout",
            "latency_ms": None,
            "input_tokens": None,
            "output_tokens": None,
            "cost": cost,
            "results": {"quality": {"state": "incomplete", "n": 0, "d": 0}},
        }

    return saved_run(repeats=repeats, more=more)


def _blocking(**changes: Any) -> Policy:
    format_2 = {"format": "driftwatch-policy/2", "block_always_failing": True}
    return policy(**(format_2 | changes))


def _always(case: int = 7) -> Fails:
    return lambda arm, number, repeat: arm == "candidate" and number == case


ALWAYS: dict[str, tuple[Fails, int, str, str | None]] = {
    # name: who fails, repeats, outcome, the list that names the question
    "never in the baseline, 3 repeats": (_always(), 3, "regression", "blocking"),
    "never in the baseline, 2 repeats": (_always(), 2, "regression", "blocking"),
    "one repeat is not always": (_always(), 1, "pass", None),
    "two of three": (
        lambda arm, case, repeat: arm == "candidate" and case == 7 and repeat != 2,
        3,
        "pass",
        None,
    ),
    "always in the baseline too": (lambda arm, case, repeat: case == 7, 3, "pass", "pre_existing"),
    "once in the baseline": (
        lambda arm, case, repeat: (
            case == 7 and (arm == "candidate" or (arm == "baseline" and repeat == 1))
        ),
        3,
        "pass",
        "sometimes_in_baseline",
    ),
    "once in the second arm of the baseline": (
        lambda arm, case, repeat: (
            case == 7 and (arm == "candidate" or (arm == "repeat" and repeat == 3))
        ),
        3,
        "pass",
        "sometimes_in_baseline",
    ),
    "always in one arm of the baseline only": (
        lambda arm, case, repeat: case == 7 and arm != "repeat",
        3,
        "pass",
        "sometimes_in_baseline",
    ),
    "in the baseline only": (
        lambda arm, case, repeat: case == 7 and arm != "candidate",
        3,
        "pass",
        None,
    ),
}


@pytest.mark.parametrize("name", ALWAYS)
def test_a_question_that_always_fails(name: str) -> None:
    fails, repeats, outcome, listed = ALWAYS[name]
    decision = decide(_run(fails, repeats), _blocking(min_repeats=1))
    assert decision.outcome == outcome
    found = decision.artifact["always_failing"]
    assert found["applies"] == (repeats >= 2)
    lists = {key: found[key] for key in ("blocking", "pre_existing", "sometimes_in_baseline")}
    assert lists == {key: ["c007"] if key == listed else [] for key in lists}
    reasons = [(reason["code"], reason["where"]) for reason in decision.artifact["reasons"]]
    assert (("question_always_fails", "c007") in reasons) == (listed == "blocking")
    if listed == "blocking":
        assert decision.exit_code == 10
        # The quality rule alone lets it through: one question in forty is a loss of 0.02.
        assert [rule["verdict"] for rule in decision.artifact["rules"]] == ["pass"]


def test_the_report_names_the_questions() -> None:
    texts = {
        name: markdown_text(decide(_run(ALWAYS[name][0]), _blocking()).artifact)
        for name in ("never in the baseline, 3 repeats", "always in the baseline too")
    }
    assert "- c007: new, never failed in the baseline" in texts["never in the baseline, 3 repeats"]
    assert "- `question_always_fails` at c007" in texts["never in the baseline, 3 repeats"]
    assert (
        "- c007: pre-existing always-failing, does not block" in texts["always in the baseline too"]
    )
    once = markdown_text(decide(_run(_always(), 1), _blocking(min_repeats=1)).artifact)
    assert "Not applicable: one repeat" in once


def test_a_policy_can_list_without_blocking() -> None:
    decision = decide(_run(_always()), _blocking(block_always_failing=False))
    assert decision.outcome == "pass"
    assert decision.artifact["always_failing"]["blocking"] == ["c007"]
    assert "none of them blocks" in markdown_text(decision.artifact)


def test_policy_version_1_does_not_know_the_rule() -> None:
    decision = decide(_run(_always()), policy())
    assert decision.outcome == "pass"
    assert "always_failing" not in decision.artifact


def test_the_order_of_the_outcomes_stays() -> None:
    """Invalid, then A/A, then regression. The questions are named in every case."""
    three = decide(_run(lambda arm, case, repeat: arm == "candidate" and case < 3), _blocking())
    assert (three.outcome, three.exit_code) == ("invalid", 11)
    assert three.artifact["always_failing"]["blocking"] == ["c000", "c001", "c002"]
    codes = [reason["code"] for reason in three.artifact["reasons"]]
    assert codes == ["failure_rate_exceeded", *["question_always_fails"] * 3]
    two = decide(_run(lambda arm, case, repeat: arm == "candidate" and case < 2), _blocking())
    assert two.outcome == "regression"
    run = _run(_always())
    for answer in run["arms"]["repeat"]["answers"]:
        answer["results"]["quality"] = score(0.2)
    unlike = decide(saved_run(arms=run["arms"]), _blocking())
    assert (unlike.outcome, unlike.artifact["aa"]["status"]) == ("inconclusive", "FAIL")
    assert unlike.artifact["always_failing"]["blocking"] == ["c007"]


def test_a_question_that_starts_to_fail_blocks_the_command(world: World, tmp_path: Path) -> None:
    """Through the real command: the reworded prompt breaks one question, exit code 10."""
    _registered(world, "baseline", "reworded")
    cases = Path(DATASET, "cases-development.jsonl").read_text(encoding="utf-8")
    question = json.loads(cases.splitlines()[0])["question"]
    reworded = json.loads((ROOT / "release/prompts/reworded.json").read_text("utf-8"))["system"]

    class Breaks(StubProvider):
        def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
            if system == reworded and question in user:
                raise ProviderError("timeout", "stub-chat", "no")
            return super().chat(system, user, schema)

    world.provider = Breaks
    path = tmp_path / "policy.json"
    rules = [{"metric": "groundedness_lexical", "max_regression": 0.1}]
    path.write_text(json.dumps(_blocking(quality=rules).content.as_dict()), encoding="utf-8")
    assert _check(path, *BOTH) == main.Exit.REGRESSION
    blocking = _artifact()["always_failing"]["blocking"]
    assert len(blocking) == 1
    assert json.loads(world.decisions.kept[0])["always_failing"]["blocking"] == blocking


# ----- the mutants of the audit


def test_an_aa_comparison_without_data_is_not_a_pass() -> None:
    """M21. Without the figures of one rule the status is NOT_RUN, whatever the others say."""
    run = saved_run()
    for answer in run["arms"]["repeat"]["answers"]:
        answer["results"].clear()
    found = decide(saved_run(arms=run["arms"]), policy(latency={"max_p95_ratio": 1.5}))
    assert found.outcome == "invalid"
    assert found.artifact["aa"]["status"] == "NOT_RUN"
    assert ("aa_not_run", None) in [
        (reason["code"], reason["where"]) for reason in found.artifact["reasons"]
    ]
    old = decide(as_format_1(saved_run(arms=run["arms"])), policy(), None, None)
    assert old.artifact["aa"]["status"] == "NOT_RUN"


def test_an_aa_comparison_beside_an_invalid_decision_is_not_a_pass() -> None:
    assert decide(saved_run(), policy()).artifact["aa"]["status"] == "PASS"
    bad = decide(_run(lambda arm, case, repeat: arm == "candidate"), policy())
    assert (bad.outcome, bad.artifact["aa"]["status"]) == ("invalid", "INVALID")


class Counting(PromptedStub):
    asked = 0

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        Counting.asked += 1
        return super().chat(system, user, schema)


def test_another_retrieval_or_user_form_is_found_before_the_first_question(
    world: World, policy_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M23 and M24. Both also have a hash in the run that the decision compares."""
    _registered(world, "baseline", "reworded")
    world.provider = Counting
    Counting.asked = 0

    class OtherEmbedding(Counting):
        def identity(self, model: str) -> ModelIdentity:
            found = super().identity(model)
            digest = "other" if model == self.embedding_model else found.digest
            return ModelIdentity(found.provider, found.model, digest)

    with monkeypatch.context() as patch:
        patch.setattr(releases, "user_form", lambda: "{question} {text}")
        assert _check(policy_file, *BOTH, "--output", "form") == main.Exit.INVALID
    world.provider = OtherEmbedding
    assert _check(policy_file, *BOTH, "--output", "search") == main.Exit.INVALID
    for folder in ("form", "search"):
        assert _artifact(folder)["reasons"][0]["code"] == "metadata_mismatch"
        assert _artifact(folder)["arms"] == {}
    assert Counting.asked == 0


@pytest.mark.parametrize("what", ["form", "search"])
def test_what_ran_is_compared_again_by_its_hash(
    world: World, policy_file: Path, monkeypatch: pytest.MonkeyPatch, what: str
) -> None:
    """The check before the run is switched off: the decision still finds it."""
    _registered(world, "baseline", "reworded")
    monkeypatch.setattr(release.Side, "problem", lambda self: None)
    if what == "form":
        monkeypatch.setattr(releases, "user_form", lambda: "{question} {text}")
    else:
        own = releases.retrieval_in_use
        monkeypatch.setattr(
            releases,
            "retrieval_in_use",
            lambda *given: own(*given).model_copy(update={"top_k": 9}),
        )
    assert _check(policy_file, *BOTH) == main.Exit.INVALID
    assert {reason["where"] for reason in _artifact()["reasons"]} == {
        "baseline",
        "candidate",
        "repeat",
    }
    assert {reason["code"] for reason in _artifact()["reasons"]} == {"metadata_mismatch"}


def test_the_cost_of_a_failed_answer_stays_unknown(
    world: World, policy_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M28. The call may have cost something before it failed: that is unknown, not zero.

    With prices, because a call of a local model costs nothing whatever happened to it."""
    paid = {"kind": "metered", "input_per_million": "1", "output_per_million": "1"}
    prices = {
        "catalog_version": "test",
        "currency": "USD",
        "entries": [{"provider": "stub", "model": "*"} | paid],
    }
    catalog = Catalog.from_json(json.dumps(prices))
    monkeypatch.setattr(release, "load_catalog", lambda: catalog)
    _registered(world, "baseline", "reworded")
    asked: list[int] = []

    class Once(PromptedStub):
        def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
            asked.append(1)
            if len(asked) == 5:
                raise ProviderError("timeout", "stub-chat", "no")
            return super().chat(system, user, schema)

    world.provider = Once
    _check(policy_file, *BOTH)
    run = json.loads(Path("release-check/saved-run.json").read_text(encoding="utf-8"))
    failed = [a for a in run["arms"]["baseline"]["answers"] if a["error"] is not None]
    assert [(one["cost"]["amount"], one["cost"]["state"]) for one in failed] == [(None, "unknown")]
    assert (failed[0]["input_tokens"], failed[0]["output_tokens"]) == (None, None)
    cost = _artifact()["arms"]["baseline"]["cost"]
    assert (cost["unknown_answers"], "unknown" in cost["states"]) == (1, True)
    assert "1 unknown" in Path("release-check/decision.md").read_text(encoding="utf-8")


def test_the_old_and_the_new_decision_have_their_own_mark() -> None:
    new = decide(saved_run(), policy()).artifact
    old = decide(as_format_1(saved_run()), policy(), None, None).artifact
    assert markdown_text(new).startswith("<!-- driftwatch-decision/2 -->")
    assert markdown_text(old).startswith("<!-- driftwatch-decision/1 -->")
    assert json_text(new) != json_text(old)
