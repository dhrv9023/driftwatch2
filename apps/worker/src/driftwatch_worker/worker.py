"""The worker loop (ADR-0018 D11 to D16, ADR-0015).

Order for every batch, exactly: read, re-validate, insert and COMMIT, then one Redis transaction
that acknowledges, deletes, counts and clears the attempt record. Nothing is acknowledged before
the commit has returned. An outage spends no attempt; only a failure of the message itself does.
"""

import secrets
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

import redis
import structlog
from driftwatch_core.errors import ErrorCode
from driftwatch_core.settings import Settings
from driftwatch_core.validation import validate_json_text
from driftwatch_ingest.classify import Kind, classify
from driftwatch_ingest.codec import Entry, MalformedEntry, decode, format_time
from driftwatch_ingest.keys import GROUP, StreamKeys
from driftwatch_ingest.metrics import WorkerMetrics
from driftwatch_ingest.persist import clear_expired_content, store_event
from sqlalchemy import Engine, text

log = structlog.get_logger("driftwatch.worker")

# The same entry failing with a connection-type error while the probe succeeds (D12 safeguard).
CONNECTION_STRIKES: Final = 3
_CONFLICT_PAUSE_S: Final = 0.05
# How often content past its retention is cleared, and how many rows one transaction may touch.
RETENTION_INTERVAL_S: Final = 3600.0
_RETENTION_BATCH: Final = 1000


@dataclass(slots=True)
class _Attempt:
    count: int
    not_before_ms: int


