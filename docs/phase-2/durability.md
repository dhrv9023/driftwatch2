# Durability: what "queued" promises, and where it stops (Phase 2)

Decided in [ADR-0018](../ADR/0018-phase-2-ingestion-decisions.md) D8 to D10, D14, D16 and the D9 measurement addendum, under [ADR-0004](../ADR/0004-redis-aof-durability-and-no-trim-of-unprocessed.md). Evidence: `docs/evidence/phase-2/outputs/`.

## The path of one event

1. The API validates the event, then appends it to the Redis stream `driftwatch:v1:events` in one `MULTI`/`EXEC` with the `accepted` counter. It answers `202 queued` only after `EXEC` has returned.
2. The worker reads it through the consumer group `workers`, validates it again, inserts it into PostgreSQL and commits.
3. Only after the commit, one Redis transaction acknowledges it (`XACK`), deletes it from the stream (`XDEL`), counts it, and clears its attempt record.

Nothing is ever acknowledged before it is committed, and nothing is deleted from the stream unless it was acknowledged or moved to the dead-letter stream. No command trims a stream: there is no `MAXLEN`, `MINID` or `XTRIM` anywhere in the code (gate P2-10).

## Redis persistence

| Setting | Value | Why |
|---|---|---|
| `appendonly` | `yes` | ADR-0004: the stream must survive a restart |
| `appendfsync` | **`always`** | Chosen by the pre-registered D9 measurement (ADR-0018 addendum): it met p99 ≤ 500 ms and ≥ 200 events/s in all three repeats; it has the smallest loss window of the three candidates |
| `maxmemory` | `768mb` | Keeps Redis inside the 4 GB WSL limit with PostgreSQL beside it |
| `maxmemory-policy` | `noeviction` | Redis refuses a write rather than drop data; the API turns the refusal into `backpressure` 503 |
| Volume | named volume `redis-data` | Survives container restarts |

`CONFIG GET` output is captured by the integration test `test_redis_runs_with_the_planned_durability_settings`.

## The loss window, stated honestly

| Failure | What happens to events answered 202 | Basis |
|---|---|---|
| The worker crashes before the commit | Nothing lost: the entries stay pending and another worker reclaims them after `DRIFTWATCH_PENDING_IDLE_MS` (30 s) | Tested (kill-before-commit) |
| The worker crashes after the commit, before the acknowledgement | Nothing lost or doubled: redelivery hits the unique `event_id` and is counted as a duplicate | Tested (kill-after-commit) |
| Redis is restarted cleanly, or its process is killed | Nothing lost: with `always`, Redis fsyncs each write before it replies | Tested (scenario 4) |
| PostgreSQL is down | Nothing lost: events keep being accepted (readiness `degraded`), the backlog waits, no attempt is spent, it drains on return | Tested (P2-4, scenario 6) |
| The host or the WSL virtual machine crashes, or power is lost | With `always`, an acknowledged write has been fsynced by Redis. Whether the WSL2 virtual disk passes that fsync through to the physical disk is **UNVERIFIED**. If it does not, the last writes before the crash can be lost | Not testable here; documentation only |
| The AOF tail is lost or torn | The last entries are missing after restart; Redis loads the truncated file (`aof-load-truncated yes`, the default). The SDK's client-side counts show the gap | **Simulated** in scenario 4 by truncating the AOF; labelled a simulation, not a power-loss test |

With the earlier default `everysec`, a host crash could lose up to about one second of accepted events. The measurement showed that `always` costs nothing visible at this load, because the API's validation, not the disk, sets the pace. At much higher load the trade-off may change; the option `DRIFTWATCH_REDIS_FSYNC_WAIT=local` (wait for the fsync with `WAITAOF`) and the policy can then be revisited by a new measurement.

## Back-pressure

The API refuses new events with `backpressure` 503 (retryable, `Retry-After: 1`) when the stream holds 100,000 unacknowledged entries (`DRIFTWATCH_STREAM_MAX_ENTRIES`), and when Redis refuses a write for lack of memory. It never makes room by deleting entries. Acknowledged entries are deleted, so the stream length is the backlog.

**Added 2026-12-25 (Phase 3).** While its memory is above the limit, Redis also refuses the counters. The worker then settles entries without counting and adds the counts once Redis accepts them, so the stream can always be drained. Until then, and for good if the worker is killed in between, the reconciliation below shows fewer persisted events than there are rows. Details: [Phase 3 backlog evidence](../evidence/phase-3/backlog.md).

## Reconciliation

`uv run poe reconcile` prints the Redis counters, the stream and pending counts and the PostgreSQL row count, and checks:

    accepted == in_stream + persisted + duplicates_ignored + dead_lettered

**Added 2026-12-26 (Phase 4, ADR-0020 B9).** "Balanced" now also requires that the dead-letter stream holds as many entries as were counted. Nothing trims that stream, so a difference means that somebody deleted entries by hand.

The counters change in the same Redis transaction as the stream operation they count, so they balance at any moment, including during a PostgreSQL outage. If the AOF tail is lost, an entry and its `accepted` count are lost together, so the identity still balances. Only the client's own count shows that loss, which is why the SDK keeps counters.

## Known limits

- One stream, one consumer group. A Redis server is a single point of failure: there is no replica in Phase 2.
- A different payload under an `event_id` that is already stored is not detected; the first write wins.
- The rate limit's window is per wall-clock second, so a burst across a second boundary can briefly reach twice the limit.
