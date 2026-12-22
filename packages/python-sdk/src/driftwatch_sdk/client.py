"""The delivery client (ADR-0018 D25).

It retries only what the registry marks retryable, and network errors, with backoff and the
server's ``Retry-After``. It keeps no buffer: when delivery fails it raises DeliveryError and the
caller decides. A retry after a network error may deliver an event twice; the worker's unique
``event_id`` makes the second copy a no-op.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Self

import httpx

RETRYABLE: Final = frozenset({"rate_limited", "queue_unavailable", "backpressure"})
_MAX_WAIT_S: Final = 30.0


class DeliveryError(Exception):
    """Nothing in this request is known to be queued. ``code`` is a registry code or "network"."""

    def __init__(self, code: str, status: int | None, attempts: int) -> None:
        super().__init__(f"delivery failed: {code} (status {status}, {attempts} attempts)")
        self.code = code
        self.status = status
        self.attempts = attempts


@dataclass(slots=True)
class Counters:
    """Totals since the client was made. ``failed`` counts events of a request that raised."""

    attempted: int = 0
    accepted: int = 0
    rejected: int = 0
    retried: int = 0
    failed: int = 0


@dataclass(frozen=True, slots=True)
class SendResult:
    accepted: int
    rejected: int
    results: list[dict[str, Any]] = field(default_factory=list)


class Client:
    def __init__(
        self,
        base_url: str,
        token: str | None,
        *,
        timeout_s: float = 5.0,
        max_attempts: int = 4,
        backoff_base_s: float = 0.5,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self._http = httpx.Client(
            base_url=base_url, headers=headers, timeout=timeout_s, transport=transport
        )
        self._max_attempts = max_attempts
        self._backoff = backoff_base_s
        self._sleep = sleep
        self.counters = Counters()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def send(self, event: str) -> SendResult:
        """One event, as built by ``build_event``."""
        return self._deliver("/v1/events", event.encode("utf-8"), 1)

    def send_batch(self, events: Sequence[str]) -> SendResult:
        """Up to the server's batch limit, as one NDJSON request."""
        if not events:
            return SendResult(0, 0)
        body = "\n".join(events).encode("utf-8")
        return self._deliver("/v1/events/batch", body, len(events))

    def _deliver(self, path: str, body: bytes, count: int) -> SendResult:
        self.counters.attempted += count
        attempt = 0
        while True:
            attempt += 1
            code, status, wait, payload = self._try(path, body)
            if payload is not None:
                result = SendResult(payload["accepted"], payload["rejected"], payload["results"])
                self.counters.accepted += result.accepted
                self.counters.rejected += result.rejected
                return result
            if code not in RETRYABLE and code != "network":
                self.counters.failed += count
                raise DeliveryError(code, status, attempt)
            if attempt >= self._max_attempts:
                self.counters.failed += count
                raise DeliveryError(code, status, attempt)
            self.counters.retried += count
            self._sleep(min(wait or self._backoff * 2 ** (attempt - 1), _MAX_WAIT_S))

    def _try(
        self, path: str, body: bytes
    ) -> tuple[str, int | None, float | None, dict[str, Any] | None]:
        try:
            response = self._http.post(
                path, content=body, headers={"Content-Type": "application/x-ndjson"}
            )
        except httpx.TransportError:
            return "network", None, None, None
        payload = _json(response)
        # Per-event results come with 202, and with 400/422 when every event was rejected.
        # A failure of the whole request carries "errors" instead.
        if payload is not None and isinstance(payload.get("results"), list):
            return "", response.status_code, None, payload
        code = _first_code(payload) or ("internal" if response.status_code >= 500 else "unknown")
        return code, response.status_code, _retry_after(response), None


def _json(response: httpx.Response) -> dict[str, Any] | None:
    try:
        value = response.json()
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _first_code(payload: dict[str, Any] | None) -> str | None:
    if payload and isinstance(payload.get("errors"), list) and payload["errors"]:
        code = payload["errors"][0].get("code")
        return code if isinstance(code, str) else None
    return None


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("retry-after", "")
    return float(value) if value.isascii() and value.isdigit() else None
