"""Labels, attribution, figures and intervals against values worked out by hand (gate P7-3)."""

from dataclasses import replace

import pytest
from benchmark_support import at, quiet, run, scenario
from driftwatch_benchmark import intervals, metrics
from driftwatch_benchmark.labels import (
    attributable,
    evaluable,
    label,
    time_to_detect,
    windows_of,
)
from driftwatch_benchmark.metrics import (
    Rate,
    run_figures,
    verdict,
    window_figures,
    with_controls,
)

L = "latency"
FAULT = (22.0, 40.0)  # Windows from 10: 10, 15 clean; 20 straddles; 25, 30, 35 faulty.


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (10, 22, "negative"),  # Ends exactly when the fault starts.
        (10, 22.01, "straddling"),
        (22, 27, "positive"),
        (21.99, 27, "straddling"),
        (35, 40, "positive"),
        (35, 40.01, "straddling"),
        (40, 45, "negative"),  # Starts exactly when the fault ends.
        (10, 60, "straddling"),  # The fault is shorter than the window.
    ],
)
def test_label_at_the_edges_of_the_fault(start: float, end: float, expected: str) -> None:
    assert label(at(start), at(end), (at(22), at(40))) == expected


def test_window_figures_by_hand() -> None:
    # Two clean (ok, detected), one straddling, three faulty (detected, ok, insufficient).
    found = window_figures([run(states="oddd" + "oi", fault=FAULT)], L)
    assert (found.tp, found.fp, found.fn, found.tn, found.straddling) == (1, 1, 1, 1, 1)
    assert found.not_judged == {"positive insufficient_data": 1}
    assert found.precision.value == found.recall.value == found.f1.value == 0.5
    assert found.specificity.value == 0.5


def test_window_that_could_not_be_judged_is_in_no_rate() -> None:
    # Clean: insufficient, not evaluable. Straddling. Faulty: detected, not evaluable, insufficient.
    found = window_figures([run(states="inodni", fault=FAULT)], L)
    assert (found.tp, found.fp, found.fn, found.tn) == (1, 0, 0, 0)
    assert found.not_judged == {
        "negative insufficient_data": 1,
        "negative not_evaluable": 1,
        "positive insufficient_data": 1,
        "positive not_evaluable": 1,
    }


def test_window_that_is_partly_outside_the_watch_is_left_out() -> None:
    healthy = run(states="oooo")
    early = healthy.model_copy(update={"watch_start": at(12)})
    late = healthy.model_copy(update={"watch_end": at(28)})
    assert [len(windows_of(one, L)) for one in (healthy, early, late)] == [4, 3, 3]


def test_pooled_rates_are_sums_and_not_means_of_runs() -> None:
    runs = [run(states="oooddd", fault=FAULT), run(states="oooodo", fault=FAULT, repeat=2)]
    found = window_figures(runs, L)
    assert (found.tp, found.fn, found.fp, found.tn) == (4, 2, 0, 4)
    assert found.recall.value == pytest.approx(4 / 6)
    assert found.f1.value == pytest.approx(8 / 10)


def test_empty_denominators_are_undefined_and_not_zero() -> None:
    none = window_figures([run(states="oooo")], L)
    assert none.precision.value is None and none.recall.value is None and none.f1.value is None
    assert none.specificity.value == 1.0
    silent = window_figures([run(states="oooooo", fault=FAULT)], L)
    assert silent.precision.value is None  # Nothing was said to be wrong.
    assert silent.recall.value == 0.0 and silent.f1.value == 0.0
    blind = window_figures([run(states="iiiiii", fault=FAULT)], L)
    assert [blind.precision.value, blind.recall.value, blind.specificity.value] == [None] * 3
    assert sum(blind.not_judged.values()) == 5


# ----- attribution


def test_time_runs_from_the_declared_start() -> None:
    """ADR-0002: 13:02 to 13:06 is 4 minutes, not 6 from the window and not from a request."""
    found = run(states="oodddd", alerts=[(20, 26)], fault=FAULT)
    assert time_to_detect(found, L) == 240.0


def test_alert_before_the_fault_is_false_and_gives_no_time() -> None:
    found = run(states="odoooo", alerts=[(15, 21)], fault=FAULT)
    assert time_to_detect(found, L) is None
    figures = run_figures([found], L)
    assert (figures.missed, figures.false_alerts, figures.times_s) == (1, 1, ())
    assert figures.false_alert_runs == ("test-latency@1 level 1500 repeat 1",)


