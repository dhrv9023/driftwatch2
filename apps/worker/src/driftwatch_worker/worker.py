"""The worker loop (ADR-0018 D11 to D16, ADR-0015).

Order for every batch, exactly: read, re-validate, insert and COMMIT, then one Redis transaction
that acknowledges, deletes, counts and clears the attempt record. Nothing is acknowledged before
the commit has returned. An outage spends no attempt; only a failure of the message itself does.
"""

import json
import secrets
import threading
import time
from collections import Counter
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
from driftwatch_ingest.queue import refused_for_memory
from sqlalchemy import Engine, text

log = structlog.get_logger("driftwatch.worker")

# The same entry failing with a connection-type error while the probe succeeds (D12 safeguard).
CONNECTION_STRIKES: Final = 3
_CONFLICT_PAUSE_S: Final = 0.05
# How often content past its retention is cleared, and how many rows one transaction may touch.
RETENTION_INTERVAL_S: Final = 3600.0
_RETENTION_BATCH: Final = 1000
_DEAD_BATCH: Final = 50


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
        self._stop = threading.Event()  # Replaced by run().
        self._strikes: dict[str, int] = {}
        # Entries that wait although Redis could not record it: entry id to not-before, in ms.
        self._deferred: dict[str, int] = {}
        # Counts of settled entries that Redis had no memory to add yet.
        self._owed: Counter[str] = Counter()
        self._next_retention = 0.0  # At start, then every RETENTION_INTERVAL_S.
        self._dead_cursor = "-"  # Dead letters up to here have been looked at in this round.
        # Test seam (D14): runs between COMMIT and the acknowledgement. Empty in production.
        self._after_commit: Callable[[Sequence[Entry]], None] = lambda entries: None

    # ----- set-up and loop

    def ensure_group(self) -> None:
        try:
            self.redis.xgroup_create(self.keys.events, GROUP, id="0", mkstream=True)
        except redis.exceptions.ResponseError as error:
            if "BUSYGROUP" in str(error):
                return
            # A full Redis refuses this command before it looks for the group. A worker that
            # cannot start could never drain it, so ask whether the group is there.
            if not refused_for_memory(error) or not self._group_exists():
                raise

    def _group_exists(self) -> bool:
        try:
            groups: Any = self.redis.xinfo_groups(self.keys.events)
        except redis.exceptions.ResponseError:  # No such stream.
            return False
        return any(group["name"] == GROUP for group in groups)

    def run(self, stop: threading.Event) -> None:
        """Until ``stop`` is set; the batch in hand is always finished first (D14)."""
        self._stop = stop
        self._call_redis(self.ensure_group, stop)
        log.info("worker_started", consumer=self.consumer)
        while not stop.is_set():
            self._call_redis(lambda: self.step(block_ms=1000), stop)
            if not stop.is_set():
                self.apply_retention()
        if self._owed:
            log.warning("counts_not_recorded", **self._owed)
        log.info("worker_stopped", consumer=self.consumer)

    def _call_redis(self, action: Callable[[], object], stop: threading.Event) -> None:
        """Retry an action while Redis cannot be reached or is full; entries stay in the group."""
        delay = 1.0
        while not stop.is_set():
            try:
                action()
                return
            except redis.exceptions.RedisError as error:
                unreachable = redis.exceptions.ConnectionError, redis.exceptions.TimeoutError
                if not isinstance(error, unreachable) and not refused_for_memory(error):
                    raise
                self.metrics.failures.labels(**{"class": "transient"}).inc()
                reason = "redis_unavailable" if isinstance(error, unreachable) else "redis_full"
                log.warning(reason, retry_in_s=delay)
                stop.wait(delay)
                delay = min(delay * 2, self.settings.outage_probe_interval_ms / 1000)

    def step(self, block_ms: int = 0) -> int:
        """One read and process cycle. Returns the number of entries settled or deferred."""
        self._record_owed_counts()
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
        """Clear captured content older than the retention (ADR-0019 D17), in PostgreSQL and in
        the dead-letter stream (ADR-0020 B10). Returns the rows changed.

        One bounded transaction each per call, so that a large backlog never stops the ingestion
        loop. A failure is left for the next interval: the loop itself handles outages.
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
        try:
            more_dead = self._clear_dead_letters(days)
        except redis.exceptions.RedisError as error:
            log.warning("retention_failed", error_type=type(error).__name__)
            more_dead = False
        # A full batch means that more may be waiting: continue on the next turn of the loop.
        more = cleared == _RETENTION_BATCH or more_dead
        self._next_retention = now if more else now + RETENTION_INTERVAL_S
        if cleared:
            log.info("content_cleared", rows=cleared, retention_days=days)
        return cleared

    def _clear_dead_letters(self, days: int) -> bool:
        """Replace old dead letters by copies without content. True if more may be waiting.

        A stream entry cannot be changed, so the copy is added and the old entry deleted in one
        transaction: the number of entries stays equal to the count. WATCH makes sure that no
        other worker has done the same meanwhile. The time is Redis's, like that in the ids.
        """
        key = self.keys.dead
        with self.redis.pipeline(transaction=True) as pipe:
            pipe.watch(key)  # type: ignore[no-untyped-call]
            seconds, _ = pipe.time()
            before = f"({(int(seconds) - days * 86400) * 1000}-0"
            entries: Any = pipe.xrange(key, self._dead_cursor, before, count=_DEAD_BATCH)
            changed = 0
            pipe.multi()
            for entry_id, fields in entries:
                kept = _without_content(fields.get("event", ""), keep_invalid=False)
                if kept != fields.get("event", ""):
                    pipe.xadd(key, {**fields, "event": kept})
                    pipe.xdel(key, entry_id)
                    changed += 1
            try:
                if changed:
                    pipe.execute()
            except redis.exceptions.WatchError:
                return True  # Something else was written there: look again on the next turn.
        if changed:
            log.info("dead_letters_cleared", entries=changed, retention_days=days)
        more = len(entries) == _DEAD_BATCH
        self._dead_cursor = f"({entries[-1][0]}" if more else "-"
        return more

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
        self._deferred = {key: until for key, until in self._deferred.items() if until > now_ms}
        records: Any = self.redis.hmget(self.keys.attempts, [entry_id for entry_id, _ in raw])
        return [
            item
            for item, record in zip(raw, records, strict=True)
            if (record is None or _parse_attempt(record).not_before_ms <= now_ms)
            and item[0] not in self._deferred
        ]

    # ----- processing

    def _process(self, raw: list[tuple[str, dict[str, str]]]) -> None:
        began = time.perf_counter()
        good: list[Entry] = []
        bad: list[tuple[str, dict[str, str], str]] = []
        for entry_id, fields in raw:
            try:
                entry = decode(entry_id, fields)
            except MalformedEntry:
                bad.append((entry_id, fields, ErrorCode.MALFORMED_JSON.value))
                continue
            result = validate_json_text(
                entry.text, capture_allowlist=self.settings.capture_allowlist
            )
            if not result.valid:  # The API validates first, so this should not happen (D13).
                bad.append((entry_id, fields, result.errors[0].code.value))
                continue
            good.append(entry)
        if good:
            self._store_batch(good)
        # Last: settling the good entries frees memory, which a dead-letter write needs.
        for entry_id, fields, reason in bad:
            self._dead_letter(entry_id, fields, reason, 0)
        self.metrics.batch_duration.observe(time.perf_counter() - began)

    def _store_batch(self, entries: list[Entry]) -> None:
        try:
            added = self._commit(entries)
        except Exception as error:
            kind = self._classified(error)
            if kind is Kind.OUTAGE:
                self._wait_out_outage(error)
                return  # The entries stay pending and are read again; no attempt is spent.
            # Isolate the failing entry (D14).
            for entry in entries:
                self._store_one(entry)
                if self._stop.is_set() and not self._postgres_answers():
                    return  # Do not wait for a time-out per entry; the rest stays pending.
            return
        self._acknowledge(entries, added)

    def _classified(self, error: Exception) -> Kind:
        kind = classify(error)
        self.metrics.database_failures.labels(kind=kind.value).inc()
        return kind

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
        kind = self._classified(error)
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
        try:
            self.redis.hset(self.keys.attempts, entry.entry_id, f"{count}|{not_before}")
        except redis.exceptions.ResponseError as refusal:
            # The attempt is not counted, so it is made again: more attempts, never fewer.
            self._defer(entry.entry_id, "attempt_not_recorded", refusal)
            return
        self.metrics.entries.labels(result="retried").inc()

    # ----- settling

    def _acknowledge(self, entries: Sequence[Entry], added: Sequence[bool]) -> None:
        # Counted before Redis is told: if that fails, the entries come back as duplicates, and
        # duplicates are not counted.
        now = self._clock()
        for entry, is_new in zip(entries, added, strict=True):
            if is_new:
                self.metrics.stored(json.loads(entry.text), now - entry.received_at.timestamp())
        ids = [entry.entry_id for entry in entries]
        persisted = sum(added)
        duplicates = len(added) - persisted
        counts = self._owed + Counter(persisted=persisted, duplicates_ignored=duplicates)
        try:
            self._settle(ids, counts)
            self._owed = Counter()
        except redis.exceptions.RedisError as error:
            if not refused_for_memory(error):
                raise
            # A full Redis refuses to count, and with it the whole transaction, but it lets
            # entries go. Without this it could never be drained. The counts follow later.
            self._settle(ids, Counter())
            self._owed = counts
            log.warning("counts_delayed", entries=len(ids))
        for entry_id in ids:
            self._deferred.pop(entry_id, None)
        self.metrics.entries.labels(result="persisted").inc(persisted)
        self.metrics.entries.labels(result="duplicate").inc(duplicates)

    def _settle(self, ids: Sequence[str], counts: Counter[str]) -> None:
        """Acknowledge, delete and count in one transaction."""
        with self.redis.pipeline(transaction=True) as pipe:
            pipe.xack(self.keys.events, GROUP, *ids)
            pipe.xdel(self.keys.events, *ids)
            pipe.hdel(self.keys.attempts, *ids)
            for name, count in counts.items():
                if count:
                    pipe.hincrby(self.keys.stats, name, count)
            pipe.execute()

    def _record_owed_counts(self) -> None:
        if not self._owed:
            return
        try:
            with self.redis.pipeline(transaction=True) as pipe:
                for name, count in self._owed.items():
                    pipe.hincrby(self.keys.stats, name, count)
                pipe.execute()
        except redis.exceptions.RedisError as error:
            if not refused_for_memory(error):
                raise
            return
        self._owed = Counter()

    def _defer(self, entry_id: str, event: str, error: Exception) -> None:
        """Leave an entry pending for a while, remembered here because Redis refused a write."""
        delay_ms = self.settings.retry_backoff_cap_ms
        self._deferred[entry_id] = int(self._clock() * 1000) + delay_ms
        self.metrics.failures.labels(**{"class": "transient"}).inc()
        log.warning(event, entry_id=entry_id, error_type=type(error).__name__)

    def _dead_letter(
        self, entry_id: str, fields: dict[str, str], reason: str, attempts: int
    ) -> None:
        """Move one entry to the dead-letter stream in one transaction (D13, D16).

        Content stays behind when its project may not capture now, although it could when the
        event was accepted (ADR-0020 B10).
        """
        original = fields.get("event", "")
        allowed = self.settings.capture_allowlist
        moved = {
            "reason_code": reason,
            "attempts": str(attempts),
            "failed_at": format_time(datetime.now(UTC)),
            "orig_entry_id": entry_id,
            "event_id": fields.get("event_id", ""),
            "event": _without_content(original, allowed=allowed, keep_invalid=True),
        }
        # A Redis transaction does not roll back: with a key of another type the XADD would fail
        # alone, and the entry would be acknowledged and deleted without a copy.
        if self.redis.type(self.keys.dead) not in ("stream", "none"):
            self._defer(entry_id, "dead_letter_refused", TypeError())
            return
        with self.redis.pipeline(transaction=True) as pipe:
            pipe.xadd(self.keys.dead, moved)  # type: ignore[arg-type]
            pipe.xack(self.keys.events, GROUP, entry_id)
            pipe.xdel(self.keys.events, entry_id)
            pipe.hincrby(self.keys.stats, "dead_lettered", 1)
            pipe.hdel(self.keys.attempts, entry_id)
            try:
                pipe.execute()
            except redis.exceptions.ResponseError as error:
                # Nothing was moved. The entry stays pending and must not stop the others.
                self._defer(entry_id, "dead_letter_refused", error)
                return
        self._strikes.pop(entry_id, None)
        self._deferred.pop(entry_id, None)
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
        """Stop reading and probe until PostgreSQL answers (D12). Counters stay unchanged.

        A stop request ends the wait: the entries stay pending for the next worker.
        """
        self.metrics.failures.labels(**{"class": "transient"}).inc()
        log.warning("postgres_unavailable", error_type=type(error).__name__)
        delay = 1.0
        cap = self.settings.outage_probe_interval_ms / 1000
        while not self._postgres_answers():
            if self._stop.wait(delay):
                return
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


def _without_content(
    event: str, *, keep_invalid: bool, allowed: frozenset[str] = frozenset()
) -> str:
    """The text of a dead letter without captured content; unchanged if it holds none.

    Citations stay: they are identifiers. Text that is not a valid event even without content
    could hold anything anywhere, so without ``keep_invalid`` it is removed as a whole.
    """
    try:
        value = json.loads(event)
    except ValueError, RecursionError:
        value = None
    if isinstance(value, dict) and isinstance(value.get("content"), dict):
        project = value.get("project_id")
        content = value["content"]
        if not (isinstance(project, str) and project in allowed) and content.keys() - {"citations"}:
            value["content"] = {k: v for k, v in content.items() if k == "citations"}
            event = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if keep_invalid or validate_json_text(event, capture_allowlist=frozenset()).valid:
        return event
    return ""


def _parse_attempt(record: str) -> _Attempt:
    count, _, not_before = record.partition("|")
    return _Attempt(int(count), int(not_before or 0))
