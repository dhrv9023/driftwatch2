"""What a run sends, and that the fault is where the scenario says (gates P7-1, P7-2)."""

import random
from collections import Counter
from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from benchmark_support import T0, made, quiet, recorded_file, scenario
from driftwatch_benchmark.schema import Scenario, Source, load_set
from driftwatch_cli import benchmark
from driftwatch_cli import benchmark_traffic as traffic
from driftwatch_cli.benchmark_store import VirtualTime, virtual_engine
from driftwatch_core.settings import Settings
from driftwatch_detection.config import load_current
from driftwatch_detection.quality import Captured, score
from driftwatch_evaluations.files import Refused

SEED = "5" * 64
POOL = {
    f"q{n:02}": [traffic.Answer(100.0 * n + k, 10 * n + k, n, 1, 1 + n % 2) for k in range(3)]
    for n in range(1, 11)
}
Requests = list[traffic.Request]


def _pair(
    chosen: Scenario, level: float | str | None, pool: traffic.Pool | None = POOL,
    other: traffic.Pool | None = None,
) -> tuple[traffic.Plan, Requests]:  # fmt: skip
    course = traffic.plan(chosen, SEED, T0)
    return course, traffic.requests(chosen, level, SEED, course, pool, other)


def _with(fault: str, unit: str, level: float | str, **more: Any) -> Scenario:
    """A made-up scenario of any fault. ``model_copy`` skips the rule on kinds on purpose."""
    chosen = made(scenario())
    assert chosen.fault is not None
    return chosen.model_copy(
        update={"fault": chosen.fault.model_copy(update={"type": fault, "unit": unit})}
    )


def _inside(course: traffic.Plan, found: Requests) -> tuple[Requests, Requests]:
    assert course.fault_start is not None and course.fault_end is not None
    during = [r for r in found if course.fault_start <= r.at < course.fault_end]
    return during, [r for r in found if r not in during]


def test_same_seed_gives_the_same_rows_and_another_seed_others() -> None:
    chosen = made(scenario())
    course, found = _pair(chosen, 1500.0)
    again = traffic.requests(chosen, 1500.0, SEED, course, POOL, None)
    assert found == again
    assert traffic.rows(found, "p", SEED) == traffic.rows(again, "p", SEED)
    other = traffic.requests(chosen, 1500.0, "6" * 64, course, POOL, None)
    assert other != found


def test_start_of_the_fault_is_drawn_between_its_limits() -> None:
    chosen = made(scenario())
    starts = [traffic.plan(chosen, f"{n}", T0).fault_start for n in range(200)]
    offsets = [(s - T0).total_seconds() - 600 for s in starts if s is not None]
    assert len(offsets) == 200 and min(offsets) >= 600 and max(offsets) <= 800
    assert all(offset == int(offset) for offset in offsets) and len(set(offsets)) > 50
    calm = traffic.plan(made(quiet()), SEED, T0)
    assert calm.fault_start is None and calm.fault_end is None


