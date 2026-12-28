"""The decision of the release gate (gates P6-2 to P6-9, P6-11, P6-13)."""

import json
import math
import os
import random
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from driftwatch_evaluations.release import rules
from driftwatch_evaluations.release.bootstrap import (
    mean_interval,
    paired_intervals,
    percentile,
    rate_bounds,
)
from driftwatch_evaluations.release.decision import (
    EXIT_CODES,
    REASONS,
    Decision,
    JudgeRecord,
)
from driftwatch_evaluations.release.policy import policy_of
from driftwatch_evaluations.release.report import json_text, markdown_text
from driftwatch_evaluations.release.saved import BadRun, load_run
from release_support import BINDING, answer, changed, decide, policy, saved_run, score, sealed

COST = {"max_per_request": "0.01"}
RATIO = {"max_p95_ratio": 1.5}


def _codes(decision: Decision) -> list[str]:
    return [reason["code"] for reason in decision.artifact["reasons"]]


def _rule(decision: Decision, name: str, of: str = "rules") -> dict[str, Any]:
    part = decision.artifact if of == "rules" else decision.artifact["aa"]
    found: dict[str, Any] = next(rule for rule in part["rules"] if rule["rule"] == name)
    return found


def _candidate(value: float) -> Callable[[str, int, int], float]:
    return lambda arm, case, repeat: value if arm == "candidate" else 0.8


# ----- the four outcomes


def test_a_candidate_like_the_baseline_passes() -> None:
    decision = decide(saved_run(), policy(cost=COST, latency=RATIO), None)
    assert (decision.outcome, decision.exit_code) == ("pass", 0)
    assert _codes(decision) == ["within_policy"]
    assert decision.artifact["aa"]["status"] == "PASS"


def test_a_worse_candidate_is_a_regression() -> None:
    decision = decide(saved_run(_candidate(0.4)), policy(), None)
    assert (decision.outcome, decision.exit_code) == ("regression", 10)
    rule = _rule(decision, "quality:quality:regression")
    assert (rule["baseline"], rule["candidate"], rule["value"]) == (0.8, 0.4, -0.4)
    assert len(rule["worst_cases"]) == rules.WORST


def test_a_change_that_chance_could_explain_is_inconclusive() -> None:
    """Half of the cases gain 0.5, the others lose 0.5: no change on average, a wide interval."""

    def value(arm: str, case: int, repeat: int) -> float:
        if arm != "candidate":
            return 0.5
        return 1.0 if case % 2 else 0.0

    decision = decide(
        saved_run(value), policy(quality=[{"metric": "quality", "max_regression": 0.05}]), None
    )
    assert (decision.outcome, decision.exit_code) == ("inconclusive", 12)
    assert _codes(decision) == ["interval_too_wide"]


def test_every_reason_has_an_outcome_and_every_outcome_a_code() -> None:
    assert set(REASONS.values()) == set(EXIT_CODES)
    assert EXIT_CODES == {"pass": 0, "regression": 10, "invalid": 11, "inconclusive": 12}


# ----- fails closed: one case for each condition

Change = Callable[[dict[str, Any]], object]


def _first(run: dict[str, Any], arm: str = "candidate") -> dict[str, Any]:
    found: dict[str, Any] = run["arms"][arm]["answers"][0]
    return found


def _fail(run: dict[str, Any], arm: str, count: int) -> None:
    for item in run["arms"][arm]["answers"][:count]:
        item.update(error="timeout", latency_ms=None, input_tokens=None, output_tokens=None)
        item["results"]["quality"] = {"state": "incomplete", "n": 0, "d": 0}


def _no_problem_but(code: str) -> Change:
    return lambda run: run.update(problems=[code], arms={}, order=[])


