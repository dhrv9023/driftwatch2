# DriftWatch: Phase 4 Completion Report

- **Format:** roadmap section 5; evidence fields of PHASE_GATES section 1.1. **Date (UTC):** 2026-12-26.
- **Branch:** `phase-4/implementation`, from `03efd7d` (`main`, tag `phase-3-complete`). Not merged, not tagged.
- **Machines:** `home` (Windows 11 Home, about 15 GB RAM, 4 GB GPU; [PROGRESS](../../phase-4/PROGRESS.md)) and `ci`. **Kinds:** `stub`, `fixture` and `live-model`, named per item.
- **Author:** Claude, which also wrote the code. **This is not an independent validation.**
- **Gates:** none is closed. Closing them is the owner's decision.

## 1. Verdict

**Built, awaiting an independent audit and the owner's closeout.** P4-2 to P4-10 have supporting evidence, with the limits in section 10. P4-1 needs a screenshot by a person. P4-11 was measured: PASS by a criterion that the owner still has to review.

## 2. What was built

- **Metrics:** the API reads the state of the queue and the database itself; the worker counts what it stored, by the fixed lists of the contract. No label can be made up by a caller.
- **Prometheus and Grafana** in one optional profile, `observe`: four read-only dashboards, ten alert rules. The default profile is unchanged.
- **Query API:** `GET /v1/summary`, `GET /v1/timeseries`, `GET /v1/requests/{request_id}`, for the project of the token only. Every figure is `measured`, `estimated` or `unknown`.
- **Cost** from a versioned catalog, calculated on reading. Local models: provider spend 0, compute time beside it.
- **Redaction** of the shapes that audit F1 named, and the other rows of the register for this phase.
- **Tools:** `poe proof-observability`, `poe proof-observability-live`, `poe check-docs`, the P4-11 measurement.

No Python dependency was added; two images were. Contract 1.0, the error registry, CLAUDE.md, the roadmap and the decisions of earlier ADRs are unchanged; ADR-0019 has a dated addendum.

## 3. Stages

| Stage | Commit | CI run | Result |
|---|---|---|---|
| A Plan | `8bfb07e` | 51906077923 | green |
| B Redaction | `1f762e4` | 51909698462 | green |
| C Foundations | `f81746e` | 51910589963 | green |
| D Core | `52878bf` | 51913172520 | green |
| E Register rows | `b080b3d` | 51915647392 | **red**: a race in the older test S02, fixed in the next commit |
| F Proof | `1c28eb4`, `e26c8a4` | 51920062635 | green |
| G Self-review | `cdc0333` | 51925310503 | green |
| H Records | `5bc12fa` | 51927075365 | green |
| I Measurement | this commit | see the owner's final report | |

## 4. Gate matrix

"Supported" means that evidence exists. **No gate is closed.** Files are in [outputs](outputs/) and listed with their hashes in the [manifest](MANIFEST.md).

| Gate | State | Evidence | Kind |
|---|---|---|---|
| P4-1 a workload changes Grafana | **open: a person must take the screenshot.** Supported otherwise: in three rounds of five questions Grafana showed exactly the requests and tokens that PostgreSQL stored | `proof-observability-live-model.json`; query: `sum(driftwatch_workload_tokens_total{event_type="model_invocation"})` | live-model, stub |
| P4-2 percentiles from histograms | supported | `test_percentiles_come_from_histograms`; query review in [metrics.md](../../phase-4/metrics.md) | fixture |
| P4-3 usage never invented | supported | `test_a_count_is_measured_or_unknown_and_never_invented`; proof scenario "usage that nobody reported" | fixture, live-model |
| P4-4 reproducible cost, local spend 0 | supported | `test_a_priced_call_is_exact_and_reproducible`, `test_released_catalogs_are_unchanged` | fixture, live-model |
| P4-5 labels | supported | checklist in metrics.md; 2,000 made-up names: 314 series before, 314 after | fixture, stub |
| P4-6 queue visible, alerts | supported; alerts are shown, **not sent** | `test_real_alerts_fire_and_clear`, `test_the_alert_rules_pass_their_own_tests`, `test_a_real_backlog_is_visible` | fixture, stub |
| P4-7 bounded query API, 503 | supported | `test_without_postgres_the_answer_is_503_and_never_empty`; proof scenario "PostgreSQL down" | fixture, stub |
| P4-8 Compose | supported | `clean-start.txt`: ten services, healthy after 16 s, loopback only | stub |
| P4-9 request detail | supported | `test_a_project_never_sees_another`, `test_content_is_shown_only_while_the_project_may_capture`; both proofs | fixture, live-model |
| P4-10 meanings documented | supported | metrics.md; `poe check-docs` compares it with the code | fixture |
| P4-11 home re-measurement | supported: **PASS** by a delegated criterion. With all services: throughput 0.973 of the core profile, with the model 0.918; at least 2,576 MiB free in the VM and 3,501 MB in Windows. Load of seconds, idle laptop, no browser | [results.md](results.md); [criterion](../../phase-4/OBSERVABILITY-MEASUREMENT.md), committed in `8bfb07e` before any run | fixture, live-model |

