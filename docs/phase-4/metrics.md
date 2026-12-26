# Metrics: meaning and limits

Gate P4-10. The API (`:8000/metrics`) and the worker (`:9101/metrics`) publish them; the optional profile `observe` adds Prometheus and Grafana:

```text
docker compose --profile observe up --build --wait
```

Grafana is on `http://127.0.0.1:3000` (read-only, no login), Prometheus on `http://127.0.0.1:9090`. Decisions: [ADR-0020](../ADR/0020-phase-4-decisions.md) and [PLAN.md](PLAN.md), D1 to D5 and D21 to D23.

## API

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `driftwatch_api_requests_total` | counter | `endpoint`, `status_class` | HTTP requests. `/metrics` and unknown paths are `other` |
| `driftwatch_api_request_duration_seconds` | histogram | `endpoint` | time until the answer was sent |
| `driftwatch_events_total` | counter | `outcome` | events `queued` (written to Redis, not yet stored) or `rejected` one by one |
| `driftwatch_events_rejected_total` | counter | `code` | refusals by registry code; one event can have several |
| `driftwatch_queue_depth` | gauge | | entries in the stream at the last ingestion request; `driftwatch_stream_entries` is newer |
| `driftwatch_backpressure_active` | gauge | | 1 if the last ingestion request was refused because the queue is full |
| `driftwatch_dependency_up` | gauge | `dependency` | 1 if `redis` or `postgres` answered the last check |
| `driftwatch_query_failures_total` | counter | `reason` | queries answered with 503 |
| `driftwatch_stream_entries` | gauge | | entries that no worker has acknowledged |
| `driftwatch_stream_undelivered_entries` | gauge | | of these, not yet delivered to a worker: the consumer lag |
| `driftwatch_stream_pending_entries` | gauge | | of these, delivered and not acknowledged |
| `driftwatch_stream_oldest_entry_age_seconds` | gauge | | time since the oldest entry was accepted, by the clock of Redis |
| `driftwatch_dead_letter_entries` | gauge | | entries in the dead-letter stream |
| `driftwatch_database_size_bytes` | gauge | | the whole database |
| `driftwatch_database_connections` | gauge | | connections to it, the one that asks included |

## Worker

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `driftwatch_worker_entries_total` | counter | `result` | entries `persisted`, `duplicate`, `retried` or `dead_lettered` |
| `driftwatch_worker_dead_letter_total` | counter | `reason` | dead letters by registry code |
| `driftwatch_worker_failures_total` | counter | `class` | `transient` (outage, conflict) or `message_specific` (this event) |
| `driftwatch_worker_pending_entries` | gauge | | pending entries as the worker saw them after its last step |
| `driftwatch_worker_oldest_pending_age_seconds` | gauge | | time since the oldest pending entry was last delivered |
| `driftwatch_worker_batch_duration_seconds` | histogram | | time to store and acknowledge one batch |
| `driftwatch_database_failures_total` | counter | `kind` | failed attempts to store: `outage`, `conflict`, `duplicate`, `constraint`, `other` |
| `driftwatch_ingest_delay_seconds` | histogram | | from receipt at the API to storage in PostgreSQL |
| `driftwatch_workload_events_total` | counter | `event_type`, `status` | stored events |
| `driftwatch_workload_errors_total` | counter | `error_type` | stored events that carry an error type |
| `driftwatch_workload_duration_seconds` | histogram | `event_type` | the duration that the event reports |
| `driftwatch_workload_tokens_total` | counter | `event_type`, `direction` | tokens that events report |
| `driftwatch_workload_unknown_tokens_total` | counter | `event_type`, `direction` | events that do not report this count |

## Limits

- **A gap means "not known".** A gauge that could not be read is `NaN`, never the last value and never zero. Before the first reading it is `NaN` as well.
- **Gauges are at most 5 s old** when Prometheus reads them, which it does every 10 s. Shorter peaks can be missed.
- **Percentiles in the dashboards are estimates.** `histogram_quantile` interpolates inside a bucket, so the result is as accurate as the bucket is wide, and it cannot be above the last bucket (10 s for requests and batches, 120 s for the workload, 600 s for the delay). Exact percentiles of stored events: [query API](query-api.md).
- **`increase()` is extrapolated**, so a panel can show 29.7 events instead of 30.
- **Counters start at zero with the process.** Rates survive a restart, totals do not. PostgreSQL has the totals.
- **The workload metrics count stored events once.** A duplicate is not counted again. If the worker is killed between the commit and the count, the event is stored and missing here.
- **The delay compares two clocks**, that of the API and that of the worker. A negative delay is counted as zero.
- **A token count that is missing is not zero.** It is counted in `driftwatch_workload_unknown_tokens_total`, and the token rate is then too low.
- **The producer decides what it reports.** Durations, statuses and token counts are not checked against anything.
- **Prometheus keeps 7 days or 512 MB**, whichever comes first. Grafana keeps nothing.

## Alerts

Ten rules in `infra/prometheus-rules.yaml`; the thresholds and their reasons are in [PLAN.md](PLAN.md), section 3.3. They are visible in Prometheus under "Alerts" and **are not sent to anyone**: there is no Alertmanager. `promtool` tests that each rule fires and stays silent at its limit.

`ApiDown` hides the queue figures, because the API reads them. `QueueNearLimit` is set for the default limit of 100,000 entries; change it together with `DRIFTWATCH_STREAM_MAX_ENTRIES`.

## Review of the percentile queries (P4-2)

Every percentile in a dashboard has this form, with 0.5, 0.95 or 0.99:

```text
histogram_quantile(0.95, sum by (le) (rate(<metric>_bucket{<labels>}[5m])))
```

`test_percentiles_come_from_histograms` fails for any other form, for an average, and for a legend that does not match the quantile.

## Review of the labels (P4-5)

| Question | Answer |
|---|---|
| Does a label hold a request, trace, event, user or project id? | No |
| Does a label hold prompt text, a model name or an exception text? | No. An exception becomes one of five kinds |
| Can a caller create a label value? | No. Paths become one of 8 names; types, statuses and codes are lists of the contract |
| How many series can there be? | At most 167 from the API and 174 from the worker, `_created` series not counted |
| What enforces it? | `test_metrics.py`: names, list sizes and the maximum of each metric |
