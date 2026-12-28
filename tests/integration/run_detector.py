"""The detector runner on the host for the kill tests: ``run_detector.py MODE``.

One cycle. In a kill mode the process ends itself at that point, without any clean-up, as a kill
from outside would.
"""

import os
import sys
from datetime import datetime
from typing import Any

from driftwatch_core.settings import load_settings
from driftwatch_detection.config import load_current
from driftwatch_detector.runner import Runner
from driftwatch_ingest import detection_store
from driftwatch_ingest.detection_store import DetectionStore, make_detector_engine

KILLED = 137


def kill(*_: Any, **__: Any) -> Any:
    os._exit(KILLED)


def main() -> None:
    mode, now = sys.argv[1], datetime.fromisoformat(sys.argv[2])
    settings = load_settings(env_file=None)
    store = DetectionStore(make_detector_engine(settings))
    if mode == "before-storing":
        store.record = kill  # type: ignore[method-assign]
    elif mode == "between-alert-and-detection":
        detection_store._add_detection = kill
    elif mode == "after-storing":
        real = store.record

        def record(finding: Any) -> Any:
            stored = real(finding)
            if stored is not None and stored.new_alert:
                kill()
            return stored

        store.record = record  # type: ignore[method-assign]
    elif mode == "before-heartbeat":
        store.beat = kill  # type: ignore[method-assign]
    else:
        assert mode == "normal"
    Runner(settings, store, load_current(), now=lambda: now).cycle()


if __name__ == "__main__":
    main()
