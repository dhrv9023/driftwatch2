# Phase 2 plan: durable ingestion

- **Status:** PROPOSED. Written 2026-12-22 on branch `phase-2/ingestion` (from `main` at `f79d549`). Nothing in this plan is built, installed or decided until the project owner answers. The decisions are also listed in [ADR-0018](../ADR/0018-phase-2-ingestion-decisions.md) (Proposed).
- **Authority:** CLAUDE.md, then accepted ADR-0001 to ADR-0017 (with addenda), then docs/PHASE_GATES.md (Phase 2), then docs/ROADMAP.md (Phase 2). Where the prompt for this phase and an accepted ADR disagree, the ADR wins; section 2 lists every such case.
- **Evidence kind for everything in this phase:** `fixture` (no model runs). Environment and measurement outputs are labelled `home`, `fixture`.
- **Labels:** `VERIFIED` = checked by a command in this session. `STATED` = taken from a document. `UNVERIFIED` = not checked; the plan says when it will be.

## 1. Scope

Build `SDK -> FastAPI -> Redis Streams -> worker -> PostgreSQL`, with back-pressure, dead-lettering, reconciliation, health and readiness, bounded-label metrics, and a runnable proof. Accepted means "appended to the stream", never "processed" (ARCHITECTURE section 4).

**Do not build:** LLM judge, release gate, UI, classical ML (PHASE_GATES), and no model, Ollama, evaluation, detector, alert model, cloud, Kubernetes or extra service beyond Redis and PostgreSQL.

### 1.1 Gaps between the prompt and the gates (owner decision needed)

| # | Gap | Recommendation |
|---|---|---|
| G1 | Gates P2-1, P2-14 and P2-16 and roadmap workstream E require a **Python SDK** and a usage example. The prompt's stages do not list them. | Add a small SDK to Stage B (D25). If the owner removes it, P2-1, P2-14 and P2-16 stay open. |
| G2 | Gate P2-17 needs the core profile measured **with `qwen2.5:3b` loaded**. Ollama was deferred to Phase 3 by the owner on 2026-12-22 (Stage 5 of the machine repair). | P2-17 stays **open** and is not built in this phase. It needs a separate approval to install Ollama. The WSL memory cap row of the TBD register is settled now (D28). |
| G3 | The prompt asks for "reconciliation counters" in the schema. ARCHITECTURE puts the counts in Redis and PostgreSQL. | Counters live in Redis, updated in the same transaction as the acknowledgement (D16). |

## 2. Where the prompt, the roadmap and accepted ADRs differ

| Topic | Source A | Source B | Resolution |
|---|---|---|---|
| Stream trimming | Roadmap Phase 2 C: "Define bounded retention/trim behavior" | ADR-0004 item 4: never trim unprocessed entries | ADR-0004 wins. Only acknowledged entries are deleted, by `XDEL` in the same transaction as the acknowledgement. No `MAXLEN`, `MINID` or `XTRIM`. |
| One retry counter | Roadmap D: retry count and backoff | ADR-0015: infrastructure failures do not count | ADR-0015 wins (D12). |
| Citations | Roadmap 3.1 lists citations as content | ADR-0017 A3: citations are identifiers, not content | ADR-0017 wins; the validator already follows it. |
| Dead-letter codes | Prompt: reasons are registry codes `persistence_constraint_violation`, `retries_exhausted` | Registry has only those two `dead_letter` codes; a worker re-validation failure has no dead-letter code | D13: record the validator's own registry code for that case (option A); a new registry version is the rejected alternative. |
| Ingest depends on PostgreSQL | none | ADR-0009 item 4: accept path depends on Redis only | The accept path never calls PostgreSQL. Only readiness probes it, from a background task (D17). |

## 3. Gates and the proof that demonstrates each

`I` = integration test (Linux CI job, and on the home machine); `U` = unit or contract test (both systems); `P` = proof output under docs/evidence/phase-2/outputs/. Gate text is copied verbatim from docs/PHASE_GATES.md in section 9 of this plan (so that it does not drift) and checked against the gate file by a test.

