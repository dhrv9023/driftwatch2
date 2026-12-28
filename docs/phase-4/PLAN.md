# Phase 4 plan: operational observability

- **Status:** written 2026-12-26 on `phase-4/implementation`, before any code. Decisions were made by the builder under the owner's standing delegation; **owner review pending**. Also in [ADR-0020](../ADR/0020-phase-4-decisions.md) (Proposed).
- **Authority:** CLAUDE.md, accepted ADRs, docs/PHASE_GATES.md, docs/ROADMAP.md. Where a source is silent, the narrowest reading is taken and recorded here.
- **Evidence kinds:** `stub` (stub provider), `fixture` (no model involved), `live-model` (Ollama, home laptop only).
- **Requirements and their tests:** [RTM.md](RTM.md).

**Note of 2026-12-26:** the owner accepted these decisions (ADR-0020, addendum). "Review pending" above describes the state before.

## 1. Scope

Metrics, dashboards, alert rules, a pricing catalog, and three read-only query endpoints for the ingestion service and the sample workload. Before them, the fix of the redaction gaps (owner condition C1); beside them, the register rows of section 6.

| Gate | Demonstrated by |
|---|---|
| P4-1 workload changes Grafana | integration test: questions to the sample app change the values Grafana returns for its own dashboard queries. The gate asks for a **human-captured** screenshot: only the owner can supply it |
| P4-2 percentiles from histograms | contract test over every dashboard query; metric reference |
| P4-3 tokens never fabricated | unit tests of the labels; integration test with an event without counts |
| P4-4 cost reproducible | unit tests over the catalog, its hash and a priced test catalog; API returns the catalog version |
| P4-5 bounded labels | unit test with thousands of distinct values; checklist in [metrics.md](metrics.md) |
| P4-6 backlog and alerts | integration tests: gauges against Redis itself, also with the worker stopped; `promtool` rule tests (fire and clear); one live fire and clear |
| P4-7 summary and time series | API tests; integration test with PostgreSQL stopped: 503, never empty data |
| P4-8 Compose | clean-start log of the profile |
| P4-9 request detail | API tests including capture off, unknown values and an unknown id |
| P4-10 metric meanings | [metrics.md](metrics.md), checked against the code |
| P4-11 re-measurement | [OBSERVABILITY-MEASUREMENT.md](OBSERVABILITY-MEASUREMENT.md) |

**Not in scope:** see the last section of the RTM. In short: no comparison dashboard, no quality claims, no live detectors (PHASE_GATES), no UI (Phase 10A), no searchable list of requests (F-17 names summary and time series; the list screen is Phase 10B), no alert delivery.

**Where sources differ.** ADR-0011 puts Grafana outside the default profile; the roadmap is silent. The ADR wins: the new services are an optional profile. The roadmap asks for "model metrics" while ADR-0018 D18 forbids model names as labels. The ADR wins: figures by model come from the query API.

## 2. Architecture of the additions

```text
API ----- /metrics --+                       +--> alert rules (visible, not delivered)
worker -- /metrics --+--> Prometheus --------+--> Grafana (read-only, no login)
API background loop: Redis + PostgreSQL figures --> API gauges
client --> GET /v1/summary | /v1/timeseries | /v1/requests/{id} --> API --> PostgreSQL (read-only)
```

This keeps ARCHITECTURE.md: Prometheus holds operational figures, PostgreSQL holds requests, the API is the only reader for clients.

**A query.** Authenticate, take the project from the token, check the in-process rate limit, check every parameter, borrow a connection from a pool that only queries use, run one read-only transaction with a statement timeout, label the figures, answer.

**A query while PostgreSQL is down.** The connection fails; the API answers 503 with `Retry-After` and `"error": "database_unavailable"`. Ingestion is not touched: it never calls PostgreSQL (ADR-0009 item 4), and queries have their own threads and connections.

**A PostgreSQL outage in the metrics.** The worker waits and keeps its entries. The API's loop still reads Redis, so the backlog and its age rise, and the alerts fire (ADR-0015).

**What happens to an accepted event (AR-12).** Nothing new sits between acceptance and storage. The worker counts an event in its metrics after the commit; a crash there loses a count, never an event.

## 3. Delegated decisions