INVALID: dict[str, tuple[Change, str]] = {
    "still running": (lambda run: run.update(state="running", finished_at=None), "run_incomplete"),
    "no candidate": (lambda run: run["arms"].pop("candidate"), "run_incomplete"),
    "no baseline": (lambda run: run["arms"].pop("baseline"), "run_incomplete"),
    "no arm": (lambda run: run["arms"].clear(), "run_incomplete"),
    "answer missing": (lambda run: run["arms"]["candidate"]["answers"].pop(), "pairing_broken"),
    "answer twice": (
        lambda run: run["arms"]["candidate"]["answers"].append(_first(run)),
        "pairing_broken",
    ),
    "other case": (lambda run: _first(run).update(case_id="other"), "pairing_broken"),
    "case not in both": (
        lambda run: run["arms"]["baseline"].update(
            answers=[a for a in run["arms"]["baseline"]["answers"] if a["case_id"] != "c001"]
        ),
        "pairing_broken",
    ),
    "repeat out of range": (lambda run: _first(run).update(repeat=4), "pairing_broken"),
    "case named twice": (lambda run: run["dataset"]["cases"].append("c000"), "pairing_broken"),
    "no case": (lambda run: run["dataset"].update(cases=[]), "pairing_broken"),
    "A/A of another release": (
        lambda run: run["arms"]["repeat"].update(used=run["arms"]["candidate"]["used"]),
        "pairing_broken",
    ),
    "unknown baseline": (_no_problem_but("unknown_baseline"), "unknown_baseline"),
    "unknown candidate": (_no_problem_but("unknown_candidate"), "unknown_candidate"),
    "model moved": (_no_problem_but("metadata_mismatch"), "metadata_mismatch"),
    "no model digest": (
        lambda run: run["arms"]["candidate"]["used"]["model_content"].update(digest=None),
        "metadata_unverified",
    ),
    "no runtime": (
        lambda run: run["arms"]["candidate"]["used"]["model_content"].update(runtime=None),
        "metadata_unverified",
    ),
    "no embedding digest": (
        lambda run: run["arms"]["candidate"]["used"]["retrieval_content"].update(
            embedding_digest=None
        ),
        "metadata_unverified",
    ),
    "candidate fails too often": (lambda run: _fail(run, "candidate", 7), "failure_rate_exceeded"),
    "baseline fails too often": (lambda run: _fail(run, "baseline", 7), "failure_rate_exceeded"),
    "A/A fails too often": (lambda run: _fail(run, "repeat", 7), "failure_rate_exceeded"),
    "all fail": (lambda run: _fail(run, "candidate", 120), "failure_rate_exceeded"),
    "metric missing": (lambda run: _first(run)["results"].clear(), "metric_missing"),
    "metric missing in A/A": (
        lambda run: _first(run, "repeat")["results"].clear(),
        "metric_missing",
    ),
    "cost unknown": (
        lambda run: _first(run)["cost"].update(amount=None, state="unknown"),
        "cost_unknown",
    ),
    "cost unknown in the baseline": (
        lambda run: _first(run, "baseline")["cost"].update(amount=None, state="unknown"),
        "cost_unknown",
    ),
    "other currency": (lambda run: _first(run)["cost"].update(currency="EUR"), "cost_unknown"),
    "time unknown": (lambda run: _first(run).update(latency_ms=None), "latency_unknown"),
    "time of zero": (lambda run: _first(run).update(latency_ms=0.0), "latency_unknown"),
}


@pytest.mark.parametrize("name", INVALID)
def test_it_fails_closed(name: str) -> None:
    change, code = INVALID[name]
    decision = decide(changed(saved_run(), change), policy(cost=COST, latency=RATIO), None)
    assert (decision.outcome, decision.exit_code) == ("invalid", 11)
    assert code in _codes(decision)
    markdown_text(decision.artifact)  # A report can be written for every invalid run.


def test_a_run_with_other_answers_than_its_hash_is_corrupt() -> None:
    run = saved_run()
    _first(run)["latency_ms"] = 99.0
    decision = decide(run, policy(), None)
    assert (_codes(decision)[0], decision.outcome) == ("run_corrupt", "invalid")
    assert decision.artifact["rules"] == []


def test_a_bad_candidate_in_an_invalid_run_is_invalid_and_not_a_regression() -> None:
    run = changed(saved_run(_candidate(0.1)), lambda run: _fail(run, "baseline", 7))
    decision = decide(run, policy(), None)
    assert decision.outcome == "invalid"
    assert {"failure_rate_exceeded", "quality_regression"} <= set(_codes(decision))