| Gate | Demonstrated by |
|---|---|
| P2-1 | I `test_sdk_one_event_end_to_end`: one SDK call; one row in `request_observations`; P scenario 1 |
| P2-2 | I `test_redelivery_is_idempotent`: same `event_id` sent 25 times and force-redelivered with `XCLAIM`; one row; the repeat count is recorded; P scenario 2 |
| P2-3 | I `test_worker_killed_before_commit` and `test_worker_killed_after_commit_before_ack`: hard kill of a worker subprocess; both recovered; P scenario 3 |
| P2-4 (a)-(c) | I outage tests: PostgreSQL stopped for 60 s (the retry budget would be spent after about 15 s of backoff); every event persisted once; zero dead-lettered; attempt counters unchanged; backlog drains; reconciliation balances; a poison event sent before and during the outage is dead-lettered with a registry code; P scenarios 6 and 8 |
| P2-4 (d) | U classification table over real `psycopg` exception classes; I the same table with errors produced live by a real PostgreSQL and a closed port; document `docs/phase-2/failure-classification.md` |
| P2-5 | I `test_pending_entry_recovery`: worker A killed holding entries; worker B claims them with `XAUTOCLAIM`; one row each |
| P2-6 | U contract tests over the API: code, HTTP status and surface equal the registry; the response never says "processed"; kill proofs |
| P2-7 | I and U, one test per listed case: Redis unavailable; PostgreSQL unavailable; worker killed before commit; killed after commit; duplicate delivery; malformed event (rejected at the API, and a poison message at the worker); oversized batch; exhausted retries. Table in the completion report |
| P2-8 | `docker compose up --wait` log on the home machine, and the Linux CI integration job (it starts the full stack, including the API and worker images) |
| P2-9 | P `CONFIG GET appendonly appendfsync` output; `docs/phase-2/durability.md` states the policy and the loss window |
| P2-10 | I `test_unprocessed_entries_are_never_trimmed`: consumers stopped; guard exceeded; entry count unchanged; API pushes back; kill proof |
| P2-11 | I Redis restart under load, clean and kill variants; reconciliation table in the output (P scenario 4) |
| P2-12 | I `test_migration_up_down_on_clean_database`; unique `event_id`; the index list is asserted from `pg_indexes` |
| P2-13 | U and I limit tests (body, batch, event, rate); `received_at` is assigned by the server (an event that contains it is rejected as `unknown_field`, and a stored value falls between the request's start and end times); columns are `timestamptz`, values UTC |
| P2-14 | U SDK tests: failures raised and counted; back-pressure and `queue_unavailable` retried then surfaced; no buffer exists (D25) |
| P2-15 | A CI run in which no step needs a paid service or a secret |
| P2-16 | `examples/send_one_event.py`, run by an integration test against the stack |
| P2-17 | **Open.** Not built (G2) |

## 4. Package and file layout

The repository is a uv workspace with one package (ADR-0017 D13). ROADMAP 2.3 proposes `apps/api`, `apps/worker`, `packages/python-sdk`, `migrations/` and `infra/`; ARCHITECTURE does not fix a layout. **D2 (proposed):** add four workspace members and keep each small.

```text
packages/core/            existing: events, errors, validation, settings, log_config
packages/ingest/          NEW driftwatch-ingest: stream codec and names, queue adapter (Redis),
                          store (SQLAlchemy Core tables, repository), failure classifier,
                          reconciliation, metric definitions. No HTTP.
packages/python-sdk/      NEW driftwatch-sdk: typed event creation, client, retry policy, counters.
                          Depends on core and httpx only. No Redis, no database.
apps/api/                 NEW driftwatch-api: FastAPI app, body-size middleware, auth, rate limit,
                          accept endpoints, liveness, readiness, /metrics.
apps/worker/              NEW driftwatch-worker: consumer-group loop, retry, claim, dead-letter.
migrations/               Alembic environment and versions; alembic.ini at the root.
docker-compose.yml        redis, postgres, migrate, api, worker (D22).
Dockerfile                one image, two commands (api, worker).
examples/send_one_event.py
tests/unit, tests/contract (existing), tests/integration (NEW)
docs/phase-2/             this plan, failure-classification.md, durability.md, api.md
```

**Rejected:** putting Redis and SQLAlchemy code in `packages/core` (the SDK must not contain queue or database logic, ARCHITECTURE section 1, and core is a dependency of the SDK); one package for everything (the SDK would then depend on Redis and psycopg).

## 5. Decisions

Each decision is PROPOSED. "Rejected" names the alternative and the reason (CLAUDE.md). All numbers are proposals for the owner to accept or change; none has been measured except where stated.

### D1. Scope and gaps (section 1.1)
Recommendation: accept G1 to G3 as written. Rejected: build the SDK later (leaves three gates open and the first end-to-end gate P2-1 unprovable).

### D2. Layout (section 4)
As above. Recorded in ADR-0018.

### D3. Endpoint shape and response body
- `POST /v1/events`: body is one JSON event (`application/json`).
- `POST /v1/events/batch`: body is NDJSON (`application/x-ndjson`), one event per line, at most the batch limit.
- Each line goes through `validate_json_text` alone, so duplicate-key, encoding, NaN and capture checks of the trust boundary apply per event with no second parser.
- **202 body (batch):** `{"api_version":"1","state":"queued","accepted":N,"rejected":M,"results":[{"index":0,"state":"queued"},{"index":1,"state":"rejected","errors":[{"code":"invalid_value","path":"/status","keyword":"enum"}]}]}`. The body never contains a submitted value or the name of an unknown field, and it does not echo `event_id`; the client matches by `index`.
- "Queued" means appended to the stream. It must not claim processed, persisted or stored. The words "processed" and "persisted" never appear in a success body; a test asserts it.
- An error object holds only `code`, `path` and `keyword`, as the registry documents. At most 20 errors are listed per event, with `"truncated": true` and `"total_errors"` when more exist (D20).
- **Status rule:** 202 when at least one event was queued, even if others were rejected; the registry status of the first error when none was queued (422 for validation codes, 400 `malformed_json`); a whole-request failure (`unauthorized` 401, `payload_too_large` 413, `batch_too_large` 413, `rate_limited` 429, `queue_unavailable` 503, `backpressure` 503) returns its registry status with one error and `accepted: 0`.
- Partial acceptance is allowed (the roadmap asks for "accepted/rejected counts"). The queue write for the valid lines of one request is one Redis transaction (D8): all valid lines are queued or none is.
- **Rejected:** a JSON envelope `{"events":[...]}` (it needs a second parser at the trust boundary that must copy the validator's duplicate-key and number rules, and one bad event cannot be reported without echoing positions inside a parsed tree); all-or-nothing batches (one poisoned event would block 49 healthy ones and the client could not tell which).
- Empty body, or a batch with zero events: `malformed_json` (400). A blank line inside the batch is a `malformed_json` result for that index; one trailing newline is allowed.
- **Same `event_id` twice in one batch:** both lines are queued; the database keeps one row and the duplicate is counted (D14). **Rejected:** rejecting the second line (no registry code fits; `invalid_value` would change that code's meaning).

### D4. Size limits, and how they are enforced

| Limit | Proposed value | Setting | Code when exceeded |
|---|---|---|---|
| Request body | 1 MiB (1,048,576 bytes) | `DRIFTWATCH_MAX_BODY_BYTES` | `payload_too_large` 413 |
| Events per batch | 50 | `DRIFTWATCH_MAX_BATCH_EVENTS` | `batch_too_large` 413 |
| One event (raw UTF-8 JSON text of one line) | 256 KiB (262,144 bytes) | `DRIFTWATCH_MAX_EVENT_BYTES` | `payload_too_large`: whole request for `/v1/events`; the one line's result for a batch |

**Worst case, computed (VERIFIED 2026-12-22 by building the events and running the real validator on them):**

- The contract bounds an event without content to 174,512 bytes of raw UTF-8 (4-byte letters in every free string) and 508,336 bytes when the same event is written with `\uXXXX` escapes. Both events validate.
- The schema sets no limit on content strings, so only the body limit bounds them. A minimal valid event is 250 bytes; a typical event with usage, versions, 8 attributes and 5 citations is 974 bytes (VERIFIED).
- 256 KiB is therefore **below** the contract's theoretical ceiling for an escaped event (508,336 bytes). Such an event is rejected as too large. CONTRACT.md says a server may apply lower limits and that a later phase may set lower runtime limits; no real producer builds that event. The limit is recorded as a server limit, not a contract rule.
- Fifty events at 256 KiB would be 12.5 MiB, which is more than the body limit: the **body limit is the binding one** for large batches. Content-bearing events (allowlisted projects) of a few KiB fit easily.

**Enforcement before parsing.** A pure ASGI middleware (not a framework body parser) rejects when `Content-Length` is over the limit, without reading the body. Without a length (chunked), it counts bytes as they arrive and stops at limit + 1. Only then are lines split. The line count is taken from the bytes before any JSON is parsed. The order is: authenticate (headers), body size, batch size, rate limit, back-pressure, per-line size, parse and validate, project match, queue write (D5, D6, D10).

**Rejected:** per-field string caps (more settings and a new rule the contract does not state; the per-event byte limit bounds every string at once); a framework body-size option (not evaluated; a small middleware is simple to test with every edge case in the prompt).

### D5. Authentication and project identification (`unauthorized`)
- ARCHITECTURE and ADR-0009 item 4 say: a local project token, from configuration, no database lookup, no user management.
- **Proposed:** `Authorization: Bearer <token>`. Configuration holds, per project, the SHA-256 hash of the token (`DRIFTWATCH_PROJECT_TOKEN_HASHES`, a JSON object `{"project-id": "<64 hex>"}`); the plaintext token is never in configuration, logs, metrics or errors. The server hashes the presented token and compares with `hmac.compare_digest`.
- Mode `DRIFTWATCH_AUTH_MODE` is `token` (default) or `disabled`. `disabled` is the "clearly documented local-only development mode" of the roadmap; it is refused when `DRIFTWATCH_ENVIRONMENT` is `production`. With `token` and an empty table every request is `unauthorized` (fail closed).
- A token belongs to one project. An event whose `project_id` differs is rejected with `unauthorized` at `/project_id` (the token is not valid for that project).
- Headers are never logged. The existing redaction would hide a key named `authorization`, but the API does not log headers at all.
- Tokens are random 256-bit values made by a helper (`uv run poe new-token`) that prints the token and its hash once and writes nothing to a file; no salt is needed for a random token (it is not a password).
- **Rejected:** plaintext tokens in the environment (visible through `docker inspect`); a database lookup (breaks ADR-0009 item 4); a global shared token (cannot bind a project); JWT or OAuth (user management, out of scope).

### D6. Rate limiting (`rate_limited`)
- Needed this phase: roadmap Phase 2 B ("Apply rate and batch-size limits") and gate P2-13 name it. **Not deferred.**
- **Proposed:** a fixed one-second window per authenticated project in Redis (`INCRBY` by the number of lines, `EXPIRE` 2 s); default 500 events per second per project (`DRIFTWATCH_RATE_LIMIT_EVENTS_PER_SECOND`); over the limit returns 429 `rate_limited` with `Retry-After`. It runs before parsing, using the line count. In `disabled` mode one shared key is used.
- It is a soft limit: two concurrent requests can overshoot by one request. Documented.
- **Rejected:** an in-process limiter (wrong with more than one API process); a token bucket in a Lua script (more to test for no gain at this scale).

### D7. Error mapping
Every rejection uses a registry code with its registry HTTP status and surface. Internal failures that have no registry code return 500 `{"error":"internal"}`, log only ids and the exception type, and are counted. No code is renamed or reused. Registry edits: none proposed.

### D8. Stream layout and entry encoding
- One events stream `driftwatch:v1:events`, one dead-letter stream `driftwatch:v1:events:dead`, one consumer group `workers`, a statistics hash `driftwatch:v1:stats`, an attempts hash `driftwatch:v1:attempts`. Prefix from `DRIFTWATCH_STREAM_PREFIX`.
- Entry fields: `v` (entry format, `1`), `event_id` (validated UUID text), `received_at` (server UTC, microseconds), `event` (the original validated JSON text, unmodified).
- One `MULTI/EXEC` per request: `XADD` for each valid line, `HINCRBY stats accepted n`. The reply to `EXEC` is the confirmation; **202 is sent only after it.**
- Stream entries hold only what the validator accepted: with capture off, no content field can be present.
- **Rejected:** one stream per project (unbounded key count, no ordering need, reconciliation across streams); a binary or field-per-column encoding (a second schema to keep in step with the contract); storing a re-serialised event (the worker should re-validate the exact text that was accepted).

### D9. AOF fsync policy and the loss window (ADR-0004 items 2 and 8)
- **Proposed default:** `appendonly yes`, `appendfsync everysec`, on a named volume. **Honest statement of what that gives (STATED from Redis documentation, UNVERIFIED on 8.12.2 until Stage B):** a Redis process kill or a clean restart loses no accepted entry (the data is already handed to the operating system before the reply); a host or virtual-machine crash or power loss can lose up to about one second of accepted entries, and more if the disk is slow. The API's "queued" therefore means durable to that degree, not fsynced.
- **Candidate (ADR-0004 item 8):** `WAITAOF 1 0 <timeout>` after each write transaction, which blocks until a local fsync. UNVERIFIED against the pinned Redis; verified in Stage B before it is relied on. `appendfsync always` is the third option.
- **Measurement procedure, written before any run (PHASE_GATES section 1 rule 5):**
  1. Machine: the home laptop, core profile (Redis and the API accept path), same WSL limits.
  2. Load: 4 concurrent clients, batches of 50 typical events (about 1 KB each), 2,000 warm-up events, then 20,000 events per policy, 3 repeats per policy, policies A `everysec`, B `everysec` plus `WAITAOF 1 0`, C `always`.
  3. Recorded: events per second, batch latency p50, p95, p99, per policy and repeat.
  4. **Selection criterion:** choose the policy with the smallest loss window (C before B before A) whose p99 batch latency is at most 500 ms and whose throughput is at least 200 events per second in all three repeats; otherwise A.
  5. The chosen value is recorded in the ADR before any dependent result (the restart test) is read.
- **Loss-window test (scenario 4, honest failure case):** a real power loss cannot be produced here and is **not tested**. Instead the test stops Redis, truncates the last bytes of the AOF in the volume (what an unsynced tail looks like), restarts, and reports how many accepted events are missing and that the client-side counts show the gap. The result is labelled as a simulation.
- **Rejected:** RDB only and no persistence (ADR-0004); claiming zero loss (the fsync policy does not give it).

### D10. Back-pressure
- Guard: stream length (every entry is unacknowledged, because acknowledged entries are deleted) at or above `DRIFTWATCH_STREAM_MAX_ENTRIES`, default 100,000. Checked once per request with `XLEN`. Over it: 503 `backpressure` with `Retry-After`; nothing is queued, nothing trimmed.
- Redis memory cap `maxmemory 768mb` with `noeviction` in Compose, so the guard cannot be bypassed by large entries; an out-of-memory error from Redis is also returned as `backpressure`.
- The guard is soft by at most one request per concurrent connection. Documented.
- Accepts resume once the length falls below the guard. **Rejected:** trimming (ADR-0004); a hard Lua-script guard (more machinery for a limit that is a safety valve, not an accounting rule).

### D11. Worker model and consumer group
- **Synchronous** worker (`psycopg` sync, `redis` sync), one loop, scale by starting more processes. Reason: the kill-after-commit and kill-before-ack cases are the same code path in a sync loop and easy to inject; the throughput need is a few hundred events per second. **Rejected:** async worker (more interleavings to prove; no measured need).
- Consumer name `worker-<8 random hex>` per process (no host name). `XREADGROUP GROUP workers <name> COUNT 100 BLOCK 1000`; first own pending (`0`), then new (`>`).
- Reclaim: `XAUTOCLAIM` with minimum idle time 30 s (`DRIFTWATCH_PENDING_IDLE_MS`), each loop.
- Batch: the worker persists up to 100 entries in one transaction (D14).

### D12. Retry, backoff, outage and the classifier (ADR-0015)
- The attempt counter is a DriftWatch hash (`attempts`), not Redis's delivery count (ADR-0015 item 5).
- **Message-specific failures** count: at most 5 failures (`DRIFTWATCH_WORKER_MAX_ATTEMPTS`), delay before retry 1 s, 2 s, 4 s, 8 s (base 1 s, doubled, cap 30 s). The delay is a `not_before` time kept with the counter; an entry not yet due is left pending and skipped.
- **Transient infrastructure failures** do not change the counter. The worker stops reading new entries, keeps its entries pending, probes PostgreSQL every 5 s (`DRIFTWATCH_OUTAGE_PROBE_INTERVAL_MS`), and resumes when the probe succeeds. Outage backoff starts at 1 s and is capped at the probe interval.
- **Safeguard** for a message-specific failure that surfaces as a connection-type error: if the dependency probe succeeds between failures and the same entry still fails with a connection-type error three times in a row, further failures count against its budget.
- **Classification table (documented in `docs/phase-2/failure-classification.md`; real exception classes):**

| Failure | Class | Effect |
|---|---|---|
| Connection refused, timeout, `psycopg.OperationalError`, SQLSTATE class 08, 57P01, 57P02, 57P03, `psycopg.errors.AdminShutdown`, `CrashShutdown`, `CannotConnectNow` | transient | pending, counter unchanged |
| `SerializationFailure` (40001), `DeadlockDetected` (40P01) | transient | pending, counter unchanged |
| Redis connection error or timeout on read or ack | transient | worker backs off; entry stays in the group |
| Re-validation failure (`validate_json_text` returns errors) | message-specific, no retry | dead-letter at once, reason = validator code (D13) |
| `UniqueViolation` on `event_id` | **success** (duplicate) | counted, acknowledged |
| Other `IntegrityError`, `DataError`, `ProgrammingError` | message-specific | counts; dead-letter `persistence_constraint_violation` after the budget |
| Any other exception | message-specific | counts; dead-letter `retries_exhausted` after the budget |

- Rejected: a single counter for all failures, Redis's delivery count, retrying forever (ADR-0015). The exact numbers are PROPOSED; the owner may change them before the code exists.

### D13. Dead-letter layout and reasons
- Dead-letter entry fields: `reason_code` (registry code), `attempts`, `failed_at`, `orig_entry_id`, `event_id`, `event` (the validated text). Logs carry the ids and the code only, never `event`.
- `persistence_constraint_violation` for constraint, data and schema failures at persistence; `retries_exhausted` when the budget is spent on any other message-specific failure; for a re-validation failure the registry code the validator returned (for example `invalid_value`). **Option A (recommended):** reuse the registry code with its meaning unchanged. **Option B (rejected):** a new registry version with a `revalidation_failed` dead-letter code (a contract-adjacent change for a case that should not occur, since the API validates first).
- The dead-letter stream is never trimmed automatically (silent loss of evidence); its length is a metric and a reconciliation figure.

### D14. Idempotency and the commit-then-ack order
- `request_observations.event_id` is `UNIQUE`; the insert is `INSERT ... ON CONFLICT (event_id) DO NOTHING`. A conflict is a success counted as a duplicate. First write wins; a different payload under a used `event_id` is not detected (documented limit).
- **Order, exactly:** (1) read entries; (2) re-validate each; (3) insert the batch and `COMMIT`; (4) only then one Redis `MULTI`: `XACK`, `XDEL`, `HINCRBY stats ...`, `HDEL attempts ...`. Nothing is acknowledged before step 3 returns. A seam `_after_commit` (empty in production) lets a test kill the process between steps 3 and 4.
- If a batch insert fails, the worker retries entry by entry to isolate the failing one.
- Graceful shutdown: on SIGTERM the loop finishes the current batch (commit, then ack), then exits. There is no state in which an entry is acknowledged but not committed.

### D15. Database schema and the first migration (Alembic, SQLAlchemy Core, psycopg 3.3.10)
ROADMAP Phase 2 A names projects, model and prompt versions, and request observations. **Proposed tables:**

| Table | Columns (summary) | Constraints and indexes |
|---|---|---|
| `projects` | `project_id text PK`, `created_at timestamptz` | the worker inserts `ON CONFLICT DO NOTHING` |
| `model_versions` | `id bigserial PK`, `provider_name`, `model_id`, `model_version` | unique over the three, nulls compared as equal (`NULLS NOT DISTINCT`, PostgreSQL 15 and later) |
| `prompt_versions` | `id bigserial PK`, `prompt_id`, `prompt_version` | unique over the two |
| `request_observations` | `id bigserial PK`, `event_id uuid NOT NULL UNIQUE`, `project_id FK`, `event_type`, `occurred_at timestamptz`, `received_at timestamptz`, `ingested_at timestamptz default now()`, `request_id`, `environment`, `operation`, `status`, `error_type`, `trace_id`, `span_id`, `parent_span_id`, `model_version_id FK null`, `prompt_version_id FK null`, `retrieval_config_version`, `duration_ms double precision`, `input_tokens`, `output_tokens`, `total_tokens bigint`, `attributes jsonb`, `content jsonb null` | indexes: `(project_id, occurred_at)`, `(occurred_at)`, `(request_id)`, `(trace_id) WHERE trace_id IS NOT NULL`, `(model_version_id, occurred_at)`, `(prompt_version_id, occurred_at)` |

- All five event types share `request_observations` (a `event_type` column). **Rejected:** one table per type (no Phase 2 query needs it).
- `content` is NULL unless the project is in the capture allowlist. Citations (identifiers only) are stored in a `citations jsonb` column.
- UTC: every time column is `timestamptz`; the connection sets `TimeZone` to UTC; a test checks it.
- **Migration test:** apply to head, assert tables, constraints and indexes, revert to base, assert none remain, on a clean database each time (the 0001 migration; the rule "never edit an applied migration" is in CONTRIBUTING).

### D16. Reconciliation
- Counters in the Redis hash `stats`, changed in the same transaction as the acknowledgement: `accepted` (at accept), `persisted`, `duplicates_ignored`, `dead_lettered`. A dead-letter move is one transaction: `XADD` to the dead-letter stream, `XACK` and `XDEL` on the events stream, `HINCRBY dead_lettered`.
- A command `uv run poe reconcile` prints: accepted; in stream (`XLEN`, which includes pending); pending (`XPENDING`); persisted; duplicates ignored; dead-lettered; rows in PostgreSQL; and whether `accepted == in_stream + persisted + duplicates_ignored + dead_lettered`.
- `duplicates_ignored` counts acknowledged entries whose `event_id` already existed, including the redelivery after a crash between commit and acknowledgement. The "exactly once" proof is the PostgreSQL row count against the set the test sent, not this counter.
- **No HTTP admin endpoint** this phase (less attack surface). **Rejected:** a counters table in PostgreSQL (would stop working during an outage, the case where reconciliation matters).

### D17. Liveness and readiness (ADR-0017 D12)
- `GET /livez`: 200 while the process runs.
- `GET /readyz`: **ready** 200 (Redis and PostgreSQL reachable); **degraded** 200 (Redis reachable, PostgreSQL not); **not ready** 503 (Redis not reachable). The body names only the state and the failing dependency.
- PostgreSQL is probed by a background task every 2 s with a 500 ms timeout and the result is cached, so a slow database cannot slow an accept. `/readyz` probes Redis on the request with a 500 ms timeout.
- The worker serves `/livez` and `/metrics` on its own loopback port.

### D18. Metrics and bounded labels (`prometheus-client`)
No label carries `event_id`, `project_id`, `request_id`, model, or any submitted value. Maximum series per metric (asserted by a test):

| Metric | Labels | Max series |
|---|---|---|
| `driftwatch_api_requests_total` | `endpoint` (5 fixed names), `status_class` (3) | 15 |
| `driftwatch_api_request_duration_seconds` (histogram, 11 fixed buckets) | `endpoint` | 5 x 13 |
| `driftwatch_events_total` | `outcome` (queued, rejected) | 2 |
| `driftwatch_events_rejected_total` | `code` (the 15 `api` registry codes) | 15 |
| `driftwatch_queue_depth`, `driftwatch_backpressure_active` | none | 1 each |
| `driftwatch_dependency_up` | `dependency` (redis, postgres) | 2 |
| `driftwatch_worker_entries_total` | `result` (persisted, duplicate, dead_lettered, retried) | 4 |
| `driftwatch_worker_dead_letter_total` | `reason` (registry codes: the 2 dead-letter codes and the validator codes) | 11 |
| `driftwatch_worker_failures_total` | `class` (transient, message_specific) | 2 |
| `driftwatch_worker_pending_entries`, `..._oldest_pending_age_seconds` | none | 1 each |
| `driftwatch_worker_batch_duration_seconds` (histogram) | none | 13 |

The Prometheus server and alert thresholds are Phase 4. Phase 2 exposes `/metrics` on loopback only.

### D19. Logging rows (closing audit M7 and the Phase 2 logging TBD rows)
`log_config.py` was frozen after the Phase 1 audit; it is edited only for these approved rows, each with its own tests.

| Row | Proposed | Kill proof |
|---|---|---|
| Top-level keys per record (S3, M7) | at most 64; the rest dropped and `_dropped_keys: n` added | no |
| Length of one string in log output | at most 2,048 characters, then `...[+N chars]` | no |
| Exception hook at the service entry points | `install_exception_hooks()` sets `sys.excepthook`, `threading.excepthook` and the asyncio exception handler to log through the pipeline (type and frames, no message) | **yes**: without it a message with a canary appears on stderr |
| `print` and third-party handlers | uvicorn runs with `log_config=None` so it uses the root pipeline; a ruff rule (`T201`) forbids `print` in `apps/` and `packages/`; wrapping `sys.stdout` is not done | no |
| Unusual-object exceptions while formatting | catch `Exception` (not `BaseException`) inside the walk and log `[unreadable: <type>]`; counted | **yes**: the object's `repr` must not appear |

**Rejected:** wrapping `sys.stdout` (hides output from tools, breaks libraries that write binary); leaving the boundary documented (a service must not crash while logging).

### D20. Validator rows
- **Nesting depth:** an explicit cap of 32 levels (the contract needs at most 4), checked by a scan of the bytes before `json.loads`; excess gives `malformed_json`, which the contract already documents for "excessive nesting". Behaviour no longer depends on the Python build. No contract file changes.
- **Error-list cap:** applied in the API response, not in the validator: 20 errors per event with `truncated` and `total_errors` (CONTRACT.md says every error is returned; changing the validator would contradict it). The validator's cost is bounded by the per-event byte limit.
- **Identifier character policy:** **proposed to defer.** A stricter allowlist for `provider_name`, `model_id` and the other id-like fields is a tighter rule, which CONTRACT.md versioning calls a major version. Applying it only in the server would reject events the contract accepts. Recorded as a decision for a later contract version (Phase 11A at the latest). Rejected: a server-only tighter policy (it breaks "the contract is the schema").
- **Stop condition:** if the owner prefers to tighten the identifier rules now, that is a contract change and needs a separate approval.

### D21. Settings added (all fail closed; no value appears in any error)

| Name | Default | Notes |
|---|---|---|
| `DRIFTWATCH_REDIS_HOST`, `_PORT` | `127.0.0.1`, `6379` | |
| `DRIFTWATCH_REDIS_PASSWORD` | none: required by the API and worker | `SecretStr` |
| `DRIFTWATCH_DATABASE_HOST`, `_PORT`, `_NAME`, `_USER` | `127.0.0.1`, `5432`, `driftwatch`, `driftwatch` | |
| `DRIFTWATCH_DATABASE_PASSWORD` | none: required by the worker and migrations | `SecretStr` |
| `DRIFTWATCH_AUTH_MODE` | `token` | `disabled` is refused in `production` |
| `DRIFTWATCH_PROJECT_TOKEN_HASHES` | `{}` | JSON object project -> 64 hex characters |
| `DRIFTWATCH_MAX_BODY_BYTES`, `_MAX_BATCH_EVENTS`, `_MAX_EVENT_BYTES` | 1048576, 50, 262144 | D4 |
| `DRIFTWATCH_RATE_LIMIT_EVENTS_PER_SECOND` | 500 | D6 |
| `DRIFTWATCH_STREAM_PREFIX`, `_STREAM_MAX_ENTRIES` | `driftwatch:v1`, 100000 | D8, D10 |
| `DRIFTWATCH_WORKER_MAX_ATTEMPTS`, `_RETRY_BACKOFF_BASE_MS`, `_RETRY_BACKOFF_CAP_MS` | 5, 1000, 30000 | D12 |
| `DRIFTWATCH_PENDING_IDLE_MS`, `_OUTAGE_PROBE_INTERVAL_MS`, `_WORKER_BATCH_SIZE` | 30000, 5000, 100 | D11, D12 |
| `DRIFTWATCH_API_HOST`, `_API_PORT`, `_WORKER_METRICS_PORT` | `127.0.0.1`, 8000, 9101 | inside a container the host is `0.0.0.0`; the published port is loopback only |

An unknown `DRIFTWATCH_` name still stops startup (ADR-0017 S3), so each process lists the names it knows. `.env.example` gets names and non-secret defaults only; the secrets have no value there.

### D22. Compose layout
- Services: `redis`, `postgres`, `migrate` (one-shot, runs `alembic upgrade head`, restart `no`), `api`, `worker`.
- Images: Redis and pgvector **by digest** (the P2-0 proposals, section 8); the `api` and `worker` image is built from one `Dockerfile` on `python:3.14.11-slim` (a Docker Official Image whose digest is resolved and pinned in Stage B with approval) with `uv` 0.13.17 copied from its official image. Pulling either needs the owner's approval.
- Ports bind to `127.0.0.1` only (API 8000, Redis 6379, PostgreSQL 5432, worker metrics 9101); each host port is overridable by an environment variable so tests can use free ports.
- Named volumes `redis-data` and `postgres-data`; restart `unless-stopped` for the long-running services; health checks for all (Redis `PING` with `REDISCLI_AUTH`, `pg_isready`, API `/livez` and worker `/livez` with the image's Python, no curl).
- Secrets: `${DRIFTWATCH_REDIS_PASSWORD:?}` and `${DRIFTWATCH_DATABASE_PASSWORD:?}` with no defaults. The owner supplies them through the environment or a Git-ignored `.env`. **Nothing writes a password to a file.** Test runs generate passwords at run time and pass them in the process environment only.
- Redis command: `sh -c 'exec redis-server --appendonly yes --appendfsync <D9> --maxmemory 768mb --maxmemory-policy noeviction --requirepass "$DRIFTWATCH_REDIS_PASSWORD"'`. The password reaches the container through its environment, so anyone who can use Docker on this machine can read it with `docker inspect`. It protects against other local processes reaching the loopback port, not against the machine's own user; that is acceptable for a single-user laptop and is stated here so that it is not mistaken for more.
- `docker compose up --wait` from a clean volume starts all five and runs migrations (gate P2-8).

### D23. Integration harness and CI
- Tests start Redis and PostgreSQL with `docker compose -p <random project name> up -d --wait`, on free loopback ports and generated passwords, using the standard library only. **Rejected:** Testcontainers (a new dependency with its own container-socket handling; ADR-0008 left the choice to this phase).
- The API runs in-process (ASGI) for most tests and as a real `uvicorn` subprocess for the disconnect and the SDK tests. The worker always runs as a **subprocess** so it can be killed hard (`Popen.kill`).
- Marker `integration`; `poe test` runs unit and contract tests (both systems, no marker selected); `poe test-integration` runs the integration tests. The Windows job does not run the integration suite (Linux containers are not available on the hosted Windows runner); the Linux job gets a new job `integration (linux)` that runs the suite. Deselected is not "skipped": tests that cannot run are never marked skip.
- Every container, volume and network a test creates is removed, even when the test fails.
- Docker Hub pulls in CI are by digest. A pull limit would fail the job visibly; no retry hides it.

### D24. python-dotenv
Declare it as a direct, exactly pinned dependency of `driftwatch-core` (1.2.4, the version already locked as a dependency of pydantic-settings, BSD-3-Clause). **Rejected:** writing a replacement `.env` parser (more code to get wrong than using the library's own parser; the M1 tests stay as the guard on upgrades). Needs approval; it changes no behaviour.

### D25. Python SDK (packages/python-sdk)
- `build_event(...)` returns a typed event validated by the core models; `Client(endpoint, token, timeout, retry)` has `send(event)` and `send_batch(events)`; results list accepted and rejected indices with their registry codes.
- Retries only retryable codes (`rate_limited`, `queue_unavailable`, `backpressure`) and network errors, with exponential backoff and a limit; honours `Retry-After`. After the limit it **raises** `DeliveryError` carrying the codes; it never drops silently.
- Counters: `attempted`, `accepted`, `rejected`, `retried`, `failed`.
- **No background buffer in Phase 2.** The roadmap allows a buffer only if it shuts down safely; none is built. **Rejected:** a buffering thread (drops on a crash, which the roadmap forbids unless safe).
- Dependency: `httpx` (D26).

### D26. Dependencies: see section 7. Container image licences: section 7.

### D27. Proof rules
Kill proofs only for the six rules in the prompt, plus the two privacy rows in D19. No mutation sweeps.

### D28. WSL memory cap (TBD row)
Settled: `memory=4GB`, `swap=2GB`, applied on 2026-12-22 (docs/evidence/phase-2/environment.md; the engine reports about 4.1 GB). It is not revisited here; P2-17 may revisit it.

### D29. Content in the queue and the database
Nothing new is stored beyond the contract: stream entries hold the validated event text, the database `content` column is NULL unless the project is in the capture allowlist, logs and metrics hold no payload value, and every response is value-free. A test with runtime canaries covers all five surfaces (scenario 10).

### D30. Clock skew and the event id
`occurred_at` is never rejected for skew; `received_at` is the server's. A duplicate `event_id` across requests is accepted and absorbed by the database (D14).

## 6. TBD register rows for Phase 2 and the decision that settles each

| Row (PHASE_GATES section 6) | Decision |
|---|---|
| Event size, batch size, rate limits; retry count, backoff, pending-idle time; size guard | D4, D6, D10, D12 |
| String size limits for content fields | D4 (per-event byte limit) |
| JSON nesting-depth cap | D20 |
| Exception hook | D19 |
| Redis fsync policy and loss window; load level for the restart test | D9; load level in section 8.2 |
| Worker async model; token configuration mechanism | D11, D5 |
| Outage backoff, probe interval, connection-type safeguard | D12 |
| P2-17 pass criterion; WSL memory cap | pass criterion not set (P2-17 open); cap D28 |
| Integration harness | D23 |
| Cap on errors returned | D20 |
| Cap on log string length; unusual-object exceptions; `print` and handlers | D19 |
| One character policy for identifier fields | D20 (deferred, with reason) |
| Top-level keys in a log record | D19 |
| python-dotenv | D24 |
| Tests for `hide_input_in_errors`, the allowlist `RecursionError`, the record copy, the registry duplicate check (M3) | Added in Stage D with the logging rows |
| Console traceback chain cap (M6); CONTRACT.md trailing-newline note (M8); `validate_object` oddities (M10) | **Not planned in Phase 2**: they are not on the ingestion path. Proposed to stay in the register for Phase 2 closeout or move to Phase 11A |

## 7. Dependencies (PROPOSED; nothing is installed until approved)

Versions are the latest on PyPI on 2026-12-22 (VERIFIED), except those already decided by ADR-0017 D9. Python 3.14 wheels exist for `psycopg-binary` on Windows and Linux (VERIFIED); the others are pure Python (VERIFIED). Compatibility with the locked `pydantic` 2.14.4 is **not verified** until `uv` resolves them in Stage B.

| Package | Version | Licence | Purpose | Why nothing existing suffices |
|---|---|---|---|---|
| fastapi | 0.168.4 | MIT | the API framework (ADR-0009 item 1) | none in the workspace |
| uvicorn | 0.58.0 | BSD-3-Clause | ASGI server | FastAPI needs one |
| redis | 8.2.1 | MIT | stream client, sync and asyncio | none |
| psycopg + psycopg-binary | 3.3.10 | LGPL-3.0-only | PostgreSQL driver (ADR-0017 D9). `psycopg-binary` bundles libpq so no system library is needed on Windows | none. The licence is a library licence; the project does not modify or statically embed it |
| SQLAlchemy | 2.1.10 | MIT | Core tables and statements (ADR-0017 D9) | none |
| alembic | 1.20.1 | MIT | migrations (ADR-0017 D9) | none |
| prometheus-client | 0.27.0 | Apache-2.0 AND BSD-2-Clause | metrics endpoint | writing the exposition format by hand is more code and more risk |
| httpx | 0.29.0 | BSD-3-Clause | SDK HTTP client; FastAPI's test client | none. **Rejected:** `urllib` (no connection reuse, thin timeout control) and `requests` (FastAPI's test client needs httpx anyway, so a second client would be an extra dependency) |
| python-dotenv | 1.2.4 | BSD-3-Clause | already locked indirectly; D24 declares it | n/a |

The lock file will also gain transitive packages (for example starlette, anyio, h11, click, mako); the Stage B report lists them with their hashes, as in Phase 1. No new development tool is proposed. **Rejected:** pytest-asyncio and fakeredis (the API and worker are testable through ports and fakes without them), Testcontainers (D23).

**Container images (PROPOSED, from the machine repair):**

| Image | Digest | Licence note |
|---|---|---|
| `redis` 8.12.2 | `sha256:f0f308ce3b9a22a57e11df9e8d7fdfc48daf4351c3ca3d2c017a2fb0e9df071a` | Redis 8 is published under source-available and AGPL options (RSALv2, SSPLv1, AGPLv3 per Redis's licensing page, STATED, **UNVERIFIED** for this exact image: no licence file was found in the image). The owner should confirm that the AGPLv3 option suits a public portfolio project; the project only runs the image and does not modify or redistribute it |
| `pgvector/pgvector` 0.8.7-pg19 | `sha256:89879f41d564f67b0c1462a491d16fcbc6de39ac10db17e7a4bba2138a5e0ba5` | PostgreSQL and pgvector use the PostgreSQL licence (STATED, UNVERIFIED for the image). Published by the `pgvector` Docker Hub account, not a Docker Official Image |
| `python` 3.14.11-slim | digest to be resolved in Stage B | Python Software Foundation licence (STATED) |

## 8. Proof plan and test plan

### 8.1 Scenarios (Stage E), each printing and recording counts

1. Happy path: 2,000 events in batches of 50; reconcile; accepted = persisted; zero loss.
2. Duplicate delivery: one `event_id` sent 25 times and force-redelivered; one row; duplicates counted.
3. Worker hard-killed before commit, and after commit before acknowledgement; restart; no loss, no double rows.
4. Redis restart (clean and kill) under load; entries accepted before the restart are processed after it; the AOF-tail simulation of D9 (the honest failure case).
5. Redis unavailable: `queue_unavailable` 503, readiness 503, nothing falsely acknowledged; recovery.
6. PostgreSQL down for 60 s: accepts still 202; readiness degraded 200; backlog grows; after return it drains; reconcile.
7. Back-pressure: fill to a small guard set for the test; `backpressure`; no entry trimmed; accepts resume after draining.
8. Poison event: always fails persistence; retried per policy; dead-lettered with the right code; the others unaffected.
9. Invalid inputs: one case per active registry code and per reserved code now in use; code and status match; bodies and logs hold no canary.
10. Privacy: with capture off, canary content never appears in logs, metrics, errors, stream entries or the database (canaries built at run time).
11. Load run: 10,000 events, 4 clients, batches of 50, 1 worker and then 2; events per second, p50/p95/p99 accept latency, queue depth sampled every 0.5 s, worker lag. A laptop-scale measurement, **not a benchmark claim**.

### 8.2 Restart-under-load level (P2-11, TBD row)
Proposed: 4 clients sending batches of 50 at 200 events per second for 20 seconds (4,000 events), with Redis restarted (clean `docker restart`, kill `docker kill`) after 8 seconds. Clients retry retryable errors. Reconciliation after the drain.

### 8.3 Tests by kind (expected, not yet written)
Unit and contract tests for settings, limits, middleware, auth, rate limit, response bodies, registry mapping, classifier, retry timing, schema definition, SDK and the logging rows (a few hundred more than today's 993); integration tests for sections 3 and 8.1. Counts are reported by kind at each stage. Nothing may be skipped.

### 8.4 Kill proofs (rule removed, test fails, rule restored)
1. No payload value or unknown key name in logs, errors, metrics, stream entries or the database when capture is off.
2. Content capture off by default and enforced at ingestion.
3. Error code, HTTP status and surface match the registry.
4. Commit before acknowledgement.
5. No trimming of unprocessed entries.
6. Acknowledgement only after the durable stream write.
7. (D19) exception hook; unusual-object exception text.

## 9. Gate text (verbatim from docs/PHASE_GATES.md)

The block below is copied from the gate file; `tests/contract/test_plan_gates.py` (Stage B) asserts it is identical to the gate file's Phase 2 table.

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P2-1 | One SDK call submits an event end-to-end and it appears exactly once in the logical PostgreSQL record set | integration test |
| P2-2 | Re-delivery is idempotent (same `event_id` delivered repeatedly yields one row) | integration test with repeat count recorded |
| P2-3 | The commit precedes the acknowledgement; kills after receive-before-commit and after commit-before-ack are both recovered | two fault-injection tests |
| P2-4 | Failed events are retried per the documented policy, then dead-lettered with a reason. **A PostgreSQL outage does not consume the retry budget or dead-letter healthy messages** ([ADR-0015](ADR/0015-postgresql-outage-does-not-consume-retry-budget.md), Accepted 2026-12-18). Tests: **(a)** PostgreSQL is stopped while the worker holds pending events, for longer than the retry budget would have allowed, then restarted: every accepted event is persisted exactly once, zero are dead-lettered, attempt counters are unchanged; **(b)** after recovery the backlog drains to zero pending and the reconciliation counts (accepted, persisted, dead-lettered, pending) balance; **(c)** a message that is invalid for a non-transient reason, sent before and during the outage, is dead-lettered with a recorded stable error code and is not counted as an outage casualty; **(d)** unit tests over the failure-classification table using the real driver exceptions (connection refused, timeout, constraint violation, schema failure) | tests (a) to (d); classification table; policy document |
| P2-5 | Pending-entry recovery is tested | test |
| P2-6 | API semantics distinguish accepted from processed; response codes are stable (stable error code: see P1-6) | contract tests |
| P2-7 | All roadmap Phase 2 failure tests exist, each asserting its expected outcome. **Redis unavailable:** the API returns a retryable error and never reports "accepted"; readiness fails. **PostgreSQL unavailable:** the API still accepts events into Redis and readiness reports *degraded* (P1-11); nothing more is asserted here (the retry-budget, drain and reconciliation behaviour is P2-4 (a) to (c); the 503 of query endpoints is tested in Phase 4, P4-7, because Phase 2 has no query endpoint). **Worker killed before commit:** the entry is reclaimed and persisted once. **Killed after commit before ack:** redelivery is absorbed, one row. **Duplicate delivery:** one row. **Malformed event:** rejected at the API with a stable error code (P1-6); one reaching the worker is dead-lettered as a poison message. **Oversized batch:** rejected with a stable error code. **Exhausted retries:** dead-lettered with a reason. *Definitions.* A **poison message** is as defined in ADR-0015 (it fails for a non-transient reason, cannot succeed on retry, and goes to the dead-letter stream with a recorded reason); a **stable error code** is as defined in P1-6. The retry count and backoff are `TBD (Phase 2)` | test list with results |
| P2-8 | Compose starts Redis, PostgreSQL (pgvector-capable image), API and worker from clean, with health checks and applied migrations (ADR-0008) | `docker compose up` log on home machine and CI service-container run |
| P2-9 | **Redis AOF is enabled on a named volume; the fsync policy and loss window are documented** (value TBD, Phase 2) | `CONFIG GET` output captured; documentation |
| P2-10 | **Unprocessed entries are never trimmed**: with consumers stopped and the size guard exceeded, no unacknowledged entry is removed and the API pushes back | test |
| P2-11 | **Redis restart under load** (clean and kill variants): every event accepted before the documented loss window is present exactly once in PostgreSQL; reconciliation counts balance. Load level TBD (Phase 2) | test report with reconciliation table |
| P2-12 | Migrations apply up and down on a clean database; unique `event_id`; indexes for time, project, request, trace, model, prompt queries | migration test |
| P2-13 | Size, batch and rate limits are enforced (values TBD, Phase 2); `received_at` is server-assigned; UTC throughout | tests |
| P2-14 | SDK exposes delivery failures and counters; never drops silently; buffer (if any) shuts down safely; **a back-pressure response (ADR-0004) is treated as retryable and surfaced, not dropped** | SDK tests |
| P2-15 | Integration tests need no paid service | CI run |
| P2-16 | A runnable API/SDK usage example exists and is exercised by a test | example file, test |
| P2-17 | **Home-machine re-measurement of the core profile** (ADR-0011 amendment): Redis, PostgreSQL, API and worker, with and without `qwen2.5:3b` loaded (the model installed on the home laptop, VERIFIED 2026-12-18; the Phase 3 model choice of P3-11 is not needed for this gate), using the procedure of BASELINE_REPORT.md section 8.3 written before the run. The pass criterion is `TBD (Phase 2)` and is recorded before the measurement. If it fails, ADR-0011 is revisited before Phase 3 starts | new BASELINE_REPORT.md section, labelled `home`, with commands and real output |

## 10. Risks, assumptions and what could not be verified

- **Redis behaviour** (`WAITAOF`, `XAUTOCLAIM`, `appendfsync` semantics) is from documentation, not run against 8.12.2 (RISK_REGISTER R-20). Stage B verifies each command on the pinned image before use.
- **WSL memory** is 4 GB for Redis, PostgreSQL, the API, the worker and a test process together. A shortfall would show as out-of-memory kills; the plan keeps Redis at 768 MB. UNVERIFIED under load until the load run.
- **Docker Desktop on Windows 11 Home** works here but is not on Docker's supported list (environment.md).
- **Docker Hub rate limits** can fail the CI job. Not measured.
- **Windows CI cannot run the integration suite**; Windows is covered by unit and contract tests only.
- **Licences:** Redis 8's licence options and `psycopg`'s LGPL are noted in section 7; legal review is not done.
- **`fastapi`/`pydantic` compatibility** is resolved by `uv` in Stage B, not verified here.
- **No power-loss test** (D9). The loss window for a host crash is a documented expectation, not a result.
- **Single annotator, single machine:** timings come from one laptop and are not transferable (ADR-0011).
- **Assumption:** the owner accepts partial batch acceptance and the 202 meaning "queued".

## 11. Stages and commits

A plan (this file, ADR-0018 Proposed) -> **stop** -> B foundation and accept path (settings, compose, migration, API, SDK) -> C worker and reconciliation -> D operations and hardening (metrics, logging rows, validator rows) -> E proof -> F records. One commit per stage, pushed, CI green before the next stage. After Stage F: stop for an independent audit; nothing here starts Phase 3.
