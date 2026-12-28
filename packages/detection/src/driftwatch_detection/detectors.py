"""The states of a detector and how a window gets one (gates 6A-2 to 6A-6; PLAN section 4).

Pure functions: the same input gives the same result in every process. Missing data is never
``ok``: that state needs enough values on both sides and a finished comparison.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final, Literal

from driftwatch_detection.config import RATIO, DetectorConfig
from driftwatch_detection.statistics import PLACES, mean, median, percentile, rank_test

State = Literal["ok", "detected", "insufficient_data", "not_evaluable"]
Severity = Literal["warning", "critical"]
Reason = Literal[
    "capture_off",
    "no_events",
    "nothing_measured",
    "no_baseline",
    "baseline_overlaps_window",
    "window_too_small",
    "uneven_window",
    "baseline_too_small",
    "baseline_too_low",
    "shift",
    "no_shift",
]
STATE_OF: Final[dict[Reason, State]] = {
    "capture_off": "not_evaluable",
    "no_events": "insufficient_data",
    "nothing_measured": "not_evaluable",
    "no_baseline": "insufficient_data",
    "baseline_overlaps_window": "insufficient_data",
    "window_too_small": "insufficient_data",
    "uneven_window": "insufficient_data",
    "baseline_too_small": "insufficient_data",
    "baseline_too_low": "not_evaluable",
    "shift": "detected",
    "no_shift": "ok",
}
FINAL: Final = ("ok", "detected")  # A window with one of these is not evaluated again (A6-D7).
MAX_EXTREMES: Final = 20


@dataclass(frozen=True, slots=True)
class Point:
    """One value of the signal and the ids of where it comes from. Never any content."""

    value: float
    at: datetime
    event_id: str
    request_id: str
    trace_id: str | None = None


@dataclass(frozen=True, slots=True)
class Measured:
    """The signal in one period.

    ``events`` counts every event of the type; ``excluded`` says why some have no value; ``late``
    counts those that arrived more than 5 minutes after they happened. ``points`` can be fewer
    than ``usable``: they are the sample. ``shown`` holds further figures that decide nothing.
    """

    events: int = 0
    usable: int = 0
    points: tuple[Point, ...] = ()
    excluded: Mapping[str, int] = field(default_factory=dict)
    late: int = 0
    shown: Mapping[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "events": self.events,
            "usable": self.usable,
            "sampled": len(self.points),
            "excluded": dict(sorted(self.excluded.items())),
            "late": self.late,
            **({"shown": dict(self.shown)} if self.shown else {}),
        }


@dataclass(frozen=True, slots=True)
class Baseline:
    """A period that an operator declared to be normal (A6-D5)."""

    baseline_id: str
    start: datetime
    end: datetime


@dataclass(frozen=True, slots=True)
class Evaluation:
    reason: Reason
    severity: Severity | None = None
    window: Measured = field(default_factory=Measured)
    baseline: Measured | None = None
    figures: Mapping[str, float] = field(default_factory=dict)
    extremes: tuple[Point, ...] = ()

    @property
    def state(self) -> State:
        return STATE_OF[self.reason]


def evaluate(
    config: DetectorConfig,
    start: datetime,
    window: Callable[[], Measured],
    baseline: Baseline | None,
    reference: Callable[[Baseline], Measured],
    *,
    capture: bool,
) -> Evaluation:
    """One window. ``window`` and ``reference`` are called only when their data is needed, so
    nothing is read for a project without capture and no baseline without a use for it."""
    if config.signal.kind == "quality" and not capture:
        return Evaluation("capture_off")
    seen = window()
    if seen.events == 0:
        return Evaluation("no_events", window=seen)
    if seen.usable == 0:
        return Evaluation("nothing_measured", window=seen)
    if baseline is None:
        return Evaluation("no_baseline", window=seen)
    if baseline.end > start:
        return Evaluation("baseline_overlaps_window", window=seen)
    if len(seen.points) < config.minimum_sample.window:
        return Evaluation("window_too_small", window=seen)
    if _parts(config, start, seen.points) < config.window.least_parts:
        return Evaluation("uneven_window", window=seen)
    normal = reference(baseline)
    if len(normal.points) < config.minimum_sample.baseline:
        return Evaluation("baseline_too_small", window=seen, baseline=normal)
    return _compare(config, seen, normal)


def _parts(config: DetectorConfig, start: datetime, points: Sequence[Point]) -> int:
    """How many of the equal parts of the window hold a value."""
    part = config.length / config.window.parts
    return len({(point.at - start) // part for point in points})


def _compare(config: DetectorConfig, seen: Measured, normal: Measured) -> Evaluation:
    method = config.method
    now, before = [p.value for p in seen.points], [p.value for p in normal.points]
    if method.name == RATIO:
        middle, usual = median(now), median(before)
        figures = {
            "window_median": middle,
            "baseline_median": usual,
            "window_p95": percentile(now, 0.95),
            "baseline_p95": percentile(before, 0.95),
        }
        if usual <= 0:
            return Evaluation("baseline_too_low", None, seen, normal, figures)
        change, name = round(min(middle / usual, 1e300), PLACES), "ratio"
        p_value = rank_test(now, before, "higher")
    else:
        middle, usual = mean(now), mean(before)
        figures = {"window_mean": middle, "baseline_mean": usual}
        if round(usual, PLACES) < method.least_change:
            return Evaluation("baseline_too_low", None, seen, normal, figures)
        change, name = round(usual - middle, PLACES), "drop"
        p_value = rank_test(now, before, "lower")
    figures |= {name: change, "p_value": p_value}
    if change < method.least_change or not p_value < method.alpha:
        return Evaluation("no_shift", None, seen, normal, figures)
    severity: Severity = "critical" if change >= method.critical_change else "warning"
    sign = -1 if method.name == RATIO else 1  # The highest values, or the lowest scores.
    extremes = sorted(seen.points, key=lambda p: (sign * p.value, p.event_id))[:MAX_EXTREMES]
    return Evaluation("shift", severity, seen, normal, figures, tuple(extremes))


def usable_number(value: object) -> bool:
    return isinstance(value, int | float) and math.isfinite(value) and value >= 0


def windows(config: DetectorConfig, now: datetime) -> list[datetime]:
    """The starts of all finished windows within the look-back, oldest first (A6-D6, A6-D7)."""
    length = config.window.length_s
    settled = int((now - timedelta(seconds=config.window.settle_s)).timestamp())
    last_end = settled // length * length
    count = config.window.look_back_s // length
    ends = (last_end - number * length for number in range(count - 1, -1, -1))
    return [datetime.fromtimestamp(end - length, tz=now.tzinfo) for end in ends]