def test_alert_for_an_early_window_created_late_is_not_attributed() -> None:
    late = run(states="odoooo", alerts=[(15, 30)], fault=FAULT)
    assert not attributable(late.alerts[0], late, {L})


def test_alert_created_before_the_declared_start_is_not_attributed() -> None:
    early = run(states="oodooo", alerts=[(20, 21.9)], fault=FAULT)
    assert not attributable(early.alerts[0], early, {L})
    on_time = run(states="oodooo", alerts=[(20, 22)], fault=FAULT)
    assert time_to_detect(on_time, L) == 0.0


def test_first_attributable_alert_counts() -> None:
    found = run(states="oddodd", alerts=[(15, 21), (30, 36), (25, 31)], fault=FAULT)
    assert time_to_detect(found, L) == 540.0


def test_alert_of_another_detector_is_never_counted_for_this_one() -> None:
    found = run(states="oooooo", alerts=[(25, 31)], fault=FAULT, detector="quality")
    assert time_to_detect(found, "quality") == 540.0
    assert not attributable(found.alerts[0], found, {L})


def test_benign_change_makes_every_alert_false() -> None:
    record = run(states="oodddd", alerts=[(25, 31)], fault=FAULT).model_copy(
        update={"harmful": False, "expected": False}
    )
    assert {kind for kind, _ in windows_of(record, L)} == {"negative"}
    figures = run_figures([record], L)
    assert (figures.evaluable, figures.false_alerts) == (0, 1)


def test_run_that_could_not_be_judged_is_neither_miss_nor_hit() -> None:
    blind = run(states="oooiin", fault=FAULT)
    assert not evaluable(blind, L)
    figures = run_figures([blind, run(states="oooooo", fault=FAULT, repeat=2)], L)
    assert (figures.runs, figures.evaluable, figures.missed) == (2, 1, 1)
    assert run_figures([blind], L).missed_share is None


def test_fault_shorter_than_a_window_is_judged_per_run_only() -> None:
    short = run(states="oodo", alerts=[(20, 26)], fault=(21, 23))
    found = window_figures([short], L)
    assert found.recall.value is None and found.straddling == 1
    assert evaluable(short, L) and time_to_detect(short, L) == 300.0


def test_missed_runs_are_censored_and_never_get_a_time() -> None:
    hits = [
        run(states="oodddd", alerts=[(20, 26 + n)], fault=FAULT, repeat=n + 1) for n in range(3)
    ]
    missed = run(states="oooooo", fault=FAULT, repeat=4)
    found = run_figures([*hits, missed], L)
    assert found.times_s == (240.0, 300.0, 360.0) and found.median_s == 300.0
    assert (found.missed, found.missed_share) == (1, 0.25)
    assert found.median_interval_s is None  # Too few for one.


# ----- intervals


@pytest.mark.parametrize(
    ("hits", "trials", "low", "high"),
    [
        (0, 20, 0.0, 1 - 0.025 ** (1 / 20)),
        (20, 20, 0.025 ** (1 / 20), 1.0),
        (0, 80, 0.0, 1 - 0.025 ** (1 / 80)),
        (1, 10, 0.002529, 0.445016),  # Published tables of Clopper and Pearson.
        (5, 10, 0.187086, 0.812914),
    ],
)
def test_exact_interval_against_known_values(
    hits: int, trials: int, low: float, high: float
) -> None:
    found = intervals.exact(hits, trials)
    assert found is not None
    assert list(found) == pytest.approx([low, high], abs=1e-6)


def test_exact_interval_without_a_trial() -> None:
    assert intervals.exact(0, 0) is None
    with pytest.raises(ValueError, match="hits"):
        intervals.exact(2, 1)


@pytest.mark.parametrize(
    ("count", "low", "high"),
    [(5, None, None), (6, 0, 5), (8, 0, 7), (9, 1, 7), (20, 5, 14)],  # Tables for the median.
)
def test_median_interval_uses_the_right_ranks(
    count: int, low: int | None, high: int | None
) -> None:
    found = intervals.median_interval([float(n) for n in reversed(range(count))])
    assert found == (None if low is None else (low, high))


