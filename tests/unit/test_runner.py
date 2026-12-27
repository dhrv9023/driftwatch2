"""A run: repeats, denominators, reproducibility, and a judge that may be away
(gates P5-2, P5-3, P5-5, P5-8, P5-9)."""

import json
from collections.abc import Sequence
from typing import Any

import pytest
from driftwatch_evaluations import judge, runner
from driftwatch_evaluations.dataset import Case
from driftwatch_evaluations.evaluators import (
    Evaluator,
    Observation,
    Passage,
    Result,
    deterministic,
)
from driftwatch_evaluations.runner import CaseResult, Run, execute, start, summarise
from driftwatch_providers import ProviderError, StubProvider

PASSAGE = Passage("d#1", "d", "Samples are kept for 15 days in the local storage.")
ANSWERS = {
    "good": Observation("Samples are kept for 15 days.", ("d#1",), (PASSAGE,)),
    "bad": Observation("Kangaroos live in Australia.", (), (PASSAGE,)),
    "failed": Observation(error="model_timeout"),
    "terse": Observation("SIGHUP.", (), (PASSAGE,)),
    "silent": Observation("The passages do not contain the answer.", (), (PASSAGE,)),
}
CASES = [
    Case(
        case_id=name,
        question="How long are samples kept?",
        status="reviewed",
        provenance="made for this test",
        expected_documents=["d"],
        required_facts=[["15 days"]],
    )
    for name in ANSWERS
]


class Fixed:
    def describe(self) -> dict[str, Any]:
        return {"model": "fixed", "parameters": {"temperature": 0, "seed": 42}}

    def observe(self, case: Case) -> Observation:
        return ANSWERS[case.case_id]


def _run(evaluators: Sequence[Evaluator], repeats: int = 1, **changes: Any) -> Run:
    values: dict[str, Any] = {
        "project_id": "p",
        "kind": "fixture",
        "dataset": {"id": "test", "sha256": "0" * 64},
        "target": Fixed().describe(),
        "judge": {"state": "off"},
        "evaluators": evaluators,
        "cases": len(CASES),
        "repeats": repeats,
    }
    return start(**(values | changes))


def _done(evaluators: Sequence[Evaluator], repeats: int = 1, **changes: Any) -> Run:
    return execute(_run(evaluators, repeats, **changes), CASES, Fixed(), evaluators)


def _line(run: Run, name: str) -> dict[str, Any]:
    lines: list[dict[str, Any]] = run.as_dict()["summary"]
    return next(line for line in lines if line["name"] == name)


def test_every_case_stays_in_the_denominator() -> None:
    run = _done(deterministic(20))
    line = _line(run, "groundedness_lexical")
    counts = {state: line[state] for state in runner.STATES}
    assert counts == {"ok": 2, "incomplete": 1, "extraction_failed": 1, "not_applicable": 1}
    assert line["applicable"] == 4
    assert line["score"] == 0.25  # 1 good of 4 that apply: the failures count as 0.
    assert line["score_of_complete"] == 0.5
    assert run.incomplete == 7  # All five for "failed", the two that need claims for "terse".


def test_a_killed_run_owes_its_missing_results() -> None:
    evaluators = deterministic(20)
    run = _run(evaluators)

    class Killed(Fixed):
        def observe(self, case: Case) -> Observation:
            if case.case_id == "failed":
                raise KeyboardInterrupt
            return super().observe(case)

    with pytest.raises(KeyboardInterrupt):
        execute(run, CASES, Killed(), evaluators)
    record = run.as_dict()
    assert record["state"] == "running"
    assert record["finished_at"] is None
    assert len(record["results"]) == 10
    line = _line(run, "groundedness_lexical")
    assert (line["missing"], line["applicable"]) == (3, 5)
    assert run.incomplete == 15


def test_repeats_are_recorded_one_by_one() -> None:
    run = _done(deterministic(20), repeats=3)
    record = run.as_dict()
    assert record["repeats"] == 3
    assert record["target"]["parameters"] == {"temperature": 0, "seed": 42}
    assert len(record["results"]) == record["expected_results"] == 3 * 5 * 5
    assert {(r["case_id"], r["repeat"]) for r in record["results"]} == {
        (case.case_id, repeat) for case in CASES for repeat in (1, 2, 3)
    }


@pytest.mark.parametrize("repeats", [0, 21, -1])
def test_the_number_of_repeats_is_bounded(repeats: int) -> None:
    with pytest.raises(ValueError, match="repeats"):
        _run(deterministic(20), repeats)


