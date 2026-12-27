# Query API

Three read-only endpoints (gates P4-7 and P4-9). Phase 5 adds two for evaluation runs, with the same access and errors: [evaluation.md](../phase-5/evaluation.md). Decisions: [ADR-0020](../ADR/0020-phase-4-decisions.md) and [PLAN.md](PLAN.md), D6 to D20. Code: `apps/api` (`query_routes.py`, `parameters.py`, `query.py`, `answers.py`) and `packages/ingest` (`queries.py`, `pricing.py`).

| Endpoint | Answers | Parameters |
|---|---|---|
| `GET /v1/summary` | figures of a window, by event type, provider and model | `from`, `to` |
| `GET /v1/timeseries` | the same figures of one event type, in steps | `from`, `to`, `step`, `event_type` |
| `GET /v1/requests/{request_id}` | the events of one request | none |

```text
curl -H "Authorization: Bearer $TOKEN" \
  "http://127.0.0.1:8000/v1/timeseries?from=2026-01-01T12:00:00Z&to=2026-01-01T13:00:00Z&step=5m"
```

## Access

The ingestion token. The project is the token's, and it cannot be named: `project_id` is then an unknown parameter. Only with `DRIFTWATCH_AUTH_MODE=disabled` is `project_id` a parameter, and required.

A request of another project gives the same 404 as one that does not exist.

## Parameters

- `from` is included, `to` is not. Both have the form of `occurred_at` in the contract (UTC, ending in `Z` or `+00:00`; write the plus sign as `%2B`). They select by `occurred_at`, the time that the producer gave.
- Without `to` the window ends now; without `from` it starts an hour before its end. The longest window is 31 days.
- `step` is `1m` (default), `5m`, `1h` or `1d`; at most 500 points. Steps are aligned to UTC, so the first and the last can lie partly outside the window; only events inside are counted.
- `event_type` is `request` (default) or another type of the contract. Different types are never added up, because a request and its model call can report the same tokens.
- An unknown name, a repeated name, an empty value or a query string over 1,024 characters is refused.

## Figures

- **Every token count and cost has a `state`**: `measured` (the events carried it), `estimated` (DriftWatch calculated it, or the producer estimated it: contract 1.1) or `unknown` (then the value is `null`). One estimated part makes a sum `estimated`.
- **A sum is known only if every event has the number.** Otherwise `value` is `null`, `known` is the sum of the numbers that exist, and `events_without_value` says how many are missing.
- **`total_tokens`** is `estimated` when it had to be added from input and output, or when only the producer's estimate exists.
- **A billed cost** (contract 1.1) is `measured`, with the basis `provider_billed` and the currency of the event, and no catalog is asked. Costs of different currencies are never added: the total is then unknown, with the basis `mixed_currencies`. A total of billed and calculated parts is `estimated`, with the basis `provider_billed_and_catalog_price`.
- **Percentiles** are exact and come from the stored durations. The dashboards show estimates from histogram buckets, so the two can differ.
- **`cost.amount`** is text, so that no digit is lost. `basis` says why it has this value: `local_no_provider_charge`, `catalog_price`, or why it is unknown: `no_provider`, `no_price_entry`, `tokens_unknown`, `no_usage`, `too_many_groups`, `too_many_events`.
- **Cost is calculated on reading** with the catalog that `pricing.catalog_version` names. A released catalog file is never changed, so the same version gives the same cost.
- **Local models:** the provider charges nothing, so the amount is `0`. That is not the cost of the call: `local_compute_ms` is the time that local calls took. No price is put on it. It is `null` as soon as one of these calls has no duration (D25). In the summary, `duration_ms.events_without_value` says how many have none; in the request detail, each event shows its own `duration_ms`.
- The catalog has no paid provider yet, so every provider except `ollama` and `stub` has an unknown cost.
- The summary has at most 100 groups. With more, `truncated` is true and the costs by event type are unknown.

## One request

- `usage` and `cost` add up the `model_invocation` and `retrieval` events, or the `request` events if there are none of those. As in the summary, a total is `unknown` when one of these events does not report the number, and `known` is the sum of the rest: an embedding reports no output tokens, so a question to the sample application has an unknown output total, and its known part is that of the chat call. Tool calls and evaluations are listed, not counted.
- `duration_ms` is that of the `request` event, or `null` when there is none or more than one, or when `truncated` is true: an event that is not shown could be a second one.
- Model, prompt and retrieval versions are the labels that the events carried. They are not registry entries.
- `traces` has a link per trace if `DRIFTWATCH_TRACE_UI_URL` is set; otherwise the link is `unavailable`. DriftWatch does not check that the trace still exists.
- At most 100 events, oldest first. With more, `truncated` is true and the totals are unknown: usage, cost, `local_compute_ms` and `duration_ms`.
- `content_state` of each event:

| State | Meaning |
|---|---|
| `none` | nothing was captured, or retention has cleared it |
| `available` | shown in `content`, redacted when it was accepted and again now |
| `withheld` | the project is not on the capture allowlist now |
| `omitted` | content of this request over 1 MiB |

Redaction finds shapes, not secrets: [redaction.md](redaction.md).

## Errors

| Status | Body | When |
|---|---|---|
| 401 | `errors[].code` `unauthorized` | no valid token |
| 404 | `errors[].code` `not_found` | no such request for this project |
| 405 | | another method than GET |
| 422 | `errors[].code` `invalid_value`, `missing_field` or `unknown_field` | a parameter; `path` names it if its name is known |
| 429 | `errors[].code` `rate_limited`, with `Retry-After` | more than 20 queries in one second (`DRIFTWATCH_QUERY_RATE_LIMIT_PER_SECOND`) |
| 500 | `error` `internal` | a defect; the log has the type |
| 503 | `errors[].code` `database_unavailable`, with `Retry-After` | PostgreSQL cannot be reached |
| 503 | `errors[].code` `query_timeout`, with `Retry-After` | the statement ran longer than `DRIFTWATCH_QUERY_TIMEOUT_MS` (3,000) |
| 503 | `errors[].code` `query_busy`, with `Retry-After` | four queries are running and none ended within a second |

Since Phase 5 these names are codes of error registry v2, and the answer has the same `errors` list as every other refusal ([ADR-0021](../ADR/0021-phase-5-decisions.md) D1, D2). The field `error` of Phase 4 stays, with the same name in it. `internal` is not a registry code: it says that DriftWatch has a defect. No answer repeats a submitted value or an unknown name.

### Which exception becomes which answer

| Exception | Answer |
|---|---|
| `psycopg.errors.QueryCanceled` | `query_timeout` |
| `sqlalchemy.exc.TimeoutError` (no free connection) | `query_busy` |
| anything that `classify()` calls an outage: refused, reset or timed-out connections, `AdminShutdown`, `CannotConnectNow`, `TooManyConnections` | `database_unavailable` |
| no answer within the statement timeout and 2 s more | `query_timeout`, or `database_unavailable` if the readiness probe finds PostgreSQL down |
| anything else | 500 |

Queries have four threads and four read-only connections of their own, so slow queries do not hold up ingestion. The rate limit is kept in the memory of the API process; with several API processes each has its own.