def test_bootstrap_draws_runs_and_not_windows() -> None:
    """Ten runs, half all right and half all wrong: 100 windows, but only ten that count."""
    pairs = [(10, 10)] * 5 + [(0, 10)] * 5
    found = intervals.bootstrap(pairs)
    assert found is not None and found[0] <= 0.2 and found[1] >= 0.8
    assert intervals.bootstrap(pairs) == found  # Seeded.
    assert intervals.bootstrap([(1, 2)]) is None
    assert intervals.bootstrap([(0, 0), (0, 0)]) is None
    # A drawn set without a denominator has no value; it must not end the calculation.
    assert intervals.bootstrap([(0, 0), (1, 1)]) == (1.0, 1.0)


def test_values_of_the_pre_registration_are_in_use() -> None:
    assert (intervals.LEVEL, intervals.RESAMPLES, intervals.SEED) == (0.95, 10_000, 20270101)
    assert (metrics.LEAST_DETECTED, metrics.MOST_FALSE) == (0.80, 0.05)


def test_runs_that_all_agree_get_the_exact_interval_over_runs() -> None:
    found = metrics.rate([(0, 16)] * 80)
    assert found.method == "exact over runs, all alike" and found.interval is not None
    assert found.interval[1] == pytest.approx(1 - 0.025 ** (1 / 80))
    assert metrics.rate([(0, 16)]).interval is None
    assert metrics.rate([(3, 3), (0, 0), (2, 2)]).interval == intervals.exact(2, 2)


# ----- verdict and controls


def _verdict(hits: int, runs: int, false_runs: int, healthy: int) -> str:
    faulty = [
        run(states="oooddd" if n < hits else "oooooo", alerts=[(25, 31)] if n < hits else [],
            fault=FAULT, repeat=n + 1)
        for n in range(runs)
    ]  # fmt: skip
    clean = [
        run(states="dddddd" if n < false_runs else "oooooo", repeat=n + 1) for n in range(healthy)
    ]
    return verdict(run_figures(faulty, L), window_figures(clean, L))


def test_verdict_follows_the_fixed_rule() -> None:
    assert _verdict(20, 20, 0, 80) == "meets the bar here"
    assert _verdict(20, 20, 0, 60) == "not shown either way"  # 6.0 % cannot be excluded.
    assert _verdict(15, 20, 0, 80) == "not shown either way"
    assert _verdict(8, 20, 0, 80) == "weak"
    assert _verdict(0, 20, 0, 80) == "weak"
    assert _verdict(20, 20, 40, 80) == "weak"
    assert _verdict(0, 0, 0, 80) == "not formed"
    assert verdict(run_figures([run(states="oooddd", fault=FAULT)], L), None) == "not formed"


def test_verdict_at_its_limits() -> None:
    def quiet_of(low: float, high: float) -> metrics.WindowFigures:
        share = Rate(1, 100, (low, high), "bootstrap over runs")
        return replace(window_figures([run(states="oooo")], L), false_share=share)

    good = run_figures(
        [run(states="oooddd", alerts=[(25, 31)], fault=FAULT, repeat=n + 1) for n in range(20)], L
    )
    assert verdict(good, quiet_of(0.0, 0.05)) == "meets the bar here"
    assert verdict(good, quiet_of(0.0, 0.0501)) == "not shown either way"
    assert verdict(good, quiet_of(0.05, 0.2)) == "not shown either way"
    assert verdict(good, quiet_of(0.0501, 0.2)) == "weak"


def test_controls_are_weak_by_construction_and_the_same_each_time() -> None:
    faulty = [with_controls(run(states="oooddd", fault=FAULT, repeat=n + 1)) for n in range(20)]
    clean = [with_controls(run(quiet(), states="o" * 16, repeat=n + 1)) for n in range(80)]
    for name in metrics.SIMPLE_CONTROLS:
        assert verdict(run_figures(faulty, name), window_figures(clean, name)) == "weak"
    share = window_figures(clean, "control-random").false_share.value
    assert share is not None and 0.07 < share < 0.13
    assert run_figures(faulty, "control-always").missed == 0
    assert run_figures(faulty, "control-never").detected == 0
    again = with_controls(run(scenario(), states="oooddd", fault=FAULT))
    assert again == faulty[0]
