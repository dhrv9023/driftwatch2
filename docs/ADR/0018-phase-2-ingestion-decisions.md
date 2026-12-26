# ADR-0018: Phase 2 ingestion decisions

- **Status:** Accepted by the project owner, 2026-12-22 (the owner answered "all" to "Approve all, or list the numbers you want changed"; every decision stands as written). Written the same day as Proposed.
- **Date:** 2026-12-22
- **Source:** [docs/phase-2/PLAN.md](../phase-2/PLAN.md), which holds the full text, numbers and the proof plan. This ADR keeps the decision, the reason and the rejected alternative for each item (CLAUDE.md).
- **Relies on (accepted):** ADR-0004, 0008, 0009, 0011, 0015, 0017.
- **Overrides:** none. Where the roadmap and an accepted ADR differ, the ADR applies (PLAN section 2).
- **Affected phases:** 2 (primary), 4 (metrics are scraped), 11A (limits and loss window revisited).

## Context

Phase 2 builds the path `SDK -> API -> Redis Streams -> worker -> PostgreSQL`. Earlier ADRs fix the stack, at-least-once delivery, no trimming of unprocessed entries, the accept path depending on Redis only, and the retry rule for outages. They leave open the limits, the endpoint shape, authentication, the stream and database layouts, the retry numbers, the fsync policy and the test harness. The contract (version 1.0, released) and the error registry are not changed by this ADR.

## Decisions