def test_the_same_configuration_gives_the_same_results() -> None:
    first, second = _done(deterministic(20)), _done(deterministic(20))
    assert first.run_id != second.run_id
    assert first.configuration_sha256 == second.configuration_sha256
    assert first.results_sha256 == second.results_sha256


@pytest.mark.parametrize(
    "changed",
    [
        {"dataset": {"id": "test", "sha256": "1" * 64}},
        {"target": {"model": "other"}},
        {"judge": {"state": "on"}},
        {"kind": "stub"},
        {"repeats": 2},
        {"evaluators": deterministic(20)[:4]},
    ],
)
def test_any_other_configuration_has_another_hash(changed: dict[str, Any]) -> None:
    evaluators = changed.pop("evaluators", deterministic(20))
    repeats = changed.pop("repeats", 1)
    other = _run(evaluators, repeats, **changed)
    assert other.configuration_sha256 != _run(deterministic(20)).configuration_sha256


def _with_judge(provider: StubProvider, *, advisory: bool = True) -> tuple[Evaluator, ...]:
    judged = judge.JudgeGroundedness(provider, judge.PROMPTS["1"], 20, advisory=advisory)
    return (*deterministic(20), judged)


@pytest.mark.parametrize("kind", ["unavailable", "timeout", "model_not_installed", "internal"])
def test_without_the_judge_every_other_figure_is_the_same(kind: Any) -> None:
    alone = _done(deterministic(20)).as_dict()
    broken = StubProvider(failure=ProviderError(kind, "m", "a reason"))
    run = _done(_with_judge(broken))
    others = [r for r in run.as_dict()["results"] if r["evaluator"] != judge.EVALUATOR]
    assert others == alone["results"]
    line = _line(run, judge.EVALUATOR)
    assert (line["ok"], line["score"]) == (0, 0.0)
    assert run.state == "completed"
    assert run.incomplete > 0


@pytest.mark.parametrize("advisory", [True, False])
def test_the_advisory_flag_is_in_every_judge_result_and_in_the_summary(advisory: bool) -> None:
    answer = json.dumps({"verdict": "supported", "evidence": ["d#1"]})
    evaluators = _with_judge(StubProvider(answer=answer), advisory=advisory)
    flagged = [judge.EVALUATOR] if advisory else []
    run = _done(evaluators, advisory=flagged)
    own = [r for r in run.as_dict()["results"] if r["evaluator"] == judge.EVALUATOR]
    assert len(own) == len(CASES)
    assert {r["advisory"] for r in own} == {advisory}
    assert _line(run, judge.EVALUATOR)["advisory"] is advisory
    assert not any(r["advisory"] for r in run.as_dict()["results"] if r not in own)


def test_a_partly_judged_case_is_not_complete() -> None:
    result = Result(judge.EVALUATOR, "1", "ok", 1, 2, True, "timeout", {"without_verdict": 1})
    run = _run(_with_judge(StubProvider())[-1:], cases=1)
    run.results.append(CaseResult("good", 1, result))
    assert run.incomplete == 1


def test_a_summary_without_an_applicable_case_has_no_score() -> None:
    evaluator = {"name": "e", "version": "1", "advisory": False}
    (line,) = summarise([], [evaluator], 0)
    assert (line["score"], line["score_of_complete"], line["applicable"]) == (None, None, 0)


def test_the_sink_sees_every_result_at_once() -> None:
    seen: list[CaseResult] = []
    evaluators = deterministic(20)
    run = execute(_run(evaluators), CASES, Fixed(), evaluators, sink=seen.append)
    assert seen == run.results


def test_the_record_holds_no_text() -> None:
    text = json.dumps(_done(deterministic(20)).as_dict())
    for part in ("Kangaroos", "Samples", "How long", "SIGHUP"):
        assert part not in text


def test_the_pooled_figures_hold_the_claims_of_a_failed_case() -> None:
    """P5-F5: a judge without one verdict leaves its claims below the line."""
    line = {"evaluator": "e", "state": "ok", "numerator": 2, "denominator": 3}
    failed = {"evaluator": "e", "state": "incomplete", "numerator": 0, "denominator": 4}
    found = summarise([line, failed], [{"name": "e", "version": "1"}], 2)[0]
    assert (found["numerator"], found["denominator"]) == (2, 7)
    assert found["score"] == round(2 / 3 / 2, 6)