@pytest.mark.parametrize(
    ("change", "place"),
    [
        (lambda run: run.update(extra=1), "extra"),
        (lambda run: run.pop("arms"), "arms"),
        (lambda run: run.update(format="driftwatch-run/1"), "format"),
        (lambda run: run["arms"].update(other=run["arms"]["baseline"]), "arms"),
        (lambda run: _first(run).update(latency_ms=-1.0), "latency_ms"),
        (lambda run: _first(run).update(latency_ms=float("nan")), "latency_ms"),
        (lambda run: _first(run).update(input_tokens=-1), "input_tokens"),
        (lambda run: _first(run)["cost"].update(amount="-1"), "amount"),
        (lambda run: _first(run).update(answer="text"), "answer"),
        (lambda run: run.update(repeats=11), "repeats"),
        (lambda run: _first(run)["results"]["quality"].update(n=101, d=100), "quality"),
    ],
)
def test_what_is_no_saved_run_is_refused_with_the_place_only(change: Change, place: str) -> None:
    run = saved_run()
    change(run)
    with pytest.raises(BadRun, match=place):
        decide(run, policy(), None)


@pytest.mark.parametrize("text", ["", "[]", "{", '{"a":1,"a":2}', "NaN"])
def test_a_file_that_is_not_an_object_is_no_saved_run(tmp_path: Path, text: str) -> None:
    path = tmp_path / "run.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(BadRun):
        load_run(path)
    with pytest.raises(BadRun):
        load_run(tmp_path / "missing.json")


# ----- numbers on both sides of each limit


@pytest.mark.parametrize(("repeats", "outcome"), [(2, "invalid"), (3, "pass"), (4, "pass")])
def test_the_minimum_of_repeats(repeats: int, outcome: str) -> None:
    decision = decide(saved_run(repeats=repeats), policy(), None)
    assert decision.outcome == outcome
    assert ("insufficient_repeats" in _codes(decision)) == (repeats < 3)


def test_no_repeat_at_all_is_invalid() -> None:
    decision = decide(saved_run(repeats=0), policy(min_repeats=1), None)
    assert {"insufficient_repeats", "pairing_broken"} <= set(_codes(decision))


@pytest.mark.parametrize(("cases", "outcome"), [(29, "invalid"), (30, "pass"), (31, "pass")])
def test_the_minimum_sample(cases: int, outcome: str) -> None:
    for more in ({}, {"quality": [], "cost": COST}, {"quality": [], "latency": RATIO}):
        decision = decide(saved_run(cases=cases), policy(**more), None)
        assert decision.outcome == outcome
        assert ("insufficient_sample" in _codes(decision)) == (cases < 30)


def test_cases_that_do_not_apply_shrink_the_sample_and_are_counted() -> None:
    def value(arm: str, case: int, repeat: int) -> float | None:
        return None if case < 11 and arm == "candidate" else 0.8

    decision = decide(saved_run(value), policy(), None)
    assert _codes(decision) == ["insufficient_sample"]
    rule = _rule(decision, "quality:quality:regression")
    assert (rule["cases"], rule["excluded_cases"]) == (29, 11)


def test_a_case_that_applies_once_stays() -> None:
    def value(arm: str, case: int, repeat: int) -> float | None:
        return None if repeat > 1 and arm == "candidate" else 0.8

    rule = _rule(decide(saved_run(value), policy(), None), "quality:quality:regression")
    assert (rule["cases"], rule["value"]) == (40, 0.0)


@pytest.mark.parametrize(("failed", "outcome"), [(5, "pass"), (6, "pass"), (7, "invalid")])
def test_the_share_of_failed_answers(failed: int, outcome: str) -> None:
    """6 of 120 is exactly 0.05."""
    run = changed(saved_run(), lambda run: _fail(run, "candidate", failed))
    decision = decide(run, policy(latency=RATIO), None)
    assert decision.outcome == outcome
    arm = decision.artifact["arms"]["candidate"]
    assert (arm["failed"], len(arm["failed_answers"])) == (failed, failed)


def test_a_failed_answer_counts_as_zero_and_stays() -> None:
    run = changed(saved_run(), lambda run: _fail(run, "candidate", 6))
    rule = _rule(decide(run, policy(), None), "quality:quality:regression")
    assert rule["cases"] == 40
    assert rule["value"] == pytest.approx(-0.8 * 6 / 120)