| # | Decision (PROPOSED) | Reason | Rejected alternative |
|---|---|---|---|
| D1 | Add an SDK (gates P2-1, P2-14, P2-16). P2-17 stays open: it needs Ollama, which the owner deferred to Phase 3 | The gates require it; the prompt omitted it | Leave the SDK out (three gates unprovable) |
| D2 | New workspace members `packages/ingest`, `packages/python-sdk`, `apps/api`, `apps/worker`; `migrations/`, `docker-compose.yml`, `Dockerfile` | The SDK must hold no queue or database code; core stays small | Redis and SQL code in `packages/core` (it would reach the SDK) |
| D3 | `POST /v1/events` (one JSON event) and `POST /v1/events/batch` (NDJSON). 202 body says `queued`, never `processed`; no submitted value is echoed; partial acceptance; one Redis transaction per request | Each line uses the validator as the trust boundary, unchanged | JSON envelope (a second parser); all-or-nothing batches |
| D4 | Body 1 MiB, 50 events per batch, 256 KiB per event; enforced by a pure ASGI middleware before any parsing. Worst case computed: 174,512 bytes (raw) and 508,336 bytes (escaped) without content | Bounds every string at once, including unlimited content strings | Per-field string caps; a framework option |
| D5 | `Authorization: Bearer`; configuration holds SHA-256 hashes per project; `token` mode by default, `disabled` refused in production; a token is bound to one project | ADR-0009 item 4: configuration, no database lookup, no user management | Plaintext tokens; a database lookup; one shared token; JWT |
| D6 | Rate limit this phase: 500 events per second per project, fixed one-second window in Redis, before parsing | Roadmap B and gate P2-13 require it | In-process limiter (wrong with several processes); a Lua token bucket |
| D7 | Every rejection uses a registry code, status and surface; internal errors return 500 with ids only; no registry change | P1-6 | A new registry version |
| D8 | One events stream, one dead-letter stream, one consumer group; entry holds `event_id`, `received_at`, the validated text; 202 only after the `EXEC` reply | The worker re-validates exactly what was accepted | Stream per project; a re-serialised event |
| D9 | AOF, `appendfsync everysec` by default, chosen finally by a measurement procedure and criterion fixed before the run (`everysec`, `everysec` + `WAITAOF`, `always`); loss window stated as an expectation, power loss not tested | ADR-0004 items 2 and 8 | Claiming zero loss; RDB only |
| D10 | Back-pressure at 100,000 unacknowledged entries; Redis `maxmemory 768mb`, `noeviction`; 503 `backpressure`; never trim | ADR-0004 item 5 | Trimming |
| D11 | Synchronous worker, `worker-<random>` consumer names, `XAUTOCLAIM` after 30 s idle, batches of 100 | The two kill cases are one code path | Async worker |
| D12 | Message-specific failures count (5 attempts; 1, 2, 4, 8 s); transient infrastructure failures do not (probe every 5 s); a safeguard after three connection-type failures with a healthy probe; the classifier table in PLAN D12 | ADR-0015 | One counter; Redis's delivery count; retry forever |
| D13 | Dead-letter entry keeps the original ids and the validated text; reason is a registry code; a re-validation failure uses the validator's own code; never trimmed | Registry has only two dead-letter codes | New registry code for re-validation failures |
| D14 | `UNIQUE(event_id)`, `ON CONFLICT DO NOTHING`; commit, then one Redis transaction (`XACK`, `XDEL`, counters); a test-only seam after the commit; graceful shutdown finishes the batch | ADR-0004, P2-3 | Acknowledge before commit |
| D15 | Tables `projects`, `model_versions`, `prompt_versions`, `request_observations`, with the indexes listed in PLAN D15; first Alembic migration tested up and down on a clean database | Roadmap A, gate P2-12 | One table per event type |
| D16 | Reconciliation counters in Redis, changed with the acknowledgement; a command, not an endpoint | They keep working during a PostgreSQL outage | A PostgreSQL counters table |
| D17 | `/livez`; `/readyz` 200 ready, 200 degraded, 503 not ready; PostgreSQL probed in the background and cached | ADR-0017 D12, ADR-0009 item 4 | Probing PostgreSQL in the accept path |
| D18 | Metric names and label sets in PLAN D18; every label has a fixed finite set; a test asserts the maximum series | Roadmap principle 6 | Request-level labels |
| D19 | Logging rows: 64 top-level keys, 2,048 characters per string, exception hooks, uvicorn on the root pipeline, `print` forbidden by lint, `Exception` caught while formatting; two kill proofs | Closing audit M7 and the Phase 2 TBD rows | Wrapping `sys.stdout` |
| D20 | Nesting cap 32 (byte scan before parsing); error list capped at 20 in the API response; identifier character policy deferred to a later contract version | Contract versioning: a tighter rule is a major version | A server-only tighter rule |
| D21 | New settings as listed in PLAN D21; secrets are `SecretStr` with no default; unknown names still stop startup | ADR-0017 S3, S4 | Defaults for passwords |
| D22 | Compose with `redis`, `postgres`, `migrate`, `api`, `worker`; Redis and pgvector by digest; loopback ports; named volumes; no password in any file | ADR-0008, P2-8 | A Compose file with default passwords |
| D23 | Integration tests start Compose from a standard-library fixture; worker is a killable subprocess; a Linux-only CI job runs them | Windows runners cannot run Linux containers | Testcontainers |
| D24 | Declare `python-dotenv` 1.2.4 as a direct dependency of core | It is already used and locked | A replacement `.env` parser |
| D25 | SDK: typed events, retry on retryable codes only, counters, raises on failure, no buffer | Gate P2-14; the roadmap allows a buffer only if it shuts down safely | A buffering thread |
| D28 | WSL memory cap 4 GB, already applied | Recorded in docs/evidence/phase-2/environment.md | Not setting a cap |

## Consequences

- The API returns 202 for a partly rejected batch. Clients must read `results`.
- A contract-valid event larger than 256 KiB is refused. This is a server limit and is documented as one.
- The first `appendfsync` choice may change after the measurement; the change is recorded before dependent results.
- Reconciliation depends on Redis counters; a Redis crash within the loss window loses events and their counts together, so the client-side counts of the SDK are the second record.

## Owner answer

2026-12-22: the owner approved all decisions D1 to D28 as written, including the two gaps of PLAN section 1.1 (SDK added; P2-17 stays open) and the dependency table of PLAN section 7. No decision was changed. Two items the plan left open were settled by the builder and are reported to the owner: the review-only rows M6, M8 and M10 of the TBD register move to Phase 11A because they are not on the ingestion path; the fsync policy value stays `everysec` until the pre-registered measurement of D9 is run.

