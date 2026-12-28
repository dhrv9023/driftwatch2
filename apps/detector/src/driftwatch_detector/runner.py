"""The loop of the detector runner (gates 6A-9 and 6A-10; docs/phase-6a/PLAN.md sections 2 to 5).

It reads stored observations from PostgreSQL and nothing else: no Redis, no call to the API or the
worker, no model. One cycle evaluates every finished window that has no final state yet, oldest
first, and ends with a heartbeat. A detector or project that fails does not stop the others; a
database that is not there ends the cycle without a heartbeat, so the silence becomes visible.
"""

import threading
import time
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Final

import structlog
from driftwatch_core.settings import Settings
from driftwatch_detection.config import RATIO, DetectorConfig
from driftwatch_detection.detectors import (
    FINAL,
    Baseline,
    Evaluation,
    Measured,
    Point,
    evaluate,
    usable_number,
    windows,
)
from driftwatch_detection.quality import JUDGE_FOLDER, Captured, judge_standing, score
from driftwatch_detection.sampling import threshold
from driftwatch_ingest.classify import Kind, classify
from driftwatch_ingest.detection_store import (
    MAX_PROJECTS,
    Declared,
    DetectionStore,
    Finding,
    Known,
    Period,
    Read,
    canonical,
    sha256,
)

from driftwatch_detector.metrics import CYCLE, RunnerMetrics

log = structlog.get_logger("driftwatch.detector")

# Fixed templates: only numbers of the evaluation are filled in.
MESSAGES: Final = {
    "latency": "Latency: the median is {change:.2f} times that of the baseline (limit {limit:g}).",
    "tokens_input": "Input tokens: the median is {change:.2f} times that of the baseline"
    " (limit {limit:g}).",
    "tokens_output": "Output tokens: the median is {change:.2f} times that of the baseline"
    " (limit {limit:g}).",
    "quality": "Lexical groundedness: the mean is {change:.2f} below that of the baseline"
    " (limit {limit:g}).",
}