| # | Choice | Rejected, and why | Consequence | Reversal | RTM |
|---|---|---|---|---|---|
| **D1** exporters | None. The API's background loop reads Redis (`XLEN`, `XPENDING`, first entry, `TIME`) and PostgreSQL (size, connections) every 5 s | `postgres_exporter` and `redis_exporter`: two more images and their memory on a small machine; the limit is two new images | With the API down the gauges are gone; `ApiDown` covers it | cheap | G6, G8, T12 |
| **D2** gauges that cannot be read | NaN, never the last value and never 0 | Keeping the last value: an outage would look healthy | Panels show a gap; alerts on dependencies cover it | cheap | G6 |
| **D3** lag and age | Lag = stream length minus pending: exact here, because the worker deletes what it acknowledges. Age = now (Redis clock) minus the time in the oldest entry's id | `XINFO GROUPS` lag: Redis reports none after deletions | Independent of the worker and of clock differences | cheap | G6 |
| **D4** workload metrics | The worker counts **stored** events: by type and status, errors by `error_type`, duration, tokens, events without a token count, time from receipt to storage | A `/metrics` endpoint in the sample app: works for one application only | A duplicate counts once; a restart resets the counters, which Prometheus handles | cheap | R2, G1 |
| **D5** no model or project label | Fixed enumerations of the contract only | A capped list of model names: a caller could still fill the cap | By model: the query API | cheap | G5, R4 |
| **D6** labels of values | `measured`: the event carried the number. `estimated`: DriftWatch calculated it (a total from two parts; a cost). `unknown`: missing, value null | Calling a local cost of zero "measured": nobody measured it | A cost is never `measured`: contract 1.0 cannot carry a billed cost | cheap until Phase 10A | G3, G4, G9 |
| **D7** pricing catalog | A JSON file in the `ingest` package, version `2026-12-26.1`, never edited after release (a test pins its hash). Entries: `ollama` and `stub` as local, provider spend 0. No paid prices | Entries for paid providers: nobody here uses one, and an unused price goes stale unnoticed | Every other provider gives `unknown`, reason `no_price_entry`. The priced path is tested with a test catalog | cheap | G4 |
| **D8** when cost is computed | On reading, with decimal arithmetic; the answer names the catalog version | Storing it with the event: see ADR-0020 | No migration, reproducible | cheap | G4 |
| **D9** local compute | `local_compute_ms`: the model time of local calls, shown beside the zero spend, with a note that its cost is not estimated | A made-up price per second | No false claim that local is free | cheap | G4 |
| **D10** endpoints | `GET /v1/summary`, `GET /v1/timeseries`, `GET /v1/requests/{request_id}` | `/v1/requests/summary`: `summary` is a valid request id | "Request summary" is read as an aggregate over a window, the narrowest reading of F-17 | expensive after Phase 10A | G7, G9 |
| **D11** windows | `from` and `to` in the contract's time format, on `occurred_at`; default the last hour; at most 31 days. Time series: `step` is `1m`, `5m`, `1h` or `1d`, at most 500 points, empty buckets included | Free step sizes and unbounded ranges | A client's wrong clock moves its own events; documented | cheap | G7 |
| **D12** percentiles in the API | Exact, from the stored rows (`percentile_disc`). Dashboards use `histogram_quantile` | Averages; or quantiles of quantiles | Two sources, described in metrics.md | cheap | G2, G7 |
| **D13** groups | Summary by event type, provider and model, at most 100 groups; more sets `truncated` and makes totals of cost `unknown`. Figures of different event types are never added up | One grand total: a request event and its model call may report the same tokens twice | No double counting | cheap | G7 |
| **D14** request detail | At most 100 events of one request, oldest first, and at most 1 MiB of content; beyond that `truncated` or `omitted`. Usage and cost come from the `model_invocation` and `retrieval` events, or from the `request` event when there are none | Pages: a request has three events; a cursor would serve only misuse | A request id reused thousands of times stays bounded | cheap | G9 |
| **D15** pagination, sorting, filtering | None. The only filter is `event_type` on the time series. Unknown and repeated parameters are refused | General filters: not asked for | Smaller attack surface | cheap | G7 |
| **D16** access | The ingestion tokens. The project is the token's. With authentication disabled `project_id` is required; with a token it is refused as an unknown parameter | A separate read token: not asked for, one more secret | Another project's request answers 404, like one that does not exist | cheap | G9, S2 |
| **D17** limits | 20 queries per second per project, in process; statement timeout 3 s; 4 connections and 4 threads for queries, no queue beyond 1 s | Using the Redis rate counter: queries would spend the ingestion budget and fail with Redis | One API process is assumed, as in Phase 2 | cheap | G7, AR4 |
| **D18** errors | Registry codes where one exists: `unauthorized` 401, `rate_limited` 429, `invalid_value`, `missing_field` and `unknown_field` 422. Otherwise a separate `error` field: `not_found` 404; `database_unavailable`, `query_timeout`, `query_busy` 503 with `Retry-After` | New registry codes: the registry is released | Proposed to the owner for the next registry version | cheap | G7, G9 |
| **D19** content on reading | Only if the project is on the allowlist now; redacted again on the way out. States: `available`, `none`, `withheld`, `omitted` | Trusting what is stored: rows from before the redaction fix hold text the old patterns missed | Switching capture off hides old content at once | cheap | G9, AR5 |
| **D20** trace link | `DRIFTWATCH_TRACE_UI_URL`, default `none`, gives `<url>/trace/<trace_id>` or "unavailable" | Asking Jaeger whether the trace exists: a call to another service for every request | The link can lead to a trace that Jaeger no longer holds | cheap | G9 |
| **D21** Grafana access | Anonymous, read-only, loopback; no admin account is created, no login form. Update checks, analytics and plugin downloads off | A default password, or one more required secret | Dashboards change only through files | cheap | G1, G8 |
| **D22** alerts | Rules in Prometheus, thresholds in section 3.3, no Alertmanager | Alertmanager: no source names a receiver, and it would be a third image | Alerts are seen, not sent. The owner can add delivery later | cheap | G6 |
| **D23** Prometheus storage | 7 days or 512 MB, scrape every 10 s, no admin API, 256 MB memory limit; Grafana 256 MB | Default 15 days, no limits | Older figures come from PostgreSQL | cheap | G8 |
| **D24** image digests (ADR-0019 D22) | The policy says to refresh once per phase. **Not done here**: every refresh pulls another image, and this phase may add two | Refreshing all six | Reported to the owner | cheap | T0 |

