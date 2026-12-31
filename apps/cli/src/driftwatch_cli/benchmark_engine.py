"""One virtual run: requests in, the production runner over them, a record out (P7-D2).

``Runner.cycle()`` and ``DetectionStore`` of Phase 6A are called as they are. Every figure in the
record comes from the tables that they wrote; ``created_at`` of an alert is that of the store.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from driftwatch_benchmark.metrics import ABSURD, CONTROLLED
from driftwatch_benchmark.records import Alert, RunRecord, Series, State
from driftwatch_benchmark.schema import Scenario, Split
from driftwatch_core.settings import Settings
from driftwatch_detection.config import DetectorConfig, load_current
from driftwatch_detector.runner import Runner
from driftwatch_ingest.detection_store import DetectionStore
from sqlalchemy import Engine, text

from driftwatch_cli import benchmark_traffic as traffic
from driftwatch_cli.benchmark_store import VirtualTime, virtual_engine

PROJECT: Final = "app-one"  # Neutral on purpose: the detector must not learn anything from it.
BEGIN: Final = datetime(2030, 1, 1, tzinfo=UTC)
LOOK: Final = timedelta(seconds=30)
AFTER: Final = timedelta(minutes=2)  # The last window has to settle and be looked at.
ABSURD_LIMIT: Final = 50.0

_PROJECT = text("INSERT INTO projects (project_id) VALUES (:project)")
_ADD = text("""
INSERT INTO request_observations (event_id, project_id, event_type, occurred_at, received_at,
    ingested_at, request_id, environment, operation, status, error_type, trace_id, duration_ms,
    input_tokens, output_tokens, citations, content)
VALUES (:event_id, :project, :event_type, :at, :received, :received, :request_id, 'development',
    :operation, :status, :error_type, :trace_id, :duration, :input, :output,
    CAST(:citations AS jsonb), CAST(:content AS jsonb))
""")
_STATES = text("""
SELECT DISTINCT ON (detector_id, window_start) detector_id, window_start, state
FROM detection.detections WHERE project_id = :project
ORDER BY detector_id, window_start, revision DESC
""")
_ALERTS = text("""
SELECT detector_id, severity, window_start, window_end, created_at
FROM detection.alerts WHERE project_id = :project ORDER BY created_at, detector_id
""")


class Incomplete(Exception):
    """A window has no state although it was looked at. The message is a fixed text."""


@dataclass(frozen=True, slots=True)
class Task:
    """What one run needs. It can be sent to another process."""

    scenario: Scenario
    split: Split
    level: float | str | None
    expected: bool
    repeat: int
    seed: str
    controls: bool
    attempt: int = 1


def configurations(controls: bool) -> tuple[DetectorConfig, ...]:
    """The detectors of Phase 6A, and for the controls one whose limit nothing real reaches. That
    one is made in memory; no configuration file changes (P7-D14)."""
    current = load_current()
    if not controls:
        return current
    content = next(c for c in current if c.detector_id == CONTROLLED).model_dump(mode="json")
    content["detector_id"] = ABSURD
    content["method"] |= {"least_change": ABSURD_LIMIT, "critical_change": ABSURD_LIMIT}
    return (*current, DetectorConfig.model_validate(content))


def run(task: Task, database: Settings, pool: traffic.Pool | None,
        other: traffic.Pool | None) -> RunRecord:  # fmt: skip
    """One run in a database of its own."""
    scenario, configs = task.scenario, configurations(task.controls)
    course = traffic.plan(scenario, task.seed, BEGIN)
    asked = traffic.requests(scenario, task.level, task.seed, course, pool, other)
    time = VirtualTime(course.baseline_start)
    settings = database.model_copy(
        update={
            "project_token_hashes": {PROJECT: "0" * 64},
            "capture_allowlist": frozenset({PROJECT}),
        }
    )
    with virtual_engine(database, time) as engine:
        with engine.begin() as connection:
            connection.execute(_PROJECT, {"project": PROJECT})
            connection.execute(_ADD, traffic.rows(asked, PROJECT, task.seed))
        store = DetectionStore(engine)
        time.move_to(course.watch_start)
        rule = configs[0].baseline
        store.declare_baseline(
            PROJECT,
            course.baseline_start,
            course.watch_start,
            least=timedelta(seconds=rule.min_length_s),
            most=timedelta(seconds=rule.max_length_s),
        )
        runner = Runner(settings, store, configs, now=time.now)
        offset = random.Random(f"{task.seed}:looks").randrange(30)  # noqa: S311 - a simulation
        look = course.watch_start + timedelta(seconds=offset)
        while look <= course.watch_end + AFTER:
            time.move_to(look)
            runner.cycle()
            look += LOOK
        series, alerts = outcome(engine, PROJECT, configs, course.watch_start, course.watch_end)
    return RunRecord(
        scenario_id=scenario.scenario_id,
        scenario_version=scenario.scenario_version,
        scenario_sha256=scenario.sha256,
        kind=scenario.kind,
        split=task.split,
        level=task.level,
        expected=task.expected,
        harmful=scenario.fault is not None and scenario.fault.harmful,
        repeat=task.repeat,
        attempt=task.attempt,
        seed=task.seed,
        clock="virtual",
        baseline_start=course.baseline_start,
        baseline_end=course.watch_start,
        watch_start=course.watch_start,
        watch_end=course.watch_end,
        fault_start=course.fault_start,
        fault_end=course.fault_end,
        requests=len(asked),
        failed_requests=sum(r.answer.error is not None for r in asked),
        configurations={c.detector_id: c.sha256 for c in configs},
        series=series,
        alerts=alerts,
    )


def outcome(
    engine: Engine, project: str, configs: Sequence[DetectorConfig], start: datetime, end: datetime
) -> tuple[dict[str, Series], list[Alert]]:
    """What the detectors stored for the windows that lie in the period as a whole."""
    with engine.connect() as connection:
        states: dict[tuple[str, datetime], Any] = {
            (row.detector_id, row.window_start): row.state
            for row in connection.execute(_STATES, {"project": project})
        }
        alerts = [
            Alert(
                detector=row.detector_id,
                severity=row.severity,
                window_start=row.window_start,
                window_end=row.window_end,
                created_at=row.created_at,
            )
            for row in connection.execute(_ALERTS, {"project": project})
        ]
    series = {}
    for config in configs:
        length = config.window.length_s
        first = datetime.fromtimestamp(-(-int(start.timestamp()) // length) * length, UTC)
        found: list[State] = []
        while first + (len(found) + 1) * config.length <= end:
            state = states.get((config.detector_id, first + len(found) * config.length))
            if state is None:
                raise Incomplete("a window of the watch has no state")
            found.append(state)
        series[config.detector_id] = Series(first=first, length_s=length, states=found)
    return series, alerts