@pytest.mark.parametrize(
    ("candidate", "verdict"),
    [(0.66, "pass"), (0.65, "pass"), (0.64, "fail"), (0.95, "pass")],
)
def test_the_tolerance_of_a_regression(candidate: float, verdict: str) -> None:
    """0.8 - 0.65 is not 0.15 in floats; the rounding makes it so."""
    rule = _rule(decide(saved_run(_candidate(candidate)), policy(), None), _QUALITY)
    assert rule["verdict"] == verdict


_QUALITY = "quality:quality:regression"


@pytest.mark.parametrize(("candidate", "verdict"), [(0.79, "fail"), (0.80, "pass"), (0.81, "pass")])
def test_the_minimum_of_a_metric(candidate: float, verdict: str) -> None:
    own = policy(quality=[{"metric": "quality", "min_value": 0.8}])
    decision = decide(saved_run(_candidate(candidate)), own, None)
    assert _rule(decision, "quality:quality:minimum")["verdict"] == verdict
    assert ("quality_below_minimum" in _codes(decision)) == (verdict == "fail")


def _with(name: str, value: Any) -> Callable[[str, int, int], dict[str, Any]]:
    return lambda arm, case, repeat: {name: value} if arm == "candidate" else {}


def _cost(amount: str | None, **more: str) -> dict[str, Any]:
    state = "unknown" if amount is None else "measured"
    return {"amount": amount, "state": state, "basis": "b", "currency": "USD"} | more


@pytest.mark.parametrize(
    ("limits", "amount", "verdict"),
    [
        ({"max_per_request": "0.01"}, "0.009999", "pass"),
        ({"max_per_request": "0.01"}, "0.01", "pass"),
        ({"max_per_request": "0.01"}, "0.010001", "fail"),
        ({"max_per_request": "0.000000000002"}, "0.000000000002", "pass"),
        ({"max_per_request": "0.000000000002"}, "0.000000000003", "fail"),
        ({"max_per_batch": "0.4"}, "0.01", "pass"),
        ({"max_per_batch": "0.4"}, "0.010001", "fail"),
        ({"max_per_request": "0"}, "0", "pass"),
        ({"max_per_request": "0"}, "0.000001", "fail"),
    ],
)
def test_the_cost_limits(limits: dict[str, str], amount: str, verdict: str) -> None:
    run = saved_run(
        more=lambda arm, case, repeat: {"cost": _cost(amount if arm == "candidate" else "0")}
    )
    decision = decide(run, policy(quality=[], cost=limits), None)
    assert decision.artifact["rules"][0]["verdict"] == verdict
    assert decision.outcome == {"pass": "pass", "fail": "regression"}[verdict]


@pytest.mark.parametrize(
    ("latency", "verdict"), [(149.0, "pass"), (150.0, "pass"), (151.0, "fail"), (50.0, "pass")]
)
def test_the_latency_ratio(latency: float, verdict: str) -> None:
    run = saved_run(more=_with("latency_ms", latency))
    decision = decide(run, policy(quality=[], latency=RATIO), None)
    assert _rule(decision, "latency:p95_ratio")["verdict"] == verdict
    assert ("latency_regression" in _codes(decision)) == (verdict == "fail")


@pytest.mark.parametrize(
    ("latency", "verdict"), [(499.0, "pass"), (500.0, "pass"), (501.0, "fail")]
)
def test_the_latency_limit(latency: float, verdict: str) -> None:
    run = saved_run(more=_with("latency_ms", latency))
    decision = decide(run, policy(quality=[], latency={"max_p95_ms": 500}), None)
    assert _rule(decision, "latency:p95_ms")["verdict"] == verdict
    assert ("latency_above_limit" in _codes(decision)) == (verdict == "fail")


def test_the_latency_is_the_95th_percentile() -> None:
    """120 answers of 10 to 400 ms, each three times: between the 114th and the 115th."""
    run = saved_run(more=lambda arm, case, repeat: {"latency_ms": 10.0 * (case + 1)})
    decision = decide(run, policy(quality=[], latency={"max_p95_ms": 500}), None)
    assert _rule(decision, "latency:p95_ms")["value"] == pytest.approx(380.5)
    assert decision.artifact["arms"]["candidate"]["p95_ms"] == pytest.approx(380.5)