## Addendum 2026-12-22: D9 measurement result (recorded before any dependent result)

The pre-registered measurement of D9 was run on the home laptop on 2026-12-22, through the API accept path, exactly as written in PLAN D9 (4 clients, batches of 50 events of 1,017 bytes, 2,000 warm-up events, then 3 repeats of 20,000 events per policy; a fresh Compose stack per policy; the rate limit raised for the run only). Script: `scripts/measure_fsync.py`. Output: `docs/evidence/phase-2/outputs/fsync-measurement.json`. Evidence kind: fixture.

| Policy | Repeat 1: events/s, p99 ms | Repeat 2 | Repeat 3 | Meets the criterion in all repeats |
|---|---|---|---|---|
| A `everysec` | 538.3, 534.6 | 1,237.2, 485.0 | 541.3, 472.7 | no (repeat 1 p99 above 500 ms) |
| B `everysec` + `WAITAOF 1 0` | 197.7, 1,086.1 | 198.2, 1,110.1 | 197.7, 1,216.5 | no |
| C `always` | 1,603.7, 204.3 | 1,654.1, 181.5 | 1,700.4, 162.3 | **yes** |

**Result: `appendfsync always`** (policy C, the smallest loss window, meets p99 ≤ 500 ms and ≥ 200 events/s in all three repeats). It is the Compose default from this addendum on (`DW_REDIS_APPENDFSYNC`, default `always`).

Reading the numbers honestly:
- At this load the API process (parsing and validation in one Python process), not the disk, sets the pace, so the fsync cost of `always` does not show. A was measured first, on a machine that had just built the image; its slower repeats may include that. The criterion was applied as written and was not re-run.
- B is slow because `WAITAOF` under `everysec` waits for the next once-a-second fsync (verified on 8.12.2: about 1 s per call; `docs/evidence/phase-2/outputs/redis-commands-8.12.2.txt`). Its option stays in the code, off by default.
- What `always` gives (STATED from Redis documentation, not testable here): Redis writes and fsyncs the AOF before it answers, so an event answered 202 survives a Redis kill, a clean restart and, as far as the disk honours fsync, a host crash. Under WSL2 the AOF is on a virtual disk; whether the host flushes it on fsync is **UNVERIFIED**. Power loss is not tested (D9); the AOF-tail simulation of scenario 4 remains the honest failure case.

Builder's implementation detail, reported: to measure policy B through the API, a setting `DRIFTWATCH_REDIS_FSYNC_WAIT` (`off` default, or `local`) was added; with `local` the transaction and `WAITAOF` go as one non-transactional pipeline on one connection, because `WAITAOF` covers only its own connection's writes. It is not in the D21 list; it is within the D9 candidate the owner approved.

## Addendum 2026-12-23: Redis client retries (builder's implementation detail, reported)

Proof scenario 05 found that with Redis stopped the API did not answer within 10 s, though D17 and P2-7 require a fast, retryable refusal. Cause: redis-py 8.2.1 retries each command 10 times with jittered backoff by default, on top of the 1 s connect timeout. Both Redis clients (`driftwatch_ingest/connections.py`) now make **one immediate retry with no backoff**. The one retry covers a pooled connection left stale by a Redis restart. Measured afterwards: 503 `queue_unavailable` in 2.04 s (`docs/evidence/phase-2/outputs/scenarios.json`, `05_redis_unavailable`).
- Reason: retrying is the job of one layer, the SDK for clients (D25) and the worker's own backoff (D12); a hidden second layer multiplies waits and holds requests open.
- Rejected: the library default (requests held about 20 s); zero retries (every first request after a Redis restart would fail on a stale connection); a per-request `asyncio.wait_for` around the accept (cancels a write whose outcome is then unknown).
- No decision of this ADR changes. The owner may reject this detail at the audit.

## Addendum 2026-12-23: D10 for the memory-cap path (found by the Phase 2 closing audit; fixed)

