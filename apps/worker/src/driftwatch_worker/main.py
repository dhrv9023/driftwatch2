"""Starts the worker: ``python -m driftwatch_worker``."""

import signal
import threading

from driftwatch_core.log_config import configure_logging, install_exception_hooks
from driftwatch_core.settings import load_settings, require_secrets
from driftwatch_ingest.connections import make_engine, make_redis

from driftwatch_worker.health import serve
from driftwatch_worker.worker import Worker


def run() -> None:
    settings = load_settings()
    require_secrets(settings, "redis_password", "database_password")
    configure_logging(settings)
    install_exception_hooks()
    worker = Worker(settings, make_redis(settings), make_engine(settings))
    server = serve(settings.api_host, settings.worker_metrics_port, worker.metrics.registry)
    stop = threading.Event()
    # SIGTERM (docker stop) and Ctrl+C: finish the batch in hand, then leave (D14).
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    try:
        worker.run(stop)
    finally:
        server.shutdown()
        worker.engine.dispose()