**Added 2026-12-26 after the closing audit: D25**, no partial figure is shown as a total. It is in [ADR-0020](../ADR/0020-phase-4-decisions.md), addendum of that date.

Backlog decisions (section 6) are B1 to B17. They are part of the same review.

**Details settled while building (stage D, same delegation):**

- `event_type` of the time series defaults to `request`.
- Citations count as content. String attributes are redacted on the way out.
- When PostgreSQL does not answer at all, the answer is `database_unavailable`, not `query_timeout`: the readiness probe tells the two apart.
- A query waits at most the statement timeout plus 2 s.
- Cost totals are given per event type. The reasons `too_many_groups` and `too_many_events` explain a cost that is `unknown` because of a bound.

### 3.1 Metrics and the largest possible number of series

Existing names, labels and buckets do not change, except that the `endpoint` label gains three fixed values. Units are in the names. Meanings: [metrics.md](metrics.md).

| Metric | Type | Labels | At most |
|---|---|---|---|
| `driftwatch_api_requests_total` | counter | endpoint (8), status_class (3) | 24 |
| `driftwatch_api_request_duration_seconds` | histogram | endpoint (8) | 112 |
| `driftwatch_query_failures_total` | counter | reason (3) | 3 |
| `driftwatch_stream_entries`, `driftwatch_stream_undelivered_entries`, `driftwatch_stream_pending_entries`, `driftwatch_stream_oldest_entry_age_seconds`, `driftwatch_dead_letter_entries` | gauge | none | 5 |
| `driftwatch_database_size_bytes`, `driftwatch_database_connections` | gauge | none | 2 |
| `driftwatch_workload_events_total` | counter | event_type (5), status (4) | 20 |
| `driftwatch_workload_errors_total` | counter | error_type (6) | 6 |
| `driftwatch_workload_duration_seconds` | histogram, 0.05 s to 120 s | event_type (5) | 75 |
| `driftwatch_workload_tokens_total` | counter | event_type (5), direction (2) | 10 |
| `driftwatch_workload_unknown_tokens_total` | counter | event_type (5), direction (2) | 10 |
| `driftwatch_ingest_delay_seconds` | histogram, 0.01 s to 600 s | none | 15 |
| `driftwatch_database_failures_total` | counter | kind (5) | 5 |

The duration buckets of the workload reach 120 s because that is the model timeout; the API's own buckets (5 ms to 10 s) stay.

### 3.2 New settings

