"""The age of the detector runner's heartbeat, as a metric of the API (gate 6A-10, A6-D24).

It belongs to the API because a metric of the runner would disappear together with the runner.
"""

import asyncio
import contextlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Final

import structlog
from driftwatch_ingest.queries import Row
from prometheus_client import CollectorRegistry, Gauge

INTERVAL_S: Final = 5.0
READ_TIMEOUT_S: Final = 3.0
_NAN: Final = float("nan")

log = structlog.get_logger("driftwatch.api")

ReadHeartbeat = Callable[[], Row | None]  # It may block.


class HeartbeatMonitor:
    def __init__(
        self, registry: CollectorRegistry, read: ReadHeartbeat, *, timeout: float = READ_TIMEOUT_S
    ) -> None:
        self.age = Gauge(
            "driftwatch_detector_heartbeat_age_seconds",
            "Age of the detector runner's last heartbeat. NaN: there is none, or it is not"
            " readable. More than 120: the runner is stale.",
            registry=registry,
        )
        self.age.set(_NAN)
        self._read = read
        self._timeout = timeout
        # One thread of its own: a call that hangs holds up nothing but the next reading.
        self._thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="heartbeat")
        self._call: asyncio.Future[Row | None] | None = None
        self._failing = False
        self._task: asyncio.Task[None] | None = None

    def start(self, interval: float = INTERVAL_S) -> None:
        self._task = asyncio.create_task(self._loop(interval))

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._thread.shutdown(wait=False, cancel_futures=True)

    async def _loop(self, interval: float) -> None:
        while True:
            await self.refresh()
            await asyncio.sleep(interval)

    async def refresh(self) -> None:
        try:
            if self._call is None or self._call.done():
                loop = asyncio.get_running_loop()
                self._call = loop.run_in_executor(self._thread, self._read)
            done, _ = await asyncio.wait({self._call}, timeout=self._timeout)
            if not done:
                raise TimeoutError
            beat = self._call.result()
        except Exception as error:
            self.age.set(_NAN)
            if not self._failing:  # One line when it starts to fail, not one per reading.
                log.warning("monitor_failed", source="heartbeat", error_type=type(error).__name__)
            self._failing = True
            return
        self.age.set(_NAN if beat is None else beat["age_s"])
        if self._failing:
            log.info("monitor_recovered", source="heartbeat")
        self._failing = False
