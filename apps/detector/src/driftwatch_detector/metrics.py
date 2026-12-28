"""The metrics of the runner. Every label comes from a fixed list: no project, no id."""

from typing import Final, get_args

from driftwatch_detection.config import DetectorConfig
from driftwatch_detection.detectors import Severity, State
from prometheus_client import CollectorRegistry, Counter, Gauge

CYCLE: Final = "cycle"  # The place of a failure that belongs to no detector.


class RunnerMetrics:
    def __init__(self, configs: tuple[DetectorConfig, ...]) -> None:
        self.registry = CollectorRegistry()
        names = [config.detector_id for config in configs]
        self.evaluations = Counter(
            "driftwatch_detector_evaluations",
            "Stored detections by detector and state.",
            ["detector", "state"],
            registry=self.registry,
        )
        self.alerts = Counter(
            "driftwatch_detector_alerts",
            "New alerts by detector and severity.",
            ["detector", "severity"],
            registry=self.registry,
        )
        self.failures = Counter(
            "driftwatch_detector_failures",
            "Evaluations that failed, by detector; cycle: the database could not be used.",
            ["detector"],
            registry=self.registry,
        )
        self.last_cycle = Gauge(
            "driftwatch_detector_last_cycle_timestamp_seconds",
            "When the last cycle ended with a heartbeat. 0: none yet.",
            registry=self.registry,
        )
        self.cycle_seconds = Gauge(
            "driftwatch_detector_cycle_seconds",
            "How long the last cycle took.",
            registry=self.registry,
        )
        self.projects = Gauge(
            "driftwatch_detector_projects", "Projects in the last cycle.", registry=self.registry
        )
        self.left_out = Gauge(
            "driftwatch_detector_projects_left_out",
            "Projects over the limit, which nobody watches.",
            registry=self.registry,
        )
        # Every series exists from the start, so a missing one means a missing runner.
        for name in names:
            for state in get_args(State):
                self.evaluations.labels(detector=name, state=state)
            for severity in get_args(Severity):
                self.alerts.labels(detector=name, severity=severity)
        for name in (*names, CYCLE):
            self.failures.labels(detector=name)
