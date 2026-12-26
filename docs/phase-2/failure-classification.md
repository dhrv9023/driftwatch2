# Failure classification and retry policy (Phase 2)

Decided in [ADR-0018](../ADR/0018-phase-2-ingestion-decisions.md) D12 and D13, under [ADR-0015](../ADR/0015-postgresql-outage-does-not-consume-retry-budget.md). Code: `packages/ingest/src/driftwatch_ingest/classify.py`; tests: `tests/unit/test_classify.py` (real driver exception classes) and `tests/integration/test_worker_stack.py` (live failures).

## The rule

When the worker cannot store an event, it asks one question: is the failure caused by the message, or by the infrastructure? Only a failure caused by the message spends the event's retry budget. An outage never does, so an outage, however long, cannot push a healthy event into the dead-letter stream.

## Classes

| Failure | Class in code | Effect |
|---|---|---|
| Connection refused, reset or timed out; `psycopg.OperationalError` or `InterfaceError` with no SQLSTATE; SQLSTATE class 08; 57P01 `AdminShutdown`, 57P02 `CrashShutdown`, 57P03 `CannotConnectNow`; a SQLAlchemy pool timeout or invalidated connection | `OUTAGE` | The worker stops reading, keeps its entries pending, probes PostgreSQL (backoff from 1 s, capped at `DRIFTWATCH_OUTAGE_PROBE_INTERVAL_MS`, default 5 s) and resumes when the probe succeeds. Attempt counter unchanged. |
| Redis connection error or timeout on read or acknowledgement | `OUTAGE` | The worker backs off and retries; the entry stays in the consumer group. |
| 40001 `SerializationFailure`, 40P01 `DeadlockDetected` | `CONFLICT` | Retried after a short pause. Attempt counter unchanged. |
| `UniqueViolation` on `uq_request_observations_event_id` | `DUPLICATE` | Success: acknowledged and counted in `duplicates_ignored`. (The insert uses `ON CONFLICT DO NOTHING`, so this path is a safety net.) |
| Re-validation failure (`validate_json_text` returns errors) | none: handled before storage | Dead-lettered at once with the validator's registry code (for example `missing_field`). |
| An unreadable stream entry (wrong fields) | none: handled before storage | Dead-lettered at once with `malformed_json`. |
| Any other `IntegrityError`, `DataError` or `ProgrammingError` (including a unique violation on another constraint) | `CONSTRAINT` | Spends one attempt; after the budget, dead-lettered with `persistence_constraint_violation`. |
| Any other exception | `OTHER` | Spends one attempt; after the budget, dead-lettered with `retries_exhausted`. |

## Numbers

| Setting | Default | Meaning |
|---|---|---|
| `DRIFTWATCH_WORKER_MAX_ATTEMPTS` | 5 | Message-specific failures before the dead-letter stream |
| `DRIFTWATCH_RETRY_BACKOFF_BASE_MS` | 1000 | Delay before the next try, doubled each time: 1 s, 2 s, 4 s, 8 s |
| `DRIFTWATCH_RETRY_BACKOFF_CAP_MS` | 30000 | Upper bound of that delay |
| `DRIFTWATCH_OUTAGE_PROBE_INTERVAL_MS` | 5000 | Upper bound of the outage probe interval |
| `DRIFTWATCH_PENDING_IDLE_MS` | 30000 | Idle time after which another worker reclaims an entry (`XAUTOCLAIM`) |

The attempt count and the next allowed time (`not_before`) are kept in the Redis hash `driftwatch:v1:attempts`, not in Redis's own delivery count, which also grows on outages and restarts (ADR-0015 item 5). An entry that is not yet due stays pending and is skipped.

## Safeguard

A message could break the database connection every time it is stored, and so look like an outage forever. If PostgreSQL answers the probe right after such a failure, and the same entry fails with a connection-type error three times in a row, the next failure counts against its budget (`CONNECTION_STRIKES` in the worker).

## Dead-letter entries

Stream `driftwatch:v1:events:dead`, never trimmed. Fields: `reason_code` (a registry code), `attempts`, `failed_at`, `orig_entry_id`, `event_id`, `event` (the validated text). The move is one Redis transaction: `XADD` to the dead-letter stream, then `XACK`, `XDEL`, `HINCRBY dead_lettered` and `HDEL attempts` on the events side. Logs carry the ids and the code only, never the event.

**Added 2026-12-26 (Phase 4, ADR-0020 B10).** Captured content does not stay here longer than in PostgreSQL. An entry of a project that may not capture is moved without content. After `DRIFTWATCH_CONTENT_RETENTION_DAYS`, counted from the move, the worker replaces an entry by a copy without content, in one transaction; the copy has a new entry id and the same fields. Citations stay. If the text is not a valid event even without content, the whole text is removed. The number of entries never changes.

## Known limits

- A different payload sent under an `event_id` that is already stored is not detected: the first write wins (D14).
- An event that passes the contract but that PostgreSQL cannot store (found in Stage C: a NUL character in an attribute value, which `jsonb` refuses) is accepted with 202 and later dead-lettered with `persistence_constraint_violation`. Refusing it at the API would change the contract, so it is a backlog row, not a Phase 2 change.
