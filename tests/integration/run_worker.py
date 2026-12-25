"""Test-only worker launcher with fault injection (ADR-0018 D14, D23). Never used in production.

    python run_worker.py [normal | kill-after-commit | kill-before-commit | stop-after-commit]

kill-after-commit ends the process between COMMIT and the acknowledgement (the _after_commit
seam); kill-before-commit ends it after the entries were read and before anything is stored.
stop-after-commit sends the process its own stop signal at the first of these two points.
Settings come from the environment that the test passes in.
"""

import os
import signal
import sys
import threading
from collections.abc import Sequence
from typing import Any

from driftwatch_core.log_config import configure_logging, install_exception_hooks
from driftwatch_core.settings import load_settings
from driftwatch_ingest.codec import Entry
from driftwatch_ingest.connections import make_engine, make_redis
from driftwatch_worker.worker import Worker

KILLED = 17


def main(mode: str) -> None:
    settings = load_settings(env_file=None)
    configure_logging(settings)
    install_exception_hooks()
    worker = Worker(settings, make_redis(settings), make_engine(settings))
    if mode == "kill-after-commit":

        def die_after_commit(entries: Sequence[Entry]) -> None:
            os._exit(KILLED)

        worker._after_commit = die_after_commit
    elif mode == "kill-before-commit":
        original = worker._store_batch

        def die_before_commit(entries: Any) -> None:
            os._exit(KILLED)

        worker._store_batch = die_before_commit  # type: ignore[method-assign]
        del original
    elif mode == "stop-after-commit":
        worker._after_commit = lambda entries: signal.raise_signal(signal.SIGTERM)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    if sys.platform == "win32":  # The test sends CTRL_BREAK_EVENT for a clean stop.
        signal.signal(signal.SIGBREAK, lambda *_: stop.set())
    worker.run(stop)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "normal")
