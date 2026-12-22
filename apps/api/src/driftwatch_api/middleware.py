"""The body-size limit, enforced before anything is parsed (ADR-0018 D4).

This is a plain ASGI middleware. It looks at ``Content-Length`` first, so that an oversized body
is never read, and counts the bytes of a body that has no length (chunked) as they arrive.
"""

from typing import Final

from driftwatch_core.errors import ErrorCode
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from driftwatch_api.responses import request_rejection

LIMITED_PREFIX: Final = "/v1/"


class _TooLarge(Exception):
    """The body is over the limit."""


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp, *, limit: int) -> None:
        self._app = app
        self._limit = limit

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
        response = request_rejection(ErrorCode.PAYLOAD_TOO_LARGE)
        await response(scope, receive, send)


def _content_length(scope: Scope) -> int | None:
    for name, value in scope["headers"]:
        if name == b"content-length":
            text = value.decode("latin-1")
            return int(text) if text.isascii() and text.isdigit() else None
    return None