D10, `docs/phase-2/durability.md` and `docs/phase-2/api.md` say that a Redis out-of-memory refusal (`maxmemory 768mb`, `noeviction`) is returned as 503 `backpressure`. **That was false until the fix of 2026-12-23.**

- **Before:** `RedisAcceptQueue.enqueue` tested `"OOM" in str(error)`. redis-py removes the `OOM` code from the message when it builds `redis.exceptions.OutOfMemoryError`, so the test never matched and `QueueFull` was never raised. The API answered 500 `{"error":"internal"}`. The auditor filled the 768 MB cap with events of about 135 KB (valid for any project, because citations are identifiers): 4,900 events were queued, then 1,278 requests received 500. The cap is reached long before the 100,000-entry guard for such events. No event was lost and nothing was acknowledged falsely; the worker drained afterwards. The unit test could not fail, because its fake queue raised `QueueFull` itself.
- **After:** the class `OutOfMemoryError` is caught and raised as `QueueFull`, so the answer is 503 `backpressure` with `Retry-After: 1`, nothing is queued, trimmed or logged beyond the exception type. A text test (`startswith("OOM ")`) stays only for a plain `ResponseError` that still carries the code, for example from a proxy or another client version.
- **Tests:** the real redis-py class through `RedisAcceptQueue` and through the API (unit), and an integration test with a lowered `maxmemory` (500 never returned, depth unchanged by refusals, accepts resume after the drain). Evidence: `docs/evidence/phase-2/step-F2.md`.
- No decision, limit or default changes. Other Redis error classes that reach the accept path unmapped are listed in step-F2.md and in the backlog; the owner decides.

## Addendum 2026-12-23: the validator's CPU was not bounded by the size limits (found by the Phase 2 closing audit; fixed)

D4 and D20 bound the size of what the API reads, and D20 says that the validator's cost is bounded by the per-event byte limit. **For the nesting-depth scan that was false until the fix of 2026-12-23.** `_too_deep` removed string literals with the regular expression `"(?:[^"\\]|\\.)*"`, which rescans from every quote of an unterminated string. Measured in process on the audit machine: a body of `{"a": "` followed by repeated `\"` took 0.06 s at 4 KB, 0.97 s at 16 KB, 3.99 s at 32 KB and 15.7 s at 64 KB; through the live API a 32 KB body took 3.1 s and `/livez` stalled for 3.06 s, because validation runs on the event loop. A body at the per-event limit (256 KiB) would have taken minutes. It needed a valid project token.

- **After:** `_too_deep` makes one pass over the text, with the same answers (exhaustive differential test over all texts of up to 8 characters from a 5-character alphabet, and 4,000 random texts, against the old expression kept in the test only). A 256 KiB hostile input takes about 0.02 s; through the live API the same body is answered in 0.03 s and `/livez` stays under 0.05 s (step-F2.md).
- The other regular expressions on the accept and validation path were examined and none is super-linear (step-F2.md). The nesting cap, its registry code (`malformed_json`) and the public functions are unchanged; no contract file changed.

## Addendum 2026-12-26: a dead-letter entry could be lost (Phase 2 defect; fixed in Phase 3)

- **Defect.** If the dead-letter key in DriftWatch's private Redis held a value of another type, the worker's transaction failed to write the dead-letter copy but still acknowledged and deleted the entry, because a Redis transaction does not roll back. The Phase 3 closing audit reproduced it with the worker of `phase-2-complete`: an accepted event was deleted without a copy, while the counters still balanced.
- **Precondition.** DriftWatch never creates such a key. It needs somebody with the Redis password to write it.
- **Fix, in Phase 3 (`adf221f`).** The worker checks the key's type first and keeps the entry pending. The audit confirmed that the event is moved to the dead letters once the foreign key is gone. Test: `test_a_refused_dead_letter_write_stops_nothing`.
- **Classification.** A Phase 2 defect fixed in Phase 3, not an open S1 (owner, 2026-12-26). No decision of this ADR changes. Evidence: [backlog.md](../evidence/phase-3/backlog.md), defect 2; the audit report is not in the repository.