class Runner:
    def __init__(
        self,
        settings: Settings,
        store: DetectionStore,
        configs: tuple[DetectorConfig, ...],
        *,
        judge_folder: Path = JUDGE_FOLDER,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._settings = settings
        self._store = store
        self._configs = configs
        self._judge_folder = judge_folder
        self._now = now or store.now  # The clock of the database (A6-D8).
        self._registered = False
        self.metrics = RunnerMetrics(configs)

    def run(self, stop: threading.Event) -> None:
        """Until ``stop``. Raises only what waiting cannot heal: a changed configuration."""
        log.info("detector_started", detectors=[config.detector_id for config in self._configs])
        while not stop.is_set():
            began = time.monotonic()
            try:
                self.cycle()
            except Exception as error:
                if classify(error) is not Kind.OUTAGE:
                    raise
                self.metrics.failures.labels(detector=CYCLE).inc()
                log.warning("cycle_failed", error_type=type(error).__name__)
            stop.wait(max(0.0, self._settings.detector_interval_s - (time.monotonic() - began)))
        log.info("detector_stopped")

    def cycle(self) -> None:
        began = time.monotonic()
        if not self._registered:
            for config in self._configs:
                self._store.register(config.detector_id, config.detector_version, config.content)
            self._registered = True
        now = self._now()
        wanted = sorted({*self._settings.project_token_hashes, *self._store.projects()})
        projects, left_out = wanted[:MAX_PROJECTS], len(wanted[MAX_PROJECTS:])
        if left_out:
            log.warning("projects_left_out", count=left_out)
        failures = 0
        for project in projects:
            baselines: list[Declared] | None = None
            for config in self._configs:
                try:
                    if baselines is None:
                        baselines = self._store.baselines(project)
                    self._series(project, config, baselines, now)
                except Exception as error:
                    if classify(error) is Kind.OUTAGE:
                        raise
                    failures += 1
                    self.metrics.failures.labels(detector=config.detector_id).inc()
                    log.error(
                        "evaluation_failed",
                        project_id=project,
                        detector=config.detector_id,
                        error_type=type(error).__name__,
                    )
        self._store.beat(failures=failures, projects=len(projects), left_out=left_out)
        self.metrics.projects.set(len(projects))
        self.metrics.left_out.set(left_out)
        self.metrics.cycle_seconds.set(time.monotonic() - began)
        self.metrics.last_cycle.set_to_current_time()

    # --- one detector of one project

    def _series(
        self, project: str, config: DetectorConfig, baselines: Sequence[Declared], now: datetime
    ) -> None:
        starts = windows(config, now)
        first, end = starts[0], starts[-1] + config.length
        known = self._store.known(project, config.detector_id, config.detector_version, first, end)
        open_ones = [s for s in starts if s not in known or known[s].state not in FINAL]
        if not open_ones:
            return
        events = self._store.events_per_window(
            project, config.signal.event_type, config.length, first, end
        )
        capture = project in self._settings.capture_allowlist
        for start in open_ones:
            baseline = choose(baselines, start)
            digest = _digest(events.get(start, 0), baseline, capture)
            revision = _next_revision(config, known.get(start), digest)
            if revision is not None:
                self._window(project, config, start, baseline, capture, digest, revision)

    def _window(
        self,
        project: str,
        config: DetectorConfig,
        start: datetime,
        baseline: Declared | None,
        capture: bool,
        digest: str,
        revision: int,
    ) -> None:
        def measured(begin: datetime, end: datetime, cap: int) -> Measured:
            sample = config.sample
            period = Period(
                project,
                config.signal.event_type,
                tuple(config.signal.statuses),
                begin,
                end,
                sample.seed,
                threshold(sample.rate),
                cap,
            )
            if config.signal.kind == "quality":
                return _scored(config, self._store.contents(period))
            return _numbers(self._store.numbers(config.signal.kind, period))

        end, sizes = start + config.length, config.sample
        chosen = None
        if baseline is not None:
            chosen = Baseline(str(baseline.baseline_id), baseline.start, baseline.end)
        found = evaluate(
            config,
            start,
            lambda: measured(start, end, sizes.window_cap),
            chosen,
            lambda b: measured(b.start, b.end, sizes.baseline_cap),
            capture=capture,
        )
        detected = found.state == "detected"
        stored = self._store.record(
            Finding(
                project=project,
                detector_id=config.detector_id,
                detector_version=config.detector_version,
                configuration_sha256=config.sha256,
                direction="higher" if config.method.name == RATIO else "lower",
                window_start=start,
                window_end=end,
                revision=revision,
                state=found.state,
                reason=found.reason,
                baseline=baseline,
                input_sha256=digest,
                evidence=self._evidence(config, found),
                severity=found.severity,
                message=_message(config, found) if detected else None,
                requests=[point.request_id for point in found.extremes],
                traces=[p.trace_id for p in found.extremes if p.trace_id is not None],
                versions=self._store.versions(project, start, end) if detected else (),
            )
        )
        if stored is None:  # Another runner was first.
            return
        self.metrics.evaluations.labels(detector=config.detector_id, state=found.state).inc()
        if stored.new_alert:
            assert found.severity is not None  # noqa: S101 - every detection has one
            self.metrics.alerts.labels(detector=config.detector_id, severity=found.severity).inc()
        log.info(
            "window_evaluated",
            project_id=project,
            detector=config.detector_id,
            detection_id=str(stored.detection_id),
            state=found.state,
            reason=found.reason,
            alert_id=None if stored.alert_id is None else str(stored.alert_id),
            new_alert=stored.new_alert,
        )

    def _evidence(self, config: DetectorConfig, found: Evaluation) -> dict[str, Any]:
        """Numbers, fixed codes and versions. No text of a request can get in here."""
        method = config.method
        evidence: dict[str, Any] = {
            "window": found.window.as_dict(),
            "baseline": None if found.baseline is None else found.baseline.as_dict(),
            "figures": dict(found.figures),
            "limits": {
                "method": method.name,
                "least_change": method.least_change,
                "critical_change": method.critical_change,
                "alpha": method.alpha,
                "minimum_window": config.minimum_sample.window,
                "minimum_baseline": config.minimum_sample.baseline,
            },
        }
        if config.evaluators is not None:
            evidence["evaluator"] = {
                "name": config.evaluators.basis,
                "version": config.evaluators.basis_version,
                "sample_rate": config.sample.rate,
                "sample_seed": config.sample.seed,
            }
            evidence["judge"] = judge_standing(self._judge_folder)  # Read again each time (C1).
        return evidence


def choose(baselines: Sequence[Declared], start: datetime) -> Declared | None:
    """The newest one that ends before the window starts. If there is none, the newest at all, so
    that the detector can say what is wrong with it. ``baselines`` is newest first."""
    before = [b for b in baselines if b.end <= start]
    return next(iter([*before, *baselines]), None)


def _digest(events: int, baseline: Declared | None, capture: bool) -> str:
    """What a window without a final state was judged on. It is judged again if this changes."""
    known = None if baseline is None else str(baseline.baseline_id)
    return sha256(canonical({"events": events, "baseline": known, "capture": capture}))


def _next_revision(config: DetectorConfig, known: Known | None, digest: str) -> int | None:
    if known is None:
        return 1
    if known.input_sha256 == digest or known.revision >= config.window.max_revisions:
        return None
    return known.revision + 1


def _numbers(read: Read) -> Measured:
    good = [row for row in read.rows if usable_number(row["value"])]
    points = tuple(
        Point(row["value"], row["at"], row["event_id"], row["request_id"], row["trace_id"])
        for row in good
    )
    excluded = dict(read.excluded)
    if len(good) < len(read.rows):
        excluded["not_a_number"] = len(read.rows) - len(good)
    shown = {"by_status": read.by_status}
    return Measured(read.events, read.usable, points, excluded, read.late, shown)


def _scored(config: DetectorConfig, read: Read) -> Measured:
    rows = (
        Captured(
            row["event_id"],
            row["request_id"],
            row["trace_id"],
            row["at"],
            row["content"],
            row["citations"],
        )
        for row in read.rows
    )
    found = score(
        config,
        rows,
        events=read.events,
        usable=read.usable,
        excluded=read.excluded,
        late=read.late,
    )
    shown = {**found.shown, "by_status": read.by_status}
    return Measured(found.events, found.usable, found.points, found.excluded, found.late, shown)


def _message(config: DetectorConfig, found: Evaluation) -> str:
    change = found.figures["ratio" if config.method.name == RATIO else "drop"]
    return MESSAGES[config.signal.kind].format(change=change, limit=config.method.least_change)