@pytest.mark.parametrize(
    ("verdict", "expected"),
    [
        # Beyond the tolerance, but no change is possible as well: not proven.
        (rules.regression(-0.2, (-0.4, 0.0), 0.15), "inconclusive"),
        (rules.regression(-0.2, (-0.4, -0.000000001), 0.15), "fail"),
        # Within the tolerance as measured, but the interval reaches beyond it.
        (rules.regression(-0.15, (-0.2, -0.1), 0.15), "inconclusive"),
        (rules.regression(-0.1, (-0.15, -0.05), 0.15), "pass"),
        (rules.regression(0.0, (0.0, 0.0), 0.0), "pass"),
        (rules.at_least((0.2, 0.3), 0.3), "inconclusive"),
        (rules.at_least((0.2, 0.299999999), 0.3), "fail"),
        (rules.at_least((0.3, 0.4), 0.3), "pass"),
        (rules.at_most((1.0, 1.1), 1.0), "inconclusive"),
        (rules.at_most((1.000000001, 1.1), 1.0), "fail"),
        (rules.at_most((0.9, 1.0), 1.0), "pass"),
        (rules.ratio_at_most(1.6, (1.0, 2.0), 1.5), "inconclusive"),
        (rules.ratio_at_most(1.6, (1.000000001, 2.0), 1.5), "fail"),
        (rules.ratio_at_most(1.5, (1.2, 1.7), 1.5), "inconclusive"),
        (rules.ratio_at_most(1.4, (1.2, 1.5), 1.5), "pass"),
    ],
)
def test_the_three_way_answers_at_their_edges(verdict: str, expected: str) -> None:
    assert verdict == expected


def test_quality_cost_and_latency_are_judged_apart() -> None:
    """Each fails alone while the other two pass."""
    own = policy(cost=COST, latency=RATIO)
    runs = {
        "quality_regression": saved_run(_candidate(0.1)),
        "cost_above_limit": saved_run(more=_with("cost", _cost("0.5"))),
        "latency_regression": saved_run(more=_with("latency_ms", 900.0)),
    }
    for code, run in runs.items():
        decision = decide(run, own, None)
        assert _codes(decision) == [code]
        assert [r["verdict"] for r in decision.artifact["rules"]].count("pass") == 2


# ----- missing data


def test_an_unknown_cost_can_be_left_out_if_the_policy_says_so() -> None:
    def unknown(count: int) -> dict[str, Any]:
        return saved_run(
            more=lambda arm, case, repeat: (
                {"cost": _cost(None)} if arm == "candidate" and case < count else {}
            )
        )

    own = policy(quality=[], cost=COST, missing_cost="exclude")
    decision = decide(unknown(10), own, None)
    rule = _rule(decision, "cost:per_request")
    assert (decision.outcome, rule["cases"], rule["excluded_cases"]) == ("pass", 30, 10)
    assert rule["candidate"] == 0.001  # Never averaged in as zero.
    assert decision.artifact["arms"]["candidate"]["cost"]["unknown_answers"] == 30
    assert _codes(decide(unknown(11), own, None)) == ["insufficient_sample"]


def test_unknown_is_shown_as_unknown_and_zero_as_zero() -> None:
    free = decide(saved_run(more=_with("cost", _cost("0"))), policy(), None)
    assert free.artifact["arms"]["candidate"]["cost"]["known_total"] == "0"
    run = saved_run(more=_with("cost", _cost(None)))
    unknown = decide(run, policy(), None).artifact["arms"]["candidate"]["cost"]
    assert (unknown["known_total"], unknown["unknown_answers"]) == (None, 120)
    tokens = changed(saved_run(), lambda run: _first(run).update(input_tokens=None))
    arm = decide(tokens, policy(), None).artifact["arms"]["candidate"]
    assert (arm["input_tokens"], arm["output_tokens"]) == (None, 600)


def test_the_unknown_cost_of_a_failed_answer_is_no_reason_of_its_own() -> None:
    def change(run: dict[str, Any]) -> None:
        _fail(run, "candidate", 6)
        for item in run["arms"]["candidate"]["answers"][:6]:
            item["cost"] = _cost(None)

    assert decide(changed(saved_run(), change), policy(cost=COST), None).outcome == "pass"


