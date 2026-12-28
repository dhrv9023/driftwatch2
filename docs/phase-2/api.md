# Ingestion API (Phase 2)

Decided in [ADR-0018](../ADR/0018-phase-2-ingestion-decisions.md) D3 to D7 and D17. The event format is contract 1.0 or 1.1 ([CONTRACT.md](../CONTRACT.md)); error codes are the registry v2 (Phase 5; Phase 2 used 1.0 and v1). Code: `apps/api/src/driftwatch_api/`.

## Endpoints

| Method and path | Body | Purpose |
|---|---|---|
| `POST /v1/events` | one JSON event | submit one event |
| `POST /v1/events/batch` | NDJSON: one JSON event per line, at most 50 lines | submit a batch |
| `GET /livez` | none | 200 while the process runs |
| `GET /readyz` | none | readiness: see below |

Every `/v1/` request needs `Authorization: Bearer <project token>`. The service stores only the SHA-256 of each token (`DRIFTWATCH_PROJECT_TOKEN_HASHES`); `uv run poe new-token <project_id>` makes a token and its hash. A token belongs to one project: an event for another project is rejected with `unauthorized` at `/project_id`.

## What "queued" means

`202` with `"state": "queued"` means the event was appended to the Redis stream in one transaction, and Redis replied, before the response was sent. It does **not** mean the event is in PostgreSQL: that happens later, in the worker. How durable a queued event is depends on the Redis fsync policy: see [durability.md](durability.md). The API never says "processed" or "persisted".

## Response body

```json
{"api_version": "1", "state": "queued", "accepted": 1, "rejected": 1,
 "results": [{"index": 0, "state": "queued"},
             {"index": 1, "state": "rejected",
              "errors": [{"code": "invalid_value", "path": "/status", "keyword": "enum"}]}]}
```

- `results` has one item per submitted event, in order. An error is a registry code, a JSON Pointer path and the schema keyword. A submitted value, an unknown field's name and the `event_id` are never echoed.
- More than 20 errors for one event are cut to 20, with `"truncated": true` and `"total_errors"`.
- Status: `202` if at least one event was queued; otherwise the registry status of the first event's first error (400 or 422).
- A failure of the whole request (authentication, a limit, the queue) has no `results`, one item in `errors`, and the registry status.
- An empty body is `malformed_json` (400). In a batch, a blank line is one event rejected with `malformed_json`; a single trailing newline is allowed.
- The same `event_id` twice in a batch: both are queued; the worker stores one row.
- Every response carries `X-Correlation-Id`, the id that the request's log lines carry.

## Order of checks and limits

Authenticate, then body size, then batch size, then rate limit, then back-pressure, then each event's size, then parse and validate, then the project match, then one queue write for the events that passed.

| Limit | Default | Setting | Code and status |
|---|---|---|---|
| Request body | 1,048,576 bytes | `DRIFTWATCH_MAX_BODY_BYTES` | `payload_too_large` 413, checked before the body is read |
| Events per batch | 50 | `DRIFTWATCH_MAX_BATCH_EVENTS` | `batch_too_large` 413, counted before parsing |
| One event | 262,144 bytes | `DRIFTWATCH_MAX_EVENT_BYTES` | `payload_too_large` 413 (per event in a batch) |
| Events per second per project | 500 (fixed 1 s window in Redis) | `DRIFTWATCH_RATE_LIMIT_EVENTS_PER_SECOND` | `rate_limited` 429, `Retry-After: 1` |
| Unacknowledged entries | 100,000 | `DRIFTWATCH_STREAM_MAX_ENTRIES` | `backpressure` 503, `Retry-After: 1` |
| Redis out of memory (`maxmemory 768mb`, `noeviction`) | | | `backpressure` 503 |
| Redis unreachable | | | `queue_unavailable` 503, `Retry-After: 1` |

`rate_limited`, `queue_unavailable` and `backpressure` are retryable (the registry says so); a client should retry them with backoff. The SDK does. Nothing is accepted when a whole-request error is returned.

With Redis unreachable the API answers within about 2 s (measured 2.04 s, proof scenario 05): the Redis client makes one immediate retry, for a pooled connection left stale by a restart, and no more (1 s connect timeout, no backoff). The redis-py default of 10 retries with backoff made the same request wait more than 10 s; retrying belongs to the client.

## Readiness

| State | Status | When |
|---|---|---|
| `ready` | 200 | Redis and PostgreSQL answer |
| `degraded` | 200 | Redis answers, PostgreSQL does not: events are still accepted |
| `not_ready` | 503 | Redis does not answer: nothing can be accepted |

PostgreSQL is probed in the background every 2 s with a 500 ms timeout, and the answer is cached, so a slow database never slows an accept. Redis is probed on each `/readyz` request with a 500 ms timeout. The body names the state and each dependency as `up` or `unavailable`, nothing more.

## SDK

`packages/python-sdk` (`driftwatch_sdk`): `build_event(...)` checks an event against the contract locally; `Client.send` and `Client.send_batch` deliver it. The client retries only the retryable codes and network errors, honours `Retry-After`, keeps counters (`attempted`, `accepted`, `rejected`, `retried`, `failed`), keeps no buffer, and raises `DeliveryError` when delivery fails, so nothing is dropped silently. A rejected event is a result, not an exception. Example: `examples/send_one_event.py`.
