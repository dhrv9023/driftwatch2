"""A scratch database with observations at chosen times, for the tests of the detectors."""

import json
import random
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from driftwatch_detection.config import load_current
from driftwatch_detection.detectors import windows
from driftwatch_detector.runner import Runner
from driftwatch_ingest.detection_store import Declared, DetectionStore
from sqlalchemy import Engine, text

CONFIGS = load_current()
SIZES = {"latency": 300, "tokens-input": 300, "tokens-output": 300, "quality": 600}
PASSAGE = "The scrape interval is one minute by default. It can be changed in the configuration."
GOOD = "The scrape interval is one minute by default."
BAD = "Elephants migrate across northern savannas every winter."

_ADD = text("""
INSERT INTO request_observations (event_id, project_id, event_type, occurred_at, received_at,
    request_id, environment, operation, status, error_type, trace_id, model_version_id,
    prompt_version_id, retrieval_config_version, duration_ms, input_tokens, output_tokens,
    estimated_input_tokens, estimated_output_tokens, citations, content)
VALUES (:event_id, :project, :event_type, :at, :received, :request_id, 'test', :operation,
    :status, :error_type, :trace_id, :model, :prompt, :retrieval, :duration, :input, :output,
    :estimated_input, :estimated_output, CAST(:citations AS jsonb), CAST(:content AS jsonb))
""")


def ten_minutes(now: datetime | None = None) -> datetime:
    """The start of the newest finished window of 10 minutes; also that of a window of 5."""
    quality = next(config for config in CONFIGS if config.detector_id == "quality")
    return windows(quality, now or datetime.now(UTC))[-1]


class Traffic:
    """Requests with their model calls, written as the worker would store them."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        with engine.begin() as connection:
            self.model = connection.execute(
                text(
                    "INSERT INTO model_versions (provider_name, model_id, model_version)"
                    " VALUES ('stub', 'model-a', 'v1') RETURNING id"
                )
            ).scalar_one()
            self.prompt = connection.execute(
                text(
                    "INSERT INTO prompt_versions (prompt_id, prompt_version)"
                    " VALUES ('prompt-a', '3') RETURNING id"
                )
            ).scalar_one()

    def add(
        self,
        project: str,
        start: datetime,
        length: timedelta,
        count: int,
        *,
        factor: float = 1.0,
        answer: str | None = GOOD,
        bad: float = 0.0,
        status: str = "success",
        tokens: str = "measured",
        seed: int = 1,
        late: timedelta = timedelta(seconds=1),
    ) -> list[str]:
        """Evenly spread requests; ``factor`` scales durations and tokens, ``bad`` is the share
        of answers that no passage supports."""
        chance = random.Random(seed)  # noqa: S311 - test data
        rows, requests = [], []
        for number in range(count):
            at = start + length * number / count
            request = f"r-{uuid.uuid4().hex[:12]}"
            requests.append(request)
            spread = chance.uniform(0.8, 1.2)
            said = BAD if number < bad * count else answer
            content = None
            if said is not None:
                content = json.dumps(
                    {
                        "input_text": "What is the scrape interval by default?",
                        "output_text": said,
                        "retrieved_passages": [{"source_id": "s1", "text": PASSAGE}],
                    }
                )
            common: dict[str, Any] = {
                "project": project,
                "at": at,
                "received": at + late,
                "request_id": request,
                "status": status,
                "error_type": None if status in ("success", "cancelled") else "timeout",
                "trace_id": uuid.uuid4().hex,
                "input": None,
                "output": None,
                "estimated_input": None,
                "estimated_output": None,
                "duration": 600 * factor * spread,
                "prompt": self.prompt,
                "retrieval": "retrieval-1",
                "model": None,
                "citations": "[]",
                "content": None,
            }
            rows.append(
                common
                | {
                    "event_id": uuid.uuid4(),
                    "event_type": "request",
                    "operation": "rag.ask",
                    "citations": '[{"source_id": "s1"}]' if content else "[]",
                    "content": content,
                }
            )
            prefix = "estimated_" if tokens == "estimated" else ""
            counted = (
                {}
                if tokens == "unknown"
                else {
                    f"{prefix}input": int(900 * factor * spread),
                    f"{prefix}output": int(50 * factor * spread),
                }
            )
            rows.append(
                common
                | {
                    "event_id": uuid.uuid4(),
                    "event_type": "model_invocation",
                    "operation": "rag.generate",
                    "model": self.model,
                }
                | counted
            )
        with self.engine.begin() as connection:
            connection.execute(
                text("INSERT INTO projects (project_id) VALUES (:p) ON CONFLICT DO NOTHING"),
                {"p": project},
            )
            connection.execute(_ADD, rows)
        return requests

    def baseline(self, store: DetectionStore, project: str, end: datetime) -> Declared:
        """An hour of usual traffic, six requests a minute, and its declaration."""
        start = end - timedelta(hours=1)
        self.add(project, start, timedelta(hours=1), 360, seed=2)
        return declare(store, project, start, end)


def declare(store: DetectionStore, project: str, start: datetime, end: datetime) -> Declared:
    return store.declare_baseline(
        project, start, end, least=timedelta(minutes=5), most=timedelta(days=7)
    )


def states(engine: Engine, project: str, start: datetime) -> dict[str, tuple[str, str]]:
    """The newest state and reason of the window of each detector that starts at ``start``."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT DISTINCT ON (detector_id) detector_id, state, reason"
                " FROM detection.detections WHERE project_id = :project AND window_start = :start"
                " ORDER BY detector_id, revision DESC"
            ),
            {"project": project, "start": start},
        )
        return {row.detector_id: (row.state, row.reason) for row in rows}


def count(engine: Engine, table: str, project: str) -> int:
    with engine.connect() as connection:
        found: int = connection.execute(
            text(f"SELECT count(*) FROM detection.{table} WHERE project_id = :project"),  # noqa: S608
            {"project": project},
        ).scalar_one()
    return found


def metric(runner: Runner, name: str, **labels: str) -> float:
    return runner.metrics.registry.get_sample_value(name, labels) or 0.0


def names(found: Sequence[tuple[str, str]], kind: str) -> list[str]:
    return [value for name, value in found if name == kind]