class Worker:
    def __init__(
        self,
        settings: Settings,
        client: redis.Redis,
        engine: Engine,
        *,
        metrics: WorkerMetrics | None = None,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings
        self.redis = client
        self.engine = engine
        self.keys = StreamKeys.from_prefix(settings.stream_prefix)
        self.consumer = f"worker-{secrets.token_hex(4)}"
        self.metrics = metrics or WorkerMetrics()
        self._clock = clock
        self._sleep = sleep
        self._strikes: dict[str, int] = {}
        self._next_retention = 0.0  # At start, then every RETENTION_INTERVAL_S.
        # Test seam (D14): runs between COMMIT and the acknowledgement. Empty in production.
        self._after_commit: Callable[[Sequence[Entry]], None] = lambda entries: None

    # ----- set-up and loop

    def ensure_group(self) -> None:
        try:
            self.redis.xgroup_create(self.keys.events, GROUP, id="0", mkstream=True)
        except redis.exceptions.ResponseError as error:
            if "BUSYGROUP" not in str(error):
                raise

    def run(self, stop: threading.Event) -> None:
        """Until ``stop`` is set; the batch in hand is always finished first (D14)."""
        self._call_redis(self.ensure_group, stop)
        log.info("worker_started", consumer=self.consumer)
        while not stop.is_set():
            self._call_redis(lambda: self.step(block_ms=1000), stop)
            self.apply_retention()
        log.info("worker_stopped", consumer=self.consumer)

    def _call_redis(self, action: Callable[[], object], stop: threading.Event) -> None:
        """Retry an action while Redis cannot be reached; entries stay in the group meanwhile."""
        delay = 1.0
        while not stop.is_set():
            try:
                action()
                return
            except redis.exceptions.ConnectionError, redis.exceptions.TimeoutError:
                self.metrics.failures.labels(**{"class": "transient"}).inc()
                log.warning("redis_unavailable", retry_in_s=delay)
                stop.wait(delay)
                delay = min(delay * 2, self.settings.outage_probe_interval_ms / 1000)

    def step(self, block_ms: int = 0) -> int:
        """One read and process cycle. Returns the number of entries settled or deferred."""
        self._reclaim()
        due = self._due(self._read("0"))  # Own pending first (D11).
        if not due:
            due = self._read(">", block_ms)
        if due:
            self._process(due)
        self._update_pending_gauges()
        return len(due)

    # ----- retention

    def apply_retention(self) -> int:
        """Clear captured content older than the retention (ADR-0019 D17). Returns the rows changed.

        One bounded transaction per call, so that a large backlog never stops the ingestion loop.
        A database failure is left for the next interval: the loop itself handles outages.
        """
        now = self._clock()
        if now < self._next_retention:
            return 0
        days = self.settings.content_retention_days
        try:
            with self.engine.begin() as connection:
                cleared = clear_expired_content(connection, days, _RETENTION_BATCH)
        except Exception as error:
            log.warning("retention_failed", error_type=type(error).__name__)
            cleared = 0
        # A full batch means that more may be waiting: continue on the next turn of the loop.
        self._next_retention = now if cleared == _RETENTION_BATCH else now + RETENTION_INTERVAL_S
        if cleared:
            log.info("content_cleared", rows=cleared, retention_days=days)
        return cleared

    # ----- reading

    def _read(self, start: str, block_ms: int = 0) -> list[tuple[str, dict[str, str]]]:
        reply: Any = self.redis.xreadgroup(
            GROUP,
            self.consumer,
            {self.keys.events: start},
            count=self.settings.worker_batch_size,
            block=block_ms if start == ">" and block_ms else None,
        )
        if not reply:
            return []
        entries = reply[0][1] if isinstance(reply, list) else next(iter(reply.values()))[0]
        # An entry deleted after delivery reads back with no fields; it needs no work.
        return [(entry_id, fields) for entry_id, fields in entries if fields]

    def _reclaim(self) -> None:
        """Take over entries another consumer left pending for too long (D11)."""
        self.redis.xautoclaim(
            self.keys.events,
            GROUP,
            self.consumer,
            min_idle_time=self.settings.pending_idle_ms,
            start_id="0-0",
            count=self.settings.worker_batch_size,
            justid=True,
        )

    def _due(self, raw: list[tuple[str, dict[str, str]]]) -> list[tuple[str, dict[str, str]]]:
        if not raw:
            return []
        now_ms = int(self._clock() * 1000)
        records: Any = self.redis.hmget(self.keys.attempts, [entry_id for entry_id, _ in raw])
        return [
            item
            for item, record in zip(raw, records, strict=True)
            if record is None or _parse_attempt(record).not_before_ms <= now_ms
        ]

    # ----- processing

    def _process(self, raw: list[tuple[str, dict[str, str]]]) -> None:
        began = time.perf_counter()
        good: list[Entry] = []
        for entry_id, fields in raw:
            try:
                entry = decode(entry_id, fields)
            except MalformedEntry:
                self._dead_letter(entry_id, fields, ErrorCode.MALFORMED_JSON.value, 0)
                continue
            result = validate_json_text(
                entry.text, capture_allowlist=self.settings.capture_allowlist
            )
            if not result.valid:  # The API validates first, so this should not happen (D13).
                self._dead_letter(entry_id, fields, result.errors[0].code.value, 0)
                continue
            good.append(entry)
        if good:
            self._store_batch(good)
        self.metrics.batch_duration.observe(time.perf_counter() - began)

    def _store_batch(self, entries: list[Entry]) -> None:
        try:
            added = self._commit(entries)
        except Exception as error:
            kind = classify(error)
            if kind is Kind.OUTAGE:
                self._wait_out_outage(error)
                return  # The entries stay pending and are read again; no attempt is spent.
            # Isolate the failing entry (D14).
            for entry in entries:
                self._store_one(entry)
            return
        self._acknowledge(entries, added)

    def _commit(self, entries: Sequence[Entry]) -> list[bool]:
        with self.engine.begin() as connection:  # COMMIT when the block ends without error.
            added = [store_event(connection, e.text, e.received_at) for e in entries]
        self._after_commit(entries)
        return added

    def _store_one(self, entry: Entry) -> None:
        try:
            added = self._commit([entry])
        except Exception as error:
            self._handle_failure(entry, error)
            return
        self._strikes.pop(entry.entry_id, None)
        self._acknowledge([entry], added)

    def _handle_failure(self, entry: Entry, error: Exception) -> None:
        kind = classify(error)
        if kind is Kind.DUPLICATE:
            self._acknowledge([entry], [False])
            return
        if kind is Kind.CONFLICT:
            self.metrics.failures.labels(**{"class": "transient"}).inc()
            self._sleep(_CONFLICT_PAUSE_S)
            return
        if kind is Kind.OUTAGE:
            if not self._postgres_answers():
                self._wait_out_outage(error)
                return
            strikes = self._strikes.get(entry.entry_id, 0) + 1
            self._strikes[entry.entry_id] = strikes
            if strikes < CONNECTION_STRIKES:
                self.metrics.failures.labels(**{"class": "transient"}).inc()
                return
            kind = Kind.OTHER  # The safeguard: it is this message, not the database.
        self._spend_attempt(entry, kind, error)

    def _spend_attempt(self, entry: Entry, kind: Kind, error: Exception) -> None:
        self.metrics.failures.labels(**{"class": "message_specific"}).inc()
        record: Any = self.redis.hget(self.keys.attempts, entry.entry_id)
        count = (_parse_attempt(record).count if record else 0) + 1
        log.warning(
            "store_failed",
            entry_id=entry.entry_id,
            event_id=entry.event_id,
            attempt=count,
            error_type=type(error).__name__,  # The type only: a message can quote a value.
        )
        if count >= self.settings.worker_max_attempts:
            reason = (
                ErrorCode.PERSISTENCE_CONSTRAINT_VIOLATION
                if kind is Kind.CONSTRAINT
                else ErrorCode.RETRIES_EXHAUSTED
            )
            fields = {"event_id": entry.event_id, "event": entry.text}
            self._dead_letter(entry.entry_id, fields, reason.value, count)
            return
        delay_ms = min(
            self.settings.retry_backoff_base_ms * 2 ** (count - 1),
            self.settings.retry_backoff_cap_ms,
        )
        not_before = int(self._clock() * 1000) + delay_ms
        self.redis.hset(self.keys.attempts, entry.entry_id, f"{count}|{not_before}")
        self.metrics.entries.labels(result="retried").inc()

    # ----- settling

    def _acknowledge(self, entries: Sequence[Entry], added: Sequence[bool]) -> None:
        ids = [entry.entry_id for entry in entries]
        persisted = sum(added)
        duplicates = len(added) - persisted
        with self.redis.pipeline(transaction=True) as pipe:
            pipe.xack(self.keys.events, GROUP, *ids)
            pipe.xdel(self.keys.events, *ids)
            if persisted:
                pipe.hincrby(self.keys.stats, "persisted", persisted)
            if duplicates:
                pipe.hincrby(self.keys.stats, "duplicates_ignored", duplicates)
            pipe.hdel(self.keys.attempts, *ids)
            pipe.execute()
        self.metrics.entries.labels(result="persisted").inc(persisted)
        self.metrics.entries.labels(result="duplicate").inc(duplicates)

    def _dead_letter(
        self, entry_id: str, fields: dict[str, str], reason: str, attempts: int
    ) -> None:
        """Move one entry to the dead-letter stream in one transaction (D13, D16)."""
        moved = {
            "reason_code": reason,
            "attempts": str(attempts),
            "failed_at": format_time(datetime.now(UTC)),
            "orig_entry_id": entry_id,
            "event_id": fields.get("event_id", ""),
            "event": fields.get("event", ""),
        }
        with self.redis.pipeline(transaction=True) as pipe:
            pipe.xadd(self.keys.dead, moved)  # type: ignore[arg-type]
            pipe.xack(self.keys.events, GROUP, entry_id)
            pipe.xdel(self.keys.events, entry_id)
            pipe.hincrby(self.keys.stats, "dead_lettered", 1)
            pipe.hdel(self.keys.attempts, entry_id)
            pipe.execute()
        self._strikes.pop(entry_id, None)
        self.metrics.dead_lettered(reason)
        log.warning(
            "dead_lettered", entry_id=entry_id, event_id=moved["event_id"], reason_code=reason
        )

    # ----- outages

    def _postgres_answers(self) -> bool:
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:
            return False
        return True

    def _wait_out_outage(self, error: BaseException) -> None:
        """Stop reading and probe until PostgreSQL answers (D12). Counters stay unchanged."""
        self.metrics.failures.labels(**{"class": "transient"}).inc()
        log.warning("postgres_unavailable", error_type=type(error).__name__)
        delay = 1.0
        cap = self.settings.outage_probe_interval_ms / 1000
        while not self._postgres_answers():
            self._sleep(delay)
            delay = min(delay * 2, cap)
        log.info("postgres_available")

    def _update_pending_gauges(self) -> None:
        summary: Any = self.redis.xpending(self.keys.events, GROUP)
        self.metrics.pending.set(int(summary["pending"]))
        oldest = 0.0
        if summary["pending"]:
            first: Any = self.redis.xpending_range(self.keys.events, GROUP, "-", "+", 1)
            if first:
                oldest = int(first[0]["time_since_delivered"]) / 1000
        self.metrics.oldest_pending_age.set(oldest)


def _parse_attempt(record: str) -> _Attempt:
    count, _, not_before = record.partition("|")
    return _Attempt(int(count), int(not_before or 0))