| Name | Default | Bounds |
|---|---|---|
| `DRIFTWATCH_QUERY_RATE_LIMIT_PER_SECOND` | 20 | 1 to 1,000 |
| `DRIFTWATCH_QUERY_TIMEOUT_MS` | 3000 | 100 to 30,000 |
| `DRIFTWATCH_TRACE_UI_URL` | `none` | `none`, or `http://host[:port]` |

They follow the existing rules: an invalid, empty or misspelled value stops start-up and is never quoted (AR-6).

### 3.3 Alert rules

Thresholds are the builder's judgement; no source gives a number.

| Alert | Condition | Reason for the number |
|---|---|---|
| `ApiDown`, `WorkerDown` | scrape fails for 1 min | six scrapes; longer than a restart |
| `DependencyDown` | Redis or PostgreSQL unreachable for 1 min | the same |
| `QueueGrowing` | more than 10,000 entries for 5 min | 10 % of the back-pressure limit; the worker drains that in about 10 s |
| `QueueNearLimit` | more than 80,000 entries for 1 min | 80 % of the limit |
| `QueueStalled` | oldest entry older than 5 min for 1 min | the outage signal of ADR-0015 |
| `WorkerFailuresRepeated` | at least 5 failures in 5 min | one event spends 5 attempts |
| `DeadLetters` | any new dead letter in 10 min | none is expected in normal work |
| `ApiErrorSpike` | more than 5 % of API requests answer 5xx in 5 min, and at least 10 | no alarm on one failure |
| `WorkloadErrorSpike` | more than 20 % of stored request events failed in 10 min, and at least 10 | the same |

### 3.4 Migration

`0003` turns JSON `null` in `content` into SQL NULL (B1). Its downgrade changes nothing: both forms mean "no content", and the old code reads both. **No index is added:** detail queries use the index on `request_id`, the others the one on project and time or the one on time only, whichever PostgreSQL finds cheaper for its statistics (found in stage F: with rows stored in the order of time both cost about the same). Neither reads the whole table. The query plans are part of the evidence.

**Note, 2026-12-27 (Phase 5; closing audit F9):** the sentence "neither reads the whole table" is wrong for a wide window. A summary over 31 days that covers nearly all rows reads the whole table, and PostgreSQL is right to do so: the audit measured 0.12 s. What bounds a query is the window of 31 days, the statement timeout of 3 s and the rate limit, not the index.

### 3.5 Gaps of contract 1.0 (recorded, not changed)

- No way to say that a producer estimated a token count: every count in an event is labelled `measured`.
- No field for a cost that a provider billed.
- `cached` or `reasoning` tokens, which some providers price differently, have no field.

## 4. Threat model

**Assets:** captured content, the separation of projects, availability of ingestion, tokens. **Actors:** a holder of a valid token of another project; a local process without a token; a producer that sends hostile events. **Boundaries:** HTTP to the API; API to PostgreSQL and Redis; metrics to Prometheus and Grafana (loopback only, no content).

| # | Abuse | Mitigation | Test (file) |
|---|---|---|---|
| S1 | SQL injection through a parameter or a stored name | bound parameters only; `step` and `event_type` from fixed lists; read-only connections | `test_query_stack` |
| S2 | Reading another project's request | the project comes from the token; one 404 for "not yours" and "not there" | `test_query_api`, `test_query_stack` |
| S3 | Guessing ids by the answer | identical body and status; both cases run the same statement | `test_query_api` |
| S4 | Expensive query | window, points and groups bounded; statement timeout; 4 connections; rate limit | `test_query_api`, `test_query_stack` |
| S5 | Queries slow down ingestion | own threads, own connections | `test_query_stack` |
| S6 | One request id reused thousands of times | at most 100 events and 1 MiB of content | `test_query_stack` |
| S7 | Label explosion | labels only from fixed lists | `test_metrics` |
| S8 | Content in logs, errors, metrics, traces | canaries through every channel, capture on and off | `test_privacy_matrix` |
| S9 | Old rows with badly redacted content | redacted again on reading | `test_query_api` |
| S10 | Hostile trace link | the trace id is 32 hexadecimal digits by contract; the address comes from settings | `test_query_api` |
| S11 | Using Grafana to change something or reach other hosts | anonymous viewer, no account, provisioned read-only source, loopback | `test_observability_stack` |
| S12 | Slow or huge text in redaction | linear patterns, a time-bounded test, off the event loop | `test_redaction` |
| S13 | Timing differences reveal another project's ids | accepted: a request id is random and only a token holder can ask | none |