def test_traffic_fills_the_run_evenly() -> None:
    course, found = _pair(made(scenario()), 20.0)
    assert len(found) == 20 * 40
    assert all(course.baseline_start <= r.at < course.watch_end for r in found)
    minutes = Counter(int((r.at - T0).total_seconds() // 60) for r in found)
    assert set(minutes) == set(range(40)) and max(minutes.values()) <= 23


SHARE = ("groundedness_regression", "weaker_model", "retrieval_degradation")


def _effects(fault: str, level: float) -> tuple[Requests, Requests, Requests]:
    unit = "share" if fault in SHARE else "ms" if fault == "latency_increase" else "factor"
    course, found = _pair(_with(fault, unit, level), level)
    during, outside = _inside(course, found)
    return found, during, outside


@pytest.mark.parametrize(
    ("fault", "level", "field"),
    [
        ("latency_increase", 5000.0, "duration_ms"),
        ("token_increase_input", 1000.0, "input_tokens"),
        ("token_increase_output", 1000.0, "output_tokens"),
    ],
)
def test_numeric_fault_changes_its_field_inside_the_window_only(
    fault: str, level: float, field: str
) -> None:
    _, during, outside = _effects(fault, level)
    known = {a for answers in POOL.values() for a in answers}
    assert during and outside
    assert all(r.answer in known for r in outside)
    most = max(getattr(a, field) for a in known)
    assert all(getattr(r.answer, field) > most for r in during)
    others = {"duration_ms", "input_tokens", "output_tokens", "supported"} - {field}
    kept = {tuple(getattr(a, name) for name in sorted(others)) for a in known}
    assert {tuple(getattr(r.answer, name) for name in sorted(others)) for r in during} <= kept


@pytest.mark.parametrize("fault", SHARE)
def test_share_of_answers_is_about_the_level(fault: str) -> None:
    for level in (0.25, 1.0):
        _, during, outside = _effects(fault, level)
        hit = [r for r in during if not r.answer.fits or r.answer.supported == 0]
        assert len(hit) / len(during) == pytest.approx(level, abs=0.1)
        assert all(r.answer.fits and r.answer.supported for r in outside)


def test_prompt_regression_draws_answers_of_the_other_prompt_to_the_same_questions() -> None:
    other = {q: [traffic.Answer(9999.0, 1, 1, 0, 1)] for q in POOL}
    course, found = _pair(_with("prompt_regression", "prompt", "x"), "x", POOL, other)
    during, outside = _inside(course, found)
    assert {r.answer.duration_ms for r in during} == {9999.0}
    assert 9999.0 not in {r.answer.duration_ms for r in outside}


def test_benign_mix_changes_the_proportion_and_no_answer() -> None:
    course, found = _pair(_with("question_mix", "weight", 3.0), 3.0)
    during, _ = _inside(course, found)
    owner = {a: q for q, answers in POOL.items() for a in answers}
    asked = Counter(owner[r.answer] for r in during)  # A KeyError: an answer was changed.
    ordered = sorted(asked.values())
    assert sum(ordered[5:]) / sum(ordered) == pytest.approx(0.75, abs=0.08)


# ----- the rows


def test_production_evaluator_finds_exactly_the_recorded_score() -> None:
    quality = next(c for c in load_current() if c.detector_id == "quality")
    answers = [traffic.Answer(1, 1, 1, n, d) for d in range(6) for n in range(d + 1)]
    answers += [traffic.Answer(1, 1, 1, 2, 2, fits=False)]
    found = [traffic.Request(T0, answer) for answer in answers]
    rows = [r for r in traffic.rows(found, "p", SEED) if r["event_type"] == "request"]
    import json

    captured = [
        Captured(str(n), "r", None, T0, json.loads(row["content"]), [])
        for n, row in enumerate(rows)
    ]
    points = score(quality, captured, events=99, usable=99, excluded={}, late=0).points
    expected = [a.supported / a.statements if a.statements and a.fits else 0.0 for a in answers]
    assert [p.value for p in points] == pytest.approx(expected)


def test_rows_do_not_say_that_there_is_a_fault() -> None:
    course, found = _pair(made(scenario()), 1500.0)
    during, outside = _inside(course, found)
    first = traffic.rows(outside[:5], "p", SEED)
    second = traffic.rows(during[:5], "p", SEED)
    varying = {"at", "received", "request_id", "trace_id", "event_id", "duration", "input",
               "output", "content"}  # fmt: skip
    plain = [{k: v for k, v in row.items() if k not in varying} for row in (*first, *second)]
    kinds = {tuple(sorted(row.items())) for row in plain}
    assert len(kinds) == 2  # A request and its model call, with and without the fault alike.
    text = repr([*first, *second]).lower()
    for word in ("fault", "scenario", "test-latency", "level", "inject", "degrad", SEED):
        assert word not in text
    # Each request has ids of its own; one that all rows share could stand for the run.
    for name, count in (("trace_id", 5), ("request_id", 5), ("event_id", 10)):
        assert len({row[name] for row in second}) == count


def test_failed_answer_is_kept_as_a_failed_request() -> None:
    bad = traffic.Answer(5.0, None, None, 0, 0, error="provider_error")
    rows = traffic.rows([traffic.Request(T0, bad)], "p", SEED)
    assert [row["status"] for row in rows] == ["error", "error"]
    assert rows[0]["content"] is None


def test_failed_answer_without_a_duration_stays_without_one(tmp_path: Path) -> None:
    """Phase 6 stored no duration for a call that failed. Unknown must not become 0."""
    failed = _answer("q01", "incomplete", "model_other") | {"latency_ms": None}
    pool = traffic.load_pool(tmp_path, _sources(tmp_path, [failed]), ["q01"])
    [answer] = pool["q01"]
    assert answer.duration_ms is None and answer.error == "model_other"
    slower = traffic.changed(answer, "latency_increase", 700.0, random.Random(1))  # noqa: S311
    assert slower.duration_ms is None
    rows = traffic.rows([traffic.Request(T0, slower)], "p", SEED)
    assert [row["duration"] for row in rows] == [None, None]


@pytest.mark.parametrize("split", ["calibration", "held_out"])
def test_every_recorded_answer_that_a_scenario_names_can_be_read(split: str) -> None:
    """Reads the input of both splits and runs nothing. One answer that could not be read ended
    the first held-out run of the fixture set."""
    root = Path(__file__).parents[2]
    questions = benchmark.split_questions(root)[split]
    _, scenarios = load_set(root / "benchmarks" / "fixture-1.json")
    for scenario_ in scenarios:
        injection = scenario_.injection
        for sources in (injection.sources, *([one] for one in injection.changed.values())):
            pool = traffic.load_pool(root, sources, questions)
            assert set(pool) == set(questions)
            assert traffic.rows([traffic.Request(T0, a) for q in pool.values() for a in q],
                                "p", SEED)  # fmt: skip


# ----- recorded data


def _answer(case: str, state: str = "ok", error: str | None = None) -> dict[str, Any]:
    return {
        "case_id": case,
        "error": error,
        "latency_ms": 5.5,
        "input_tokens": 7,
        "output_tokens": 3,
        "results": {"groundedness_lexical": {"state": state, "n": 1, "d": 2}},
    }


def _sources(root: Path, answers: Sequence[dict[str, Any]]) -> list[Source]:
    return [Source.model_validate(recorded_file(root, answers))]


def test_only_questions_of_the_split_are_loaded(tmp_path: Path) -> None:
    sources = _sources(tmp_path, [_answer("q01"), _answer("q02"), _answer("q01", "incomplete")])
    pool = traffic.load_pool(tmp_path, sources, ["q01"])
    assert set(pool) == {"q01"}
    assert [(a.supported, a.statements) for a in pool["q01"]] == [(1, 2), (0, 0)]
    with pytest.raises(Refused, match="no recorded answer"):
        traffic.load_pool(tmp_path, sources, ["q01", "q03"])


def test_changed_recording_is_refused(tmp_path: Path) -> None:
    sources = _sources(tmp_path, [_answer("q01")])
    path = tmp_path / "recorded.json"
    path.write_text(path.read_text("utf-8").replace("5.5", "6.5"), encoding="utf-8")
    with pytest.raises(Refused, match="not the recorded file"):
        traffic.load_pool(tmp_path, sources, ["q01"])


def test_unknown_fault_is_not_ignored() -> None:
    with pytest.raises(Refused, match="cannot be injected"):
        traffic.changed(POOL["q01"][0], "feature_shift", 1.0, random.Random(1))  # noqa: S311


# ----- the clock


def test_virtual_clock_never_goes_back() -> None:
    clock = VirtualTime(T0)
    clock.move_to(T0 + timedelta(seconds=1))
    clock.move_to(T0 + timedelta(seconds=1))
    with pytest.raises(ValueError, match="back"):
        clock.move_to(T0)


def test_virtual_clock_is_refused_on_any_other_database() -> None:
    for name in ("driftwatch", "app", "xdwbench_1"):
        settings = Settings(database_name=name)
        with pytest.raises(Refused, match="throwaway"), virtual_engine(settings, VirtualTime(T0)):
            pass
