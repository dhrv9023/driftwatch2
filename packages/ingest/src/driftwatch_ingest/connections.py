"""Clients for Redis and PostgreSQL, built from settings. A secret is never put in a URL string."""

from typing import Final

import redis
import redis.asyncio
import redis.asyncio.retry
import redis.retry
from driftwatch_core.settings import Settings, require_secrets
from redis.backoff import NoBackoff
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL

SOCKET_TIMEOUT_S: Final = 2.0
CONNECT_TIMEOUT_S: Final = 1.0
# One immediate retry: it covers a pooled connection that went stale when Redis restarted. The
# library default (10 retries with backoff) made an accept wait about 20 s with Redis gone, found
# by proof scenario 05. Retrying is the job of one layer: the SDK for the API (ADR-0018 D25), the
# worker's own backoff for the worker (D12).
REDIS_RETRIES: Final = 1


def redis_secret(settings: Settings) -> str:
    require_secrets(settings, "redis_password")
    assert settings.redis_password is not None  # noqa: S101 - narrowed for the type checker
    return settings.redis_password.get_secret_value()


def make_async_redis(settings: Settings) -> redis.asyncio.Redis:
    return redis.asyncio.Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        password=redis_secret(settings),
        decode_responses=True,
        socket_timeout=SOCKET_TIMEOUT_S,
        socket_connect_timeout=CONNECT_TIMEOUT_S,
        retry=redis.asyncio.retry.Retry(NoBackoff(), REDIS_RETRIES),
    )


def make_redis(settings: Settings) -> redis.Redis:
    return redis.Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        password=redis_secret(settings),
        decode_responses=True,
        socket_timeout=SOCKET_TIMEOUT_S,
        socket_connect_timeout=CONNECT_TIMEOUT_S,
        retry=redis.retry.Retry(NoBackoff(), REDIS_RETRIES),
    )


def database_url(settings: Settings) -> URL:
    """A URL object: its password is hidden when it is printed."""
    require_secrets(settings, "database_password")
    assert settings.database_password is not None  # noqa: S101 - narrowed for the type checker
    return URL.create(
        "postgresql+psycopg",
        username=settings.database_user,
        password=settings.database_password.get_secret_value(),
        host=settings.database_host,
        port=settings.database_port,
        database=settings.database_name,
    )


def make_engine(settings: Settings) -> Engine:
    """A pooled engine. Times are UTC for every connection (ADR-0018 D15)."""
    return create_engine(
        database_url(settings),
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": int(CONNECT_TIMEOUT_S),
            "options": "-c timezone=UTC",
        },
    )