**Note of 2026-12-26 on S4 (closing audit F1).** The statement timeout was in place, but no test failed without it. `test_a_locked_table_ends_in_a_time_out` now needs an answer within 4.5 s, before the API's own deadline of 5 s, and no statement of the query role left running in PostgreSQL. [Kill proof](../evidence/phase-4/outputs/closeout-f1-kill-proof.txt).

There is no file or URL input, so path traversal and SSRF do not apply.

## 5. Dependencies, images, models

**New Python dependencies: none** (limit 6). Decimal arithmetic, thread pools and JSON are in the standard library; SQLAlchemy, FastAPI and prometheus-client are already pinned.

| Image | Version | Digest | Licence | Size unpacked | Purpose |
|---|---|---|---|---|---|
| `prom/prometheus` | 3.13.7 | `sha256:51c6c8c4b7866c76507995b1a16559e32ea8e96a75f77aba60d681ff40a973b9` | Apache-2.0 | 361 MB | stores metrics, evaluates rules; also supplies `promtool` for the tests |
| `grafana/grafana` | 12.4.18 | `sha256:89a5cff883122647a8e6bedd628d747264cc657c0bdedc04e9e281388bff8dcc` | AGPL-3.0 | 1.2 GB | dashboards; used unmodified as a separate service |

Both come from the vendors' own repositories on Docker Hub. The versions are from release lines that received a fix in December 2026 and have the smaller images. No vulnerability scan of the images was made. **No new model.** The AGPL applies to Grafana itself; whether that matters for a distribution is for the owner (as with the Redis licence row).

## 6. The register rows of Phase 4

All 17 are assigned. "Do now" names the stage.

| # | Row | Assignment |
|---|---|---|
| B1 | P2 audit F3, JSON null | **Do now (C):** SQL NULL for new rows, migration for old ones |
| B2 | P3 audit F1, redaction | **Do now (B)** |
| B3 | F2, lone surrogate in an answer | **Do now (E):** a malformed answer with an error event; NUL likewise, because PostgreSQL refuses it |
| B4 | F4, raw memory samples | **Do now (E):** the new script writes every sample |
| B5 | F6, two protections without a failing test | **Do now (E):** contract test of the Collector file; unit test of the retention statement |
| B6 | F7, tracestate | **Do now (E):** only `traceparent` is read |
| B7 | F8, sampler reported as KeyError | **Do now (E):** the sampler's problem is recorded first |
| B8 | F10, redaction on the event loop, enlargement | **Do now (B):** checks run in a thread of their own; an event that redaction makes larger than the limit is refused as `payload_too_large` |
| B9 | F11, reconcile and dead letters | **Do now (E):** the counts are balanced only if the dead-letter stream holds as many entries as were counted. An entry removed by hand shows as missing: the stream is never trimmed (ADR-0018 D13), so that is what an operator should see |
| B10 | Dead-letter content retention | **Do now (E):** after the same number of days the worker replaces the entry by one without content, in one transaction. An entry whose text cannot be read loses its text |
| B11 | Oversized captured content | **Do now (E):** the sample app sends the event without content and marks it `content_omitted`. The observation is kept; content is never cut in half |
| B12 | Buckets, thresholds, prices, exporters, delivery | **Do now (A):** D1, D7, D22, 3.1, 3.3 |
| B13 | Token counts in logs | **Do now (E):** whole numbers of 0 or more under exactly these names are shown: `input_tokens`, `output_tokens`, `total_tokens`, `completion_tokens`, `records_not_found`, `seconds_needed`, `threads_needed`. **Accepted as they are:** `tokens_per_second`, `tokenizer`, `session_identifier`, `password_policy_ok`, `cookie_policy`: not whole numbers, and text or a flag could be a secret |
| B14 | M9, frame name with `<` | **Do now (E):** only the known forms are shown, others become `<other>` |
| B15 | M11, nested exception groups | **Do now (E):** the logger's own exception data gets its own depth limit |
| B16 | M12, `_record` | **Do now (E):** dropped like the two names beside it |
| B17 | P4-11 criterion | **Do now (A):** [OBSERVABILITY-MEASUREMENT.md](OBSERVABILITY-MEASUREMENT.md) |

**Stale review texts (condition C3).** `questions.json` is package data; no hash or version pins the file (checked: only the corpus documents are pinned), and the `note` field is read by nothing. Only the note changes.

