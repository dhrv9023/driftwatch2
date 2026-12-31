"""Ground truth of windows and the attribution of alerts (docs/benchmark-methodology.md 2 to 4).

A label comes from the fault window that the scenario declared and from nothing else.
"""

from collections.abc import Collection
from datetime import datetime
from typing import Literal

from driftwatch_benchmark.records import Alert, RunRecord, State

Label = Literal["positive", "negative", "straddling"]


def label(start: datetime, end: datetime, fault: tuple[datetime, datetime] | None) -> Label:
    """``fault`` is [start, end). A benign change is no fault: the caller gives None."""
    if fault is None or end <= fault[0] or start >= fault[1]:
        return "negative"
    return "positive" if start >= fault[0] and end <= fault[1] else "straddling"


def fault_of(run: RunRecord) -> tuple[datetime, datetime] | None:
    if not run.harmful or run.fault_start is None or run.fault_end is None:
        return None
    return run.fault_start, run.fault_end


def windows_of(run: RunRecord, detector: str) -> list[tuple[Label, State]]:
    """The windows of one detector that lie in the watch as a whole."""
    fault = fault_of(run)
    return [
        (label(start, end, fault), state)
        for start, end, state in run.series[detector].windows()
        if start >= run.watch_start and end <= run.watch_end
    ]


def attributable(alert: Alert, run: RunRecord, detectors: Collection[str]) -> bool:
    """By an expected detector, for a window that overlaps the fault, not before its start.

    The declared start decides, never the first bad request (ADR-0002).
    """
    fault = fault_of(run)
    return (
        fault is not None
        and alert.detector in detectors
        and label(alert.window_start, alert.window_end, fault) != "negative"
        and alert.created_at >= fault[0]
    )


def time_to_detect(run: RunRecord, detector: str) -> float | None:
    """Seconds from the declared start to the first attributable alert; None if there is none."""
    found = [a.created_at for a in run.alerts if attributable(a, run, {detector})]
    fault = fault_of(run)
    return (min(found) - fault[0]).total_seconds() if found and fault is not None else None


def evaluable(run: RunRecord, detector: str) -> bool:
    """Whether the detector could judge at least one window of the fault. If the fault leaves no
    window that is wholly inside it, the straddling ones are asked."""
    if fault_of(run) is None or detector not in run.series:
        return False
    found = windows_of(run, detector)
    positive = [state for kind, state in found if kind == "positive"]
    asked = positive or [state for kind, state in found if kind == "straddling"]
    return any(state in ("ok", "detected") for state in asked)
