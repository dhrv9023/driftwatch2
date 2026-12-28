"""Starts the API: ``python -m driftwatch_api``, or uvicorn with ``--factory`` and ``create``."""

import uvicorn
from driftwatch_core.log_config import configure_logging, install_exception_hooks
from driftwatch_core.settings import load_settings, require_secrets
from driftwatch_ingest.backlog import read_backlog
from driftwatch_ingest.connections import make_async_redis, make_engine
from driftwatch_ingest.detection_store import DetectionReader
from driftwatch_ingest.keys import StreamKeys
from driftwatch_ingest.queries import Reader, make_query_engine
from driftwatch_ingest.queue import RedisAcceptQueue
from fastapi import FastAPI

from driftwatch_api.app import create_app
from driftwatch_api.readiness import engine_probe


def create() -> FastAPI:
    settings = load_settings()
    require_secrets(settings, "redis_password", "database_password")
    configure_logging(settings)
    install_exception_hooks()
    client = make_async_redis(settings)
    keys = StreamKeys.from_prefix(settings.stream_prefix)
    engine = make_engine(settings)
    queue = RedisAcceptQueue(
        client,
        keys,
        wait_for_fsync=settings.redis_fsync_wait == "local",
    )
    return create_app(
        settings=settings,
        queue=queue,
        postgres_probe=engine_probe(engine),
        reader=DetectionReader(make_query_engine(settings)),
        monitored=(lambda: read_backlog(client, keys), Reader(engine).database_figures),
        heartbeat=DetectionReader(engine).heartbeat,
    )


def run() -> None:
    settings = load_settings()
    # log_config=None: uvicorn's own handlers would bypass the redacting pipeline.
    uvicorn.run(
        "driftwatch_api.main:create",
        factory=True,
        host=settings.api_host,
        port=settings.api_port,
        log_config=None,
        access_log=False,
    )