**P3-2 stays open:** no Jaeger screenshot by the owner is in the repository.

## 5. Tests and commands (home)

| Command | Result |
|---|---|
| `uv run --locked poe check` | formatting, lint, types on both platforms, 11 document checks: no findings; **2,418 passed** (1,862 unit, 556 contract), none skipped |
| `uv run --locked poe test-integration` | **96 passed**, none skipped (93 before the three tests of the self-review) |
| Random order, twice; each integration test alone | [test-runs.txt](outputs/test-runs.txt), failures included |
| `poe proof` (11 scenarios), `poe proof-rag`, `poe proof-rag-live` | passed again |
| `poe proof-observability`, `-live` | passed: 38 checks with the stub, 12 with the model; counts balanced after every scenario |
| Kill proofs | 22 of 22 protections noticed: [kill-proofs.md](kill-proofs.md) |
| Own mutations | 10 of 10 killed: [self-review.md](self-review.md) |

## 6. Privacy

50 credential shapes through 16 channels ([counts](outputs/privacy-matrix.json)). **Capture on: 0 secrets anywhere**; the marker word only in the four stores that may hold content (Redis on disk, dead letters, PostgreSQL, the request detail for the project's own token). **Capture off: 0 of both, everywhere.**

The hard rule of P3-6 is lifted by a dated note in PHASE_GATES, for code from this branch onwards, under delegation. `main` stays under it until the merge.

## 7. Traceability

**79 rows: 77 verified, 2 open.** Open: P4-1 and P3-2 (screenshots by a person). Every row names a test or a proof, or says why it has none; every new test belongs to a row (`poe check-docs` enforces both).

## 8. DECISIONS FOR OWNER REVIEW

Consequences are in [PLAN.md](../../phase-4/PLAN.md) section 3.

| Id | Decision | Rejected alternative, and the reason | Reversal | RTM |
|---|---|---|---|---|
| D1 | **exporters.** None. The API's background loop reads Redis (`XLEN`, `XPENDING`, first entry, `TIME`) and PostgreSQL (size, connections) every 5 s | `postgres_exporter` and `redis_exporter`: two more images and their memory on a small machine; the limit is two new images | cheap | G6, G8, T12 |
| D2 | **gauges that cannot be read.** NaN, never the last value and never 0 | Keeping the last value: an outage would look healthy | cheap | G6 |
| D3 | **lag and age.** Lag = stream length minus pending: exact here, because the worker deletes what it acknowledges. Age = now (Redis clock) minus the time in the oldest entry's id | `XINFO GROUPS` lag: Redis reports none after deletions | cheap | G6 |
| D4 | **workload metrics.** The worker counts **stored** events: by type and status, errors by `error_type`, duration, tokens, events without a token count, time from receipt to storage | A `/metrics` endpoint in the sample app: works for one application only | cheap | R2, G1 |
| D5 | **no model or project label.** Fixed enumerations of the contract only | A capped list of model names: a caller could still fill the cap | cheap | G5, R4 |
| D6 | **labels of values.** `measured`: the event carried the number. `estimated`: DriftWatch calculated it (a total from two parts; a cost). `unknown`: missing, value null | Calling a local cost of zero "measured": nobody measured it | cheap until Phase 10A | G3, G4, G9 |
| D7 | **pricing catalog.** A JSON file in the `ingest` package, version `2026-12-26.1`, never edited after release (a test pins its hash). Entries: `ollama` and `stub` as local, provider spend 0. No paid prices | Entries for paid providers: nobody here uses one, and an unused price goes stale unnoticed | cheap | G4 |
| D8 | **when cost is computed.** On reading, with decimal arithmetic; the answer names the catalog version | Storing it with the event: see ADR-0020 | cheap | G4 |
| D9 | **local compute.** `local_compute_ms`: the model time of local calls, shown beside the zero spend, with a note that its cost is not estimated | A made-up price per second | cheap | G4 |
| D10 | **endpoints.** `GET /v1/summary`, `GET /v1/timeseries`, `GET /v1/requests/{request_id}` | `/v1/requests/summary`: `summary` is a valid request id | expensive after Phase 10A | G7, G9 |
| D11 | **windows.** `from` and `to` in the contract's time format, on `occurred_at`; default the last hour; at most 31 days. Time series: `step` is `1m`, `5m`, `1h` or `1d`, at most 500 points, empty buckets included | Free step sizes and unbounded ranges | cheap | G7 |
| D12 | **percentiles in the API.** Exact, from the stored rows (`percentile_disc`). Dashboards use `histogram_quantile` | Averages; or quantiles of quantiles | cheap | G2, G7 |
| D13 | **groups.** Summary by event type, provider and model, at most 100 groups; more sets `truncated` and makes totals of cost `unknown`. Figures of different event types are never added up | One grand total: a request event and its model call may report the same tokens twice | cheap | G7 |
| D14 | **request detail.** At most 100 events of one request, oldest first, and at most 1 MiB of content; beyond that `truncated` or `omitted`. Usage and cost come from the `model_invocation` and `retrieval` events, or from the `request` event when there are none | Pages: a request has three events; a cursor would serve only misuse | cheap | G9 |
| D15 | **pagination, sorting, filtering.** None. The only filter is `event_type` on the time series. Unknown and repeated parameters are refused | General filters: not asked for | cheap | G7 |
| D16 | **access.** The ingestion tokens. The project is the token's. With authentication disabled `project_id` is required; with a token it is refused as an unknown parameter | A separate read token: not asked for, one more secret | cheap | G9, S2 |
| D17 | **limits.** 20 queries per second per project, in process; statement timeout 3 s; 4 connections and 4 threads for queries, no queue beyond 1 s | Using the Redis rate counter: queries would spend the ingestion budget and fail with Redis | cheap | G7, AR4 |
| D18 | **errors.** Registry codes where one exists: `unauthorized` 401, `rate_limited` 429, `invalid_value`, `missing_field` and `unknown_field` 422. Otherwise a separate `error` field: `not_found` 404; `database_unavailable`, `query_timeout`, `query_busy` 503 with `Retry-After` | New registry codes: the registry is released | cheap | G7, G9 |
| D19 | **content on reading.** Only if the project is on the allowlist now; redacted again on the way out. States: `available`, `none`, `withheld`, `omitted` | Trusting what is stored: rows from before the redaction fix hold text the old patterns missed | cheap | G9, AR5 |
| D20 | **trace link.** `DRIFTWATCH_TRACE_UI_URL`, default `none`, gives `<url>/trace/<trace_id>` or "unavailable" | Asking Jaeger whether the trace exists: a call to another service for every request | cheap | G9 |
| D21 | **Grafana access.** Anonymous, read-only, loopback; no admin account is created, no login form. Update checks, analytics and plugin downloads off | A default password, or one more required secret | cheap | G1, G8 |
| D22 | **alerts.** Rules in Prometheus, thresholds in section 3.3, no Alertmanager | Alertmanager: no source names a receiver, and it would be a third image | cheap | G6 |
| D23 | **Prometheus storage.** 7 days or 512 MB, scrape every 10 s, no admin API, 256 MB memory limit; Grafana 256 MB | Default 15 days, no limits | cheap | G8 |
| D24 | **image digests (ADR-0019 D22).** The policy says to refresh once per phase. **Not done here**: every refresh pulls another image, and this phase may add two | Refreshing all six | cheap | T0 |
| B1 to B17 | The rows of the register: section 9 | in PLAN section 6 | cheap | T1 to T17 |
| P3-6 | The hard rule is lifted for this branch onwards | Waiting for the independent audit: the owner's prompt asked for the fix and the record first | cheap: a note | C1 |

**Proposed, not done, because they need the owner:**

- Registry names for `not_found`, `database_unavailable`, `query_timeout` and `query_busy`. Until then they are in a separate `error` field.
- Contract 1.1: a way for a producer to say that a token count is estimated, and a field for a cost that the provider billed.

## 9. Register rows of Phase 4

| Rows | Outcome |
|---|---|
| B1 null content, B2 redaction, B3 half characters, B4 raw samples, B5 two untested protections, B6 `tracestate`, B7 sampler reason, B8 event loop, B9 reconcile, B10 dead letters, B11 oversized content, B14 to B16 logger | done |
| B12 buckets, thresholds, prices, exporters, delivery | decided: no exporter, no delivery |
| B13 counts in logs | seven whole-number names are shown; five other names stay hidden, accepted |
| B17 criterion of P4-11 | written before any run; measured, PASS |

### Behaviour of audited code that changed

| Change | Reason |
|---|---|
| Redaction finds more; an event that it makes larger than the limit is refused | F1, F10 |
| Events are checked beside the event loop | F10 |
| Dead letters lose content after the retention time, and at once if the project may not capture | B10 |
| `reconcile` is balanced only if the dead letters are really there | F11 |
| `tracestate` is ignored; oversized content is left out and the event kept; a half character in an answer is a 502 | F7, F5, F2 |
| `content` is SQL NULL when there is none (migration 0003) | F3 |
| Seven count names are readable in logs; made-up source names are not | B13, B14 |

Limits, retries, back-pressure, defaults and codes are unchanged. Three audited tests changed, with the same assertions: S09 has a faster client, S02 waits for a fresh second, and a sample-stack test restores the setting it changes ([PROGRESS](../../phase-4/PROGRESS.md)).

## 10. Known limits

- Redaction knows shapes, not secrets. [redaction.md](../../phase-4/redaction.md) lists what it misses.
- Alerts reach nobody by themselves.
- Workload counters restart with the worker, and one killed between the commit and the count misses those events in the metrics. PostgreSQL has them.
- The query rate limit counts per API process.
- No paid provider has a price, so its cost is `unknown`.
- One status 503 of the sample application under heavy test load is not explained ([self-review](self-review.md), Open).

## 11. NOT RUN and not verified

| Item | Reason |
|---|---|
| Screenshot of Grafana (P4-1) and of Jaeger (P3-2) | a person must take them |
| A dashboard in a real browser | panels were asked through Grafana's API, not looked at |
| Vulnerability scan of the images; refresh of the six older digests (D24) | no scanner in the plan; limit of two images |
| Behaviour over days, several API processes | outside this phase; the P4-11 load lasts seconds |
| Installation on a fresh machine | only fresh clones, containers and volumes |

## 12. New rows in the register

Registered in PHASE_GATES section 6: digest refresh (S4), names of query errors (S4), contract gaps for estimated counts and billed cost (S4), the unexplained 503 (S4), alert delivery (S4), query limit with several API processes (S4).

## 13. Dated note, 2026-12-26: audit and closeout

Earlier sections that call a gate open, or the audit or the review pending, describe the state before this note.

- **Audit.** An independent closing audit of `b1e4a74` found no S1 and one S2 (F1). Its verdict was READY AFTER FURTHER REMEDIATION. **The audit report is not in the repository.** The fixes below were not audited again.
- **F1 (S2), fixed, test only.** The test of a locked table passed even without the statement timeout, because the API gives up by itself 2 s later. It now needs an answer within 4.5 s and no statement left running in PostgreSQL. [Kill proof](outputs/closeout-f1-kill-proof.txt).
- **F2, fixed, behaviour.** Some figures were partial and looked complete: `local_compute_ms` when a duration was missing or more than 100 events existed, and `duration_ms` with more than 100 events. They are now `null` ([before and after](outputs/closeout-f2-figures.txt)). **This changes what an existing endpoint answers.** Decision D25: [ADR-0020](../../ADR/0020-phase-4-decisions.md). Token totals, costs, counts, percentiles and success rates were examined and needed no change.
- **Commit and CI.** Both fixes are in `d4516fe`; CI run 51975125687 is green. Local: 2,436 unit and contract tests passed.
- **Correction to sections 5 and 7: what `poe check-docs` covers.** It does **not** validate every number in the documents. It compares ten numbers in three documents (the query API's limits, the two series counts, the retention days) and the 1 MiB limit with the code. It also compares the names of metrics and alerts, the settings table and image pins of the plan, `poe` task names, links in the README, CONTRIBUTING and the Phase 4 documents, and the tests named in the RTM. In the audit it missed 5 of 8 altered numbers: in metrics.md, results.md, the baseline report, an alert threshold and the README (F13). Found by the audit; the coverage above was read from `scripts/check_docs.py`.
- **Correction to the measurement records.** Raw samples exist **for memory only**. Throughput and latency are saved as one figure per run, so their medians can be recomputed, but not the figures of a run.
- **Correction to section 10.** Event attributes are not redacted when they are accepted (F3), and the list of missed secret forms was incomplete (F5): [redaction.md](../../phase-4/redaction.md).
- **Owner's decisions.** Phase verdict **PASS WITH LIMITATIONS**, closed by the owner. P4-1 to P4-11 and P3-2 are closed; P4-1 and P3-2 by the owner's attestation of screenshots that are kept outside the repository. ADR-0020 is accepted, D24 ratified, and the hard rule of P3-6 lifted with a caveat. Table: docs/PHASE_GATES.md, Phase 4.
- **RTM.** With the two screenshots attested, all 79 rows are verified.
- **Register.** The audit's other findings, the items it could not verify and the owner's tasks are in PHASE_GATES section 6. First task of Phase 5: the new registry version and contract 1.1.
