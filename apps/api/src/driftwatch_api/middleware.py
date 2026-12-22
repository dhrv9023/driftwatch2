"""The body-size limit, enforced before anything is parsed (ADR-0018 D4).

This is a plain ASGI middleware. It looks at ``Content-Length`` first, so that an oversized body
is never read, and counts the bytes of a body that has no length (chunked) as they arrive.
"""

import time
from collections.abc import Callable
from typing import Final

from driftwatch_core.errors import ErrorCode
from driftwatch_ingest.metrics import ApiMetrics, endpoint_label, status_class
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from driftwatch_api.responses import request_rejection

LIMITED_PREFIX: Final = "/v1/"


class _TooLarge(Exception):
    """The body is over the limit."""


class MetricsMiddleware:
    """Counts every HTTP request by fixed endpoint name and status class (ADR-0018 D18)."""

    def __init__(self, app: ASGIApp, *, metrics: ApiMetrics) -> None:
        self._app = app
        self._metrics = metrics

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        endpoint = endpoint_label(scope["path"])
        status = 500
        began = time.perf_counter()

        async def tracked_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = int(message["status"])
            await send(message)

        try:
            await self._app(scope, receive, tracked_send)
        finally:
            self._metrics.requests.labels(
                endpoint=endpoint, status_class=status_class(status)
            ).inc()
            self._metrics.duration.labels(endpoint=endpoint).observe(time.perf_counter() - began)


class BodyLimitMiddleware:
    def __init__(
        self, app: ASGIApp, *, limit: int, on_refuse: Callable[[ErrorCode], None] = lambda _: None
    ) -> None:
        self._app = app
        self._limit = limit
        self._on_refuse = on_refuse

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(LIMITED_PREFIX):
            await self._app(scope, receive, send)
            return
        declared = _content_length(scope)
        if declared is not None and declared > self._limit:
            await self._refuse(scope, receive, send)
            return

        received = 0
        started = False

        async def counted_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self._limit:
                    raise _TooLarge
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self._app(scope, counted_receive, tracked_send)
        except _TooLarge:
            if started:  # A response is already on its way; it cannot be replaced.
                raise
            await self._refuse(scope, receive, send)

    async def _refuse(self, scope: Scope, receive: Receive, send: Send) -> None:
        self._on_refuse(ErrorCode.PAYLOAD_TOO_LARGE)
        response = request_rejection(ErrorCode.PAYLOAD_TOO_LARGE)
        await response(scope, receive, send)


def _content_length(scope: Scope) -> int | None:
    for name, value in scope["headers"]:
        if name == b"content-length":
            text = value.decode("latin-1")
            return int(text) if text.isascii() and text.isdigit() else None
    return None
