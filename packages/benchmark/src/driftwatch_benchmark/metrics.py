"""The figures of a benchmark (gate P7-3). Definitions: docs/benchmark-methodology.md.

A figure without a denominator is None, which every format shows as ``undefined``. It is never 0.
Rates per window and figures per run are different types, so no table can take one for the other.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from typing import Final, Literal

from driftwatch_benchmark.intervals import Interval, bootstrap, exact, median, median_interval
from driftwatch_benchmark.labels import attributable, evaluable, time_to_detect, windows_of
from driftwatch_benchmark.records import Alert, Result, RunRecord, Series, State

Method = Literal["bootstrap over runs", "exact over runs, all alike", "none"]
CONTROL_RATE: Final = 0.10
CONTROL_SETTLE: Final = timedelta(seconds=60)
SIMPLE_CONTROLS: Final = ("control-random", "control-always", "control-never")
ABSURD: Final = "control-absurd"
CONTROLLED: Final = "latency"  # The controls judge the windows of this detector.
LEAST_DETECTED, MOST_FALSE = 0.80, 0.05
Verdict = Literal["meets the bar here", "weak", "not shown either way", "not formed"]


@dataclass(frozen=True, slots=True)
class Rate:
    n: int
    d: int
    interval: Interval | None
    method: Method

    @property
    def value(self) -> float | None:
        return self.n / self.d if self.d else None


def rate(pairs: Sequence[tuple[int, int]]) -> Rate:
    """A rate over windows, with its interval over whole runs."""
    n, d = sum(n for n, _ in pairs), sum(d for _, d in pairs)
    usable = [pair for pair in pairs if pair[1]]
    if len(usable) >= 2 and n in (0, d):
        # Resampling would give an interval without width. What the runs do show is that a run
        # with another outcome is rare: the exact interval of 0 (or all) of the runs.
        return Rate(n, d, exact(0 if n == 0 else len(usable), len(usable)),
                    "exact over runs, all alike")  # fmt: skip
    found = bootstrap(pairs)
    return Rate(n, d, found, "none" if found is None else "bootstrap over runs")


@dataclass(frozen=True, slots=True)
class WindowFigures:
    """Unit: detector window."""

    runs: int
    tp: int
    fp: int
    fn: int
    tn: int
    straddling: int
    not_judged: dict[str, int]  # By label and state; these are in no rate.
    precision: Rate
    recall: Rate
    f1: Rate
    specificity: Rate
    false_share: Rate


def _cells(run: RunRecord, detector: str) -> tuple[Counter[str], Counter[str]]:
    cells: Counter[str] = Counter()
    left: Counter[str] = Counter()
    for kind, state in windows_of(run, detector):
        if kind == "straddling":
            cells["straddling"] += 1
        elif state in ("insufficient_data", "not_evaluable"):
            left[f"{kind} {state}"] += 1
        elif kind == "positive":
            cells["tp" if state == "detected" else "fn"] += 1
        else:
            cells["fp" if state == "detected" else "tn"] += 1
    return cells, left


def window_figures(runs: Sequence[RunRecord], detector: str) -> WindowFigures:
    each = [_cells(run, detector) for run in runs]
    cells = [c for c, _ in each]
    total = sum(cells, Counter[str]())
    left = sum((other for _, other in each), Counter[str]())
    return WindowFigures(
        runs=len(runs),
        tp=total["tp"],
        fp=total["fp"],
        fn=total["fn"],
        tn=total["tn"],
        straddling=total["straddling"],
        not_judged=dict(sorted(left.items())),
        precision=rate([(c["tp"], c["tp"] + c["fp"]) for c in cells]),
        recall=rate([(c["tp"], c["tp"] + c["fn"]) for c in cells]),
        f1=rate([(2 * c["tp"], 2 * c["tp"] + c["fp"] + c["fn"]) for c in cells]),
        specificity=rate([(c["tn"], c["tn"] + c["fp"]) for c in cells]),
        false_share=rate([(c["fp"], c["tn"] + c["fp"]) for c in cells]),
    )


@dataclass(frozen=True, slots=True)
class RunFigures:
    """Unit: scenario run."""

    runs: int
    evaluable: int
    detected: int
    missed: int
    missed_share: float | None
    missed_interval: Interval | None
    detected_interval: Interval | None
    times_s: tuple[float, ...]  # Of the evaluable runs with an attributable alert, ascending.
    median_s: float | None
    median_interval_s: Interval | None
    alerts: int  # Of this detector, whatever they belong to.
    false_alerts: int  # Of this detector, not attributable.
    missed_runs: tuple[str, ...]
    false_alert_runs: tuple[str, ...]


def run_name(run: RunRecord) -> str:
    level = "" if run.level is None else f" level {run.level:g}" if isinstance(run.level, float) \
        else f" level {run.level}"  # fmt: skip
    return f"{run.name}{level} repeat {run.repeat}"


def run_figures(runs: Sequence[RunRecord], detector: str) -> RunFigures:
    judged = [run for run in runs if evaluable(run, detector)]
    times = {run_name(run): time_to_detect(run, detector) for run in judged}
    found = sorted(t for t in times.values() if t is not None)
    missed = tuple(name for name, t in times.items() if t is None)
    own = [(run, alert) for run in runs for alert in run.alerts if alert.detector == detector]
    false = [run for run, alert in own if not attributable(alert, run, {detector})]
    return RunFigures(
        runs=len(runs),
        evaluable=len(judged),
        detected=len(found),
        missed=len(missed),
        missed_share=len(missed) / len(judged) if judged else None,
        missed_interval=exact(len(missed), len(judged)),
        detected_interval=exact(len(found), len(judged)),
        times_s=tuple(found),
        median_s=median(found) if found else None,
        median_interval_s=median_interval(found),
        alerts=len(own),
        false_alerts=len(false),
        missed_runs=missed,
        false_alert_runs=tuple(dict.fromkeys(run_name(run) for run in false)),
    )


def verdict(expected: RunFigures, quiet: WindowFigures | None) -> Verdict:
    """The fixed rule of PREREGISTRATION section 6. Nobody writes a verdict by hand."""
    found = expected.detected_interval
    false = None if quiet is None else quiet.false_share.interval
    if found is None or false is None:
        return "not formed"
    if found[1] < LEAST_DETECTED or false[0] > MOST_FALSE:
        return "weak"
    if found[0] >= LEAST_DETECTED and false[1] <= MOST_FALSE:
        return "meets the bar here"
    return "not shown either way"


# ----- controls: weak detectors by construction, through the same code


def _control_state(name: str, run: RunRecord, number: int) -> State:
    if name == "control-always":
        return "detected"
    if name == "control-never":
        return "ok"
    drawn = sha256(f"{name}:{run.seed}:{number}".encode()).digest()
    return "detected" if int.from_bytes(drawn[:8]) < CONTROL_RATE * 2**64 else "ok"


def with_controls(run: RunRecord) -> RunRecord:
    """The run with three made-up detectors on the windows of the latency detector. Each window
    they call ``detected`` gives an alert 60 s after its end; nothing is suppressed."""
    base = run.series[CONTROLLED]
    series, alerts = dict(run.series), list(run.alerts)
    for name in SIMPLE_CONTROLS:
        states = [_control_state(name, run, n) for n in range(len(base.states))]
        series[name] = Series(first=base.first, length_s=base.length_s, states=states)
        alerts += [
            Alert(
                detector=name,
                severity="warning",
                window_start=start,
                window_end=end,
                created_at=end + CONTROL_SETTLE,
            )
            for start, end, state in series[name].windows()
            if state == "detected" and start >= run.watch_start and end <= run.watch_end
        ]
    return run.model_copy(update={"series": series, "alerts": alerts})


def valid_runs(result: Result) -> list[RunRecord]:
    """One valid record for each planned run; an invalid one is listed, never counted."""
    return [run for run in result.runs if run.valid]