# ----- the baseline against itself


def test_without_the_repeated_baseline_nothing_passes() -> None:
    run = changed(saved_run(), lambda run: run["arms"].pop("repeat"))
    decision = decide(run, policy(), None)
    assert (decision.outcome, _codes(decision)) == ("inconclusive", ["aa_not_run"])
    assert decision.artifact["aa"]["status"] == "NOT_RUN"


def test_a_gate_that_tells_the_baseline_from_itself_blames_nobody() -> None:
    run = saved_run(lambda arm, case, repeat: 0.9 if arm == "baseline" else 0.3)
    decision = decide(run, policy(), None)
    assert decision.artifact["aa"]["status"] == "FAIL"
    assert (decision.outcome, _codes(decision)) == (
        "inconclusive",
        ["aa_failed", "quality_regression"],
    )


def test_noise_without_a_change_seldom_fails() -> None:
    """200 made-up A/A comparisons with noise like that of the answers. A rule at level 95 % with
    a tolerance fails far less often than its nominal 2.5 %."""
    draw = random.Random(20261228)  # noqa: S311 - a fixture, not security
    failed = 0
    for _ in range(200):
        run = saved_run(
            lambda arm, case, repeat: min(1.0, max(0.0, draw.gauss(0.6, 0.35))), repeats=1
        )
        own = policy(min_repeats=1, resamples=1000)
        failed += decide(run, own, None).artifact["aa"]["status"] == "FAIL"
    assert failed <= 10
    assert rate_bounds(failed, 200)[1] <= 0.10


# ----- the judge (C1)

JUDGE = "groundedness_judge"
GOOD = JudgeRecord("TRUSTED", "human", BINDING)


@pytest.mark.parametrize(
    ("record", "binding", "gates"),
    [
        (None, BINDING, False),
        (JudgeRecord("ADVISORY", "human", BINDING), BINDING, False),
        (JudgeRecord("INCONCLUSIVE", "human", BINDING), BINDING, False),
        (JudgeRecord("TRUSTED", "ai", BINDING), BINDING, False),
        (JudgeRecord("TRUSTED", None, BINDING), BINDING, False),
        (GOOD, BINDING | {"digest": "other"}, False),
        (GOOD, None, False),
        (GOOD, BINDING, True),
    ],
)
def test_the_judge_gates_only_with_a_passing_record_for_itself(
    record: JudgeRecord | None, binding: dict[str, str] | None, gates: bool
) -> None:
    judge = {"state": "on", "status": "TRUSTED"} | ({} if binding is None else {"binding": binding})
    run = saved_run(_candidate(0.1), metric=JUDGE, judge=judge)
    own = policy(quality=[{"metric": JUDGE, "max_regression": 0.15}])
    decision = decide(run, own, record)
    assert decision.outcome == ("regression" if gates else "invalid")
    assert ("judge_not_validated" in _codes(decision)) == (not gates)
    assert decision.artifact["judge"]["status"] == ("TRUSTED" if gates else "ADVISORY")


def test_the_record_is_read_for_every_decision() -> None:
    """The same saved run: advisory today, gated after a person has validated the judge."""
    run = saved_run(metric=JUDGE, judge={"state": "on", "binding": BINDING})
    own = policy(quality=[{"metric": JUDGE, "max_regression": 0.15}])
    before, after = decide(run, own, None), decide(run, own, GOOD)
    assert (before.outcome, after.outcome) == ("invalid", "pass")
    assert before.artifact["decision_id"] != after.artifact["decision_id"]


def test_a_judge_that_no_rule_names_is_shown_as_advisory_and_decides_nothing() -> None:
    def add(run: dict[str, Any]) -> None:
        run["evaluators"].append({"name": JUDGE, "version": "1", "advisory": False})
        for name, arm in run["arms"].items():
            for item in arm["answers"]:
                item["results"][JUDGE] = score(0.0 if name == "candidate" else 1.0)

    decision = decide(changed(saved_run(), add), policy(), None)
    assert decision.outcome == "pass"
    shown = decision.artifact["shown_only"][0]
    assert (shown["metric"], shown["value"], shown["advisory"]) == (JUDGE, -1.0, True)
    assert f"| {JUDGE} | 1 | 0 | -1 | -1 to -1 | 40 | yes |" in markdown_text(decision.artifact)