**Behaviour of audited code that changes (AR-10):** redaction finds more; an event enlarged beyond the limit is refused; dead letters lose content after the retention period, and at once if their project may not capture; `balanced` is stricter; `tracestate` is ignored; `content` is SQL NULL; seven names are no longer hidden in logs. Limits, retries, defaults, codes and the accept path's order do not change.

**Details settled while building (stage E):** dead letters keep content for the retention time counted from the move; 50 entries per turn of the worker loop; a dead letter whose text is not a valid event even without content loses the whole text after that time; `reconcile` reads its counters and both stream lengths in one transaction; exception groups are described down to 20 levels.

### 6.1 Rejected alternatives and reversal (added 2026-12-27, Phase 5)

The table above gave the decisions B1 to B17 without these two points. **They were written afterwards**, from the plan, the code and the evidence, not at the time of the decision.

| # | Rejected alternative, and why | Cost of reversal |
|---|---|---|
| B1 | Leaving both forms and testing for both in every query: one forgotten test counts empty content as captured | cheap: a new migration; the difference between the two old forms is gone |
| B2 | A library for finding secrets: a new dependency with rules made for source code, and the audited misses were in names, which our own patterns can cover | cheap: one module |
| B3 | Replacing the character and going on: the answer would no longer be what the model gave | cheap |
| B4 | Saving summaries only: a figure could not be checked later | cheap; samples that were not taken cannot be added |
| B5 | Relying on review: both protections had already been changeable without a failing test | cheap |
| B6 | Keeping `tracestate`: it carries text of another vendor's choice into our records, and nothing reads it | cheap: read the header again |
| B7 | Only documenting the misleading error | cheap |
| B8 | Redacting in the worker: Redis would already have written the text to disk. Truncating an enlarged event: content is never cut in half | medium: moving the step changes where text can lie |
| B9 | A tolerance for missing entries: would hide the one thing that the tool looks for | cheap |
| B10 | Trimming the stream by age: would also lose the reason and the count. No limit: content would outlive its retention time | cheap for new entries; cleared text is gone |
| B11 | Cutting the content to the limit: a half passage looks like a whole one. Dropping the event: the observation would be lost | cheap |
| B12 | Leaving the values open until a user asks: dashboards and alerts need them now | cheap: values in files; a released price catalog stays |
| B13 | Allowing every whole number under any name: an account number is a whole number too | cheap: one list |
| B14 | Escaping the name: unknown text would still reach the log | cheap |
| B15 | One shared depth limit: a deep group used up the limit of the message itself | cheap |
| B16 | Renaming the field: it holds the whole record, which must not be logged under any name | cheap |
| B17 | Asking the owner for the numbers before the run: the measurement would have waited; the criterion was committed before the first run instead | none: a criterion is not edited after the run |

## 7. Measurements

One: gate P4-11, [OBSERVABILITY-MEASUREMENT.md](OBSERVABILITY-MEASUREMENT.md), committed with this plan.

## 8. Test plan

| Level | Where | What |
|---|---|---|
| Unit | `tests/unit` | redaction shapes, labels and prices, parameters at limit-1, limit and limit+1, real exception classes, metric series, settings |
| Contract | `tests/contract` | dashboards and rules use only metrics that exist; no average called a percentile; documents against code; Collector file; Compose bounds |
| Integration (Linux CI, stub provider) | `tests/integration` | query API on real PostgreSQL, profile start, alerts, privacy matrix, outages |
| Proof | `poe proof-observability` and `poe proof-observability-live` | every gate end to end, counts written to the evidence folder |

Ids in the RTM are test function names. `scripts/check_docs.py` (`poe check-docs`, part of `poe check` and of CI) fails when the RTM names a test that does not exist, or a document gives a number that differs from the code. Random order: `DW_TEST_SEED=<n>` shuffles the tests in `tests/conftest.py`, instead of a new dependency. Isolation: every integration test once in a process of its own. Kill proofs: only for the privacy and contract rules.

## 9. Risks and limits

- **Memory.** Four more containers on a VM of about 3.8 GiB. P4-11 decides; the limits of D23 bound it.
- **The metrics of a restarted worker start at zero.** Rates survive that; totals do not. PostgreSQL has the totals.
- **Redaction stays best effort.** It knows shapes, not secrets.
- **Not verifiable here:** the human screenshot (P4-1, P3-2); vulnerabilities in the images; behaviour over days.
