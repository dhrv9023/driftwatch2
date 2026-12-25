"""Starts the sample application: ``python -m driftwatch_sample_rag``."""

import uvicorn
from driftwatch_core.log_config import configure_logging, install_exception_hooks
from driftwatch_core.settings import Settings, load_settings, require_secrets
from driftwatch_providers import make_provider
from driftwatch_sdk import Client
from fastapi import FastAPI

from driftwatch_sample_rag.app import create_app
from driftwatch_sample_rag.pipeline import Pipeline
from driftwatch_sample_rag.store import PgStore, make_engine
from driftwatch_sample_rag.telemetry import EventSender, Tracing


def build(settings: Settings) -> FastAPI:
    require_secrets(settings, "database_password", "sample_api_token")
    assert settings.sample_api_token is not None  # noqa: S101 - narrowed for the type checker
    provider = make_provider(settings)
    engine = make_engine(settings)
    tracing = Tracing(settings)
    client = Client(settings.sample_api_url, settings.sample_api_token.get_secret_value())
    sender = EventSender(settings, client)
    pipeline = Pipeline(settings, provider, PgStore(engine), tracing, sender)

    def close() -> None:
        tracing.shutdown()  # Sends the spans that are still waiting.
        client.close()
        provider.close()
        engine.dispose()

    return create_app(pipeline, sender, on_close=close)


def create() -> FastAPI:
    settings = load_settings()
    configure_logging(settings)
    install_exception_hooks()
    return build(settings)


def run() -> None:
    settings = load_settings()
    # log_config=None: uvicorn's own handlers would bypass the redacting pipeline.
    uvicorn.run(
        "driftwatch_sample_rag.main:create",
        factory=True,
        host=settings.api_host,
        port=settings.sample_port,
        log_config=None,
        access_log=False,
    )