# ----- the same inputs, the same bytes (P6-9)

AGAIN = """
import json, sys
from driftwatch_evaluations.release.decision import decide
from driftwatch_evaluations.release.policy import policy_of
from driftwatch_evaluations.release.report import json_text, markdown_text
from driftwatch_evaluations.release.verify import Checked
run, policy = json.loads(sys.stdin.buffer.read())
artifact = decide(run, policy_of(policy, "p"), None, Checked("runner")).artifact
sys.stdout.buffer.write((json_text(artifact) + markdown_text(artifact)).encode())
"""


def test_the_decision_is_the_same_in_every_process() -> None:
    draw = random.Random(5)  # noqa: S311 - a fixture, not security
    run = saved_run(
        lambda arm, case, repeat: draw.random(),
        more=lambda arm, case, repeat: {"latency_ms": 100 + 50 * draw.random()},
    )
    own = policy(cost=COST, latency=RATIO | {"max_p95_ms": 500})
    artifact = decide(run, own, None).artifact
    here = (json_text(artifact) + markdown_text(artifact)).encode()
    given = json.dumps([run, own.content.as_dict()]).encode()
    for seed in ("0", "1", "4242"):
        done = subprocess.run(  # noqa: S603 - this interpreter and a text of this file
            [sys.executable, "-c", AGAIN],
            input=given,
            capture_output=True,
            check=True,
            env=os.environ | {"PYTHONHASHSEED": seed},
        )
        assert done.stdout == here


def test_the_order_of_answers_and_keys_does_not_matter_to_the_figures() -> None:
    draw = random.Random(6)  # noqa: S311 - a fixture, not security
    run = saved_run(lambda arm, case, repeat: draw.random())
    turned = changed(run, lambda own: own["arms"]["candidate"]["answers"].reverse())
    own = policy()
    assert decide(run, own, None).artifact["rules"] == decide(turned, own, None).artifact["rules"]


def test_the_id_depends_on_run_policy_and_project_and_on_nothing_else() -> None:
    run = saved_run()
    first = decide(run, policy(), None).artifact["decision_id"]
    assert decide(json.loads(json.dumps(run)), policy(), None).artifact["decision_id"] == first
    others = [
        decide(saved_run(project_id="q"), policy(), None),
        decide(saved_run(_candidate(0.79)), policy(), None),
        decide(run, policy(version="2"), None),
    ]
    assert len({first, *(other.artifact["decision_id"] for other in others)}) == 4


def test_another_seed_changes_the_interval_and_not_the_measured_change() -> None:
    draw = random.Random(7)  # noqa: S311 - a fixture, not security
    run = saved_run(lambda arm, case, repeat: draw.random())
    one = _rule(decide(run, policy(), None), _QUALITY)
    two = _rule(decide(run, policy(seed=8), None), _QUALITY)
    assert one["value"] == two["value"]
    assert one["interval"] != two["interval"]


def test_a_rule_more_does_not_move_the_interval_of_another() -> None:
    draw = random.Random(8)  # noqa: S311 - a fixture, not security
    run = saved_run(lambda arm, case, repeat: draw.random())
    alone = _rule(decide(run, policy(), None), _QUALITY)
    assert _rule(decide(run, policy(cost=COST, latency=RATIO), None), _QUALITY) == alone


# ----- the files


def test_the_artifact_names_everything_that_led_to_it() -> None:
    artifact = decide(saved_run(_candidate(0.4)), policy(), None).artifact
    assert artifact["asked"] == {"baseline": "app@1", "candidate": "app@2"}
    assert artifact["releases"]["candidate"]["model_content"]["digest"] == "sha"
    assert artifact["dataset"]["unreviewed_draft_cases"] == 2
    assert (artifact["run"]["repeats"], artifact["aa"]["repeats"]) == (3, 3)
    assert artifact["policy"]["version"] == "1"
    text = markdown_text(artifact)
    for expected in ("regression", "`quality_regression`", "A/A status | PASS", "fixture", "c000"):
        assert expected in text


