"""Starts the detector runner: ``python -m driftwatch_detector``."""

import signal
import threading

from driftwatch_core.log_config import configure_logging, install_exception_hooks
from driftwatch_core.settings import load_settings, require_secrets
from driftwatch_detection.config import load_current
from driftwatch_ingest.detection_store import DetectionStore, make_detector_engine

from driftwatch_detector.health import serve
from driftwatch_detector.runner import Runner


def run() -> None:
    settings = load_settings()
    require_secrets(settings, "database_password")  # Not Redis: the runner has no access to it.
    configure_logging(settings)
    install_exception_hooks()
    configs = load_current()  # A malformed file stops the start here.
    engine = make_detector_engine(settings)
    runner = Runner(settings, DetectionStore(engine), configs)
    stop = threading.Event()
    server = serve(
        settings.api_host,
        settings.detector_metrics_port,
        runner.metrics.registry,
        lambda: not stop.is_set(),
    )
    # SIGTERM (docker stop) and Ctrl+C: finish the cycle in hand, then leave.
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    try:
        runner.run(stop)
    finally:
        server.shutdown()
        engine.dispose()