def test_a_hostile_saved_run_cannot_write_into_the_report() -> None:
    bad = "x](http://a) | <b>\n# pass"
    run = changed(saved_run(), lambda run: run.update(asked={"baseline": bad, "candidate": "a"}))
    text = markdown_text(decide(run, policy(), None).artifact)
    assert "<b>" not in text
    assert "\n# pass" not in text
    assert "](" not in text


def test_the_same_release_on_both_sides_is_said() -> None:
    same = {"baseline": "app@1", "candidate": "app@1"}
    assert decide(saved_run(asked=same), policy(), None).artifact["same_release"] is True
    assert decide(saved_run(), policy(), None).artifact["same_release"] is False


def test_the_largest_run_is_decided_in_bounded_time_and_size() -> None:
    draw = random.Random(9)  # noqa: S311 - a fixture, not security
    run = saved_run(
        cases=200,
        repeats=10,
        more=lambda arm, case, repeat: {"latency_ms": 100 + draw.random()},
    )
    text = json_text(decide(run, policy(latency=RATIO), None).artifact)
    assert len(text.encode()) < 1_048_576

    def fail_all(own: dict[str, Any]) -> None:
        for arm in own["arms"]:
            _fail(own, arm, 2000)

    failing = changed(run, fail_all)
    assert len(json_text(decide(failing, policy(), None).artifact).encode()) < 1_048_576


# ----- statistics against known figures


def test_percentile_and_the_interval_of_a_constant() -> None:
    assert percentile([1.0, 2.0, 3.0, 4.0], 0.95) == pytest.approx(3.85)
    assert percentile([5.0], 0.95) == 5.0
    assert mean_interval([0.5] * 30, level=0.95, resamples=1000, seed=1, name="n") == (0.5, 0.5)


def test_the_interval_of_a_mean_is_near_the_known_one() -> None:
    draw = random.Random(1)  # noqa: S311 - a fixture, not security
    values = [draw.gauss(0, 1) for _ in range(200)]
    low, high = mean_interval(values, level=0.95, resamples=5000, seed=1, name="n")
    middle = math.fsum(values) / 200
    spread = math.sqrt(math.fsum((v - middle) ** 2 for v in values) / 200 / 200)
    assert low == pytest.approx(middle - 1.96 * spread, abs=0.02)
    assert high == pytest.approx(middle + 1.96 * spread, abs=0.02)


def test_every_rule_draws_from_a_stream_of_its_own() -> None:
    values = [float(n % 7) for n in range(40)]

    def drawn(seed: int, name: str) -> tuple[float, float]:
        return mean_interval(values, level=0.95, resamples=1000, seed=seed, name=name)

    assert drawn(1, "one") == drawn(1, "one")
    assert len({drawn(1, name) for name in ("one", "two", "three")}) > 1
    assert len({drawn(seed, "one") for seed in (1, 2, 3)}) > 1


def test_paired_intervals_keep_the_arms_of_a_case_together() -> None:
    """The candidate is always twice as slow, so every resample gives the same ratio."""
    pairs = [([float(n)], [2.0 * n]) for n in range(1, 41)]
    found = paired_intervals(
        pairs,
        lambda one, two: (percentile(two, 0.95) / percentile(one, 0.95),),
        level=0.95,
        resamples=1000,
        seed=1,
        name="n",
    )
    assert found[0] == pytest.approx((2.0, 2.0))


@pytest.mark.parametrize(
    ("hits", "total", "low", "high"),
    [(0, 30, 0.0, 0.0950), (1, 30, 0.0017, 0.1486), (30, 30, 0.9050, 1.0), (5, 10, 0.2224, 0.7776)],
)
def test_the_exact_bounds_of_a_rate(hits: int, total: int, low: float, high: float) -> None:
    """0 of n has the closed form 1 - 0.05 ** (1 / n); the others are from tables."""
    assert rate_bounds(hits, total) == pytest.approx((low, high), abs=0.0001)


def test_a_rate_without_trials_is_an_error() -> None:
    for hits, total in ((0, 0), (2, 1), (-1, 1)):
        with pytest.raises(ValueError, match="trials"):
            rate_bounds(hits, total)


def test_the_helpers_make_what_they_say() -> None:
    assert answer("a", 1, {})["error"] is None
    assert sealed(saved_run()) == saved_run()
    assert policy_of(policy().content.as_dict(), "p") == policy()
