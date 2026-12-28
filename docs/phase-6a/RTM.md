# Phase 6A requirements traceability matrix

One row for each requirement. Status: `planned`, `built` (test or proof exists and passes), `open`. **No status closes a gate: only the owner does.** Decisions D1 to D28 are A6-D1 to A6-D28 of [PLAN.md](PLAN.md). Stub and fixture results say nothing about a model.

## Gates

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| G1 | PHASE_GATES, Phase 6A, 6A-1 | Each detector's configuration records signal, window, baseline source and selection, minimum sample, method, parameters and version (all values TBD, Phase 6A) **Evidence:** configuration files and tests | gate | D5-D16, PLAN 3 | planned: configuration loader and values | none | fixture | planned | decide after the audit |
| G2 | PHASE_GATES, Phase 6A, 6A-2 | Latency detector detects an increase and stays quiet on a replay of baseline traffic; both outcomes are reported with counts. **The increase is created by 6A's own minimal fixture or replay injection (a replayed dataset with recorded durations scaled); it uses neither the Phase 7 scenario schema nor its runner** **Evidence:** `fixture` tests; `live-model` run on home limited to "quiet on real baseline traffic" | gate | D9, D11, D27 | planned: latency detector, replay, sweep | sweep; I2 | fixture, live-model | planned | decide after the audit |
| G3 | PHASE_GATES, Phase 6A, 6A-3 | Token-usage detector does the same for token usage (same 6A-owned replay injection), excludes `unknown` tokens and reports how many were excluded **Evidence:** tests | gate | D10, D11, D27 | planned: token detectors, unknown and estimated counts, sweep | sweep; I2 | fixture, live-model | planned | decide after the audit |
| G4 | PHASE_GATES, Phase 6A, 6A-4 | Sampled quality detector evaluates a sample of requests that have captured content, reports sample size and evaluator version, and labels judge-derived output advisory when the judge has not passed validation **Evidence:** tests | gate | D12-D14 | planned: sample, evaluator version, judge standing | sweep; I2 | fixture, live-model | planned | decide after the audit |
| G5 | PHASE_GATES, Phase 6A, 6A-5 | Every detector can return `insufficient_data` and `not_evaluable`; missing data is never reported as `ok` **Evidence:** tests | gate | D4, PLAN 4 | planned: every state, none ok for missing data | poe proof-detection | fixture, stub | planned | decide after the audit |
| G6 | PHASE_GATES, Phase 6A, 6A-6 | Projects without content capture are `not_evaluable` for quality; no content is read **Evidence:** test | gate | D12, PLAN 4 | planned: statements issued; a role that cannot read content | poe proof-detection | stub | planned | decide after the audit |
| G7 | PHASE_GATES, Phase 6A, 6A-7 | Basic alerts store detector id/version, window, baseline reference, severity, fingerprint, `created_at` and **typed** evidence references (v1 types: request, trace, prompt/model/retrieval version IDs, detector evidence payload). The reference type is extensible so non-request evidence can be added additively (used by Phase 8); duplicates are suppressed while one is open **Evidence:** migration and API tests | gate | D2, D3, D16-D22 | planned: migration, store, suppression, references | poe proof-detection | stub | planned | decide after the audit |
| G8 | PHASE_GATES, Phase 6A, 6A-8 | List and get alert APIs exist and are versioned **Evidence:** API tests | gate | D23 | planned: list and get | poe proof-detection | stub | planned | decide after the audit |
| G9 | PHASE_GATES, Phase 6A, 6A-9 | The detector runner is not in the ingestion path; its placement is recorded (ADR) **Evidence:** design record | gate | D25 | planned: imports of runner, API and worker | ADR-0023 | fixture | planned | decide after the audit |
| G10 | PHASE_GATES, Phase 6A, 6A-10 | Detector staleness is visible (heartbeat or last-run time) **Evidence:** test | gate | D24 | planned: status API, metric | I3 | stub, live-model | planned | decide after the audit |
| G11 | PHASE_GATES, Phase 6A, 6A-11 | Compose runs the detector runner **Evidence:** clean-start log | gate | D25, PREREGISTRATION 5 | planned: service starts with the stack | clean-start log; I1 | stub, live-model | planned | decide after the audit |
| G12 | PHASE_GATES, Phase 6A | **Do not build:** alert acknowledge/resolve/reopen, grouping, cooldown, evidence graph, investigation, UI. | exclusion | PLAN 1 | planned: no writing route, no state change in the store | none | fixture | planned | none |

## Features

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| F27 | PRODUCT_REQUIREMENTS, F-27 | Live latency detector (windows and baselines) | feature | D9, D11 | planned: the tests of the gate | poe proof-detection | stub | planned | none |
| F28 | PRODUCT_REQUIREMENTS, F-28 | Live token-usage detector | feature | D10, D11 | planned: the tests of the gate | poe proof-detection | stub | planned | none |
| F29 | PRODUCT_REQUIREMENTS, F-29 | Live sampled-quality detector | feature | D12-D14 | planned: the tests of the gate | poe proof-detection | stub | planned | none |
| F30 | PRODUCT_REQUIREMENTS, F-30 | Basic alert model and read API | feature | D16-D23 | planned: the tests of the gate | poe proof-detection | stub | planned | none |

## Architecture

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| W1 | ARCHITECTURE 3.4 | Persisted observations → windowed comparison against the declared baseline → detection state (`ok`, `detected`, `insufficient_data`, `not_evaluable`) → on `detected`, a basic alert with evidence references. The quality detector draws a sample of requests that have captured content, evaluates them, and labels judge-derived output advisory if the judge has not passed validation (ADR-0006). | design | PLAN 2 | planned: runner end to end | poe proof-detection | stub | planned | none |
| W2 | ARCHITECTURE 5, Redis | Existing PostgreSQL data stays queryable; no new data arrives, so detectors report `insufficient_data` rather than `ok` | failure | PLAN 5 | planned: windows without events | poe proof-detection | stub | planned | none |
| W3 | ARCHITECTURE 5, PostgreSQL unavailable | Detectors, evaluation runs and the UI cannot read or write; they fail visibly, not as "healthy" | failure | PLAN 5 | planned: outage of the database | poe proof-detection | stub | planned | none |
| W4 | ARCHITECTURE 5, Worker down or killed | Data freshness decreases; detectors report `insufficient_data` if the window lacks data | failure | PLAN 5 | planned: worker killed, late events | poe proof-detection | stub | planned | none |
| W5 | ARCHITECTURE 5, Ollama unavailable | Evaluation runs mark affected cases **incomplete** (kept in denominators). Judge unavailable: deterministic evaluators continue, judge results are `unavailable`; the quality detector falls back to deterministic-only or reports `not_evaluable`; the gate fails closed if the policy requires judge metrics | failure | PLAN 5 | planned: failed requests | poe proof-detection | stub | planned | none |
| W6 | ARCHITECTURE 5, Detector runner down | No new detections; UI shows last-detection time so silence is visible | failure | PLAN 5 | planned: stale runner | poe proof-detection | stub | planned | none |
| W7 | ARCHITECTURE 5, Detector runner down | Heartbeat metric and "detector stale" signal (TBD, Phase 6A) | failure | PLAN 5 | planned: heartbeat metric and signal | poe proof-detection | stub | planned | none |
| W8 | ARCHITECTURE 2, Detector runner | Live latency, token and sampled-quality detectors with declared windows and baselines; writes detections and alerts. Placement (worker role or separate service) TBD (Phase 6A) **Must not:** Run in the ingestion request path; report missing data as healthy | design | PLAN 2 | planned: imports, store | ADR-0023 | fixture | planned | none |
| W9 | ARCHITECTURE 2, Alert store (basic) | Alert records with fingerprint, typed evidence references (extensible so Phase 8 ML alerts can reference features, windows and labels), duplicate suppression, read API (ADR-0002) **Must not:** Implement lifecycle transitions (v1.2) | design | PLAN 2 | planned: imports, store | ADR-0023 | fixture | planned | none |

## Decisions

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| A1 | ADR-0001, decision 2 | Phase 6A builds three detectors over data already persisted by Phases 2-4: - **Sampled quality detector:** evaluates a sample of live requests with the Phase 5 evaluators and compares against a baseline. - **Latency detector:** detects a shift in the latency distribution against a baseline. - **Token-usage detector:** detects a shift in input/output token usage against a baseline. | decision | D9-D12 | planned: the three detectors | none | fixture | planned | none |
| A2 | ADR-0001, decision 3 | Every detector must declare, in a versioned and recorded configuration: signal, window definition, baseline definition (source and selection rule), minimum sample, method, parameters and detector version. **All numeric values are TBD and are set in Phase 6A** (not in this ADR). | decision | D15 | planned: declared configuration | none | fixture | planned | none |
| A3 | ADR-0001, decision 4 | Every detector must be able to report four distinct states: `ok`, `detected`, `insufficient_data`, `not_evaluable` (names indicative). Missing data is never reported as healthy. | decision | D4 | planned: four states | none | fixture | planned | none |
| A4 | ADR-0001, decision 5 | **Content capture** is enabled explicitly, per project, for the **sample app only**, and only where the quality detector needs it. Default stays off (CLAUDE.md, roadmap principle 11). A project without capture yields `not_evaluable` for the quality detector. | decision | D12 | planned: capture off | none | fixture | planned | none |
| A5 | ADR-0001, decision 6 | Unknown token counts and unknown durations are excluded and counted, never treated as zero (roadmap §3.1, Phase 4). | decision | D9, D10 | planned: excluded and counted | none | fixture | planned | none |
| A6 | ADR-0001, decision 7 | The quality detector may use the LLM judge only if the judge has passed its pre-registered minimum accuracy (ADR-0006). Otherwise judge-based output is labelled **advisory**; deterministic evaluators continue to work. | decision | D14 | planned: judge standing | none | fixture | planned | none |
| A7 | ADR-0001, decision 8 | Detector output feeds the basic alert model (ADR-0002). Detectors and Prometheus operational alerts (Phase 4) stay separate: Prometheus covers infrastructure, detectors cover model behaviour. | decision | D24 | planned: no Prometheus rule for a detector | none | fixture | planned | none |
| A8 | ADR-0002, decision 2 | **In scope (v1):** - An alert record created by a detector, carrying: detector id and version, window, baseline reference, severity (levels TBD, Phase 6A), a deduplication fingerprint, `created_at`, and evidence references (request IDs, trace IDs, prompt/model/retrieval version IDs, detector evidence payload). - Suppression of duplicate alerts with the same fingerprint while one is open, so "alert count per scenario" (Phase 7) is meaningful. - Read APIs: list and get by id. | decision | D16-D23 | planned: alert record, suppression, APIs | none | fixture | planned | none |
| A9 | ADR-0002, decision 3 | **Out of scope (moved to Phase 9, v1.2):** acknowledge/resolve/reopen transitions, grouping, cooldown rules, resolution notes, the evidence graph and the investigation API. | decision | PLAN 1 | planned: nothing of a lifecycle | none | fixture | planned | none |
| A10 | ADR-0002, decision 4 | Time-to-detect is measured from an explicit fault-start timestamp to the `created_at` of the first alert attributable to the injected fault. | decision | D20 | planned: created_at from the clock of the database | none | fixture | planned | none |
| A11 | ADR-0002, decision 5 | Phase 4 Prometheus operational alerts remain a separate mechanism for infrastructure. | decision | D24 | planned: two mechanisms | none | fixture | planned | none |
| A12 | ADR-0011, amendment | The Compose profile of the detector runner is decided with a measurement. | decision | PREREGISTRATION 5 | planned: decision rule of the measurement | I1 | live-model | planned | none |
| A13 | ADR-0016 (paraphrase) | The increase for 6A-2 and 6A-3 is made by 6A itself; neither the Phase 7 scenario schema nor its runner is used. | decision | D27 | planned: replay helper | none | fixture | planned | none |

## Register

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| J1 | PHASE_GATES 6 | Detector windows, baselines, methods, parameters, sample rate, severity levels; runner placement; alert fingerprint fields | register | PREREGISTRATION 1 | planned: values equal the pre-registered ones | none | fixture | planned | none |
| J2 | PHASE_GATES 6 | Compose profile membership of the detector runner (ADR-0011 amendment, decided with a measurement) | register | PREREGISTRATION 5 | planned: decision rule | none | fixture | planned | none |
| J3 | PHASE_GATES 6 | Phase 4 backlog, builder report (S4). Operational alerts are shown in Prometheus and Grafana and sent to nobody; no source names a receiver (ADR-0020 D22) | register | deferred | none: deferred | none | fixture | deferred: Phase 11A | decide whether alerts are sent to anybody |
| J4 | PHASE_GATES 6 | Phase 5 backlog, builder report (S4). With a time limit of 2 s or less, an Ollama that is not running is reported as `timeout` on Windows, not as `unavailable` | register | packages/providers | planned: a refused and a slow connection | none | fixture | planned | none |

## Conditions

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| C1 | owner's prompt for Phase 6A, 1.6 (paraphrase) | The judge is advisory; its record is read at every evaluation; its output is never the basis for `detected`; it is not run. | rule | D14 | planned: see AR rows | none | fixture | planned | none |
| C2 | owner's prompt for Phase 6A, 1.6 (paraphrase) | Released files stay byte-identical; no change of the event contract; new error codes only in a new registry file. | rule | D28 | planned: see AR rows | none | fixture | planned | none |
| C3 | owner's prompt for Phase 6A, 1.6 (paraphrase) | Every register row that names Phase 6A is assigned. | rule | PLAN 6 | planned: see AR rows | none | fixture | planned | none |
| C4 | owner's prompt for Phase 6A, 1.6 (paraphrase) | Phases 2 to 6 keep their behaviour; the held-out set, labels, ledger and recorded results are not touched. | rule | PLAN 10 | planned: see AR rows | none | fixture | planned | none |
| C5 | owner's prompt for Phase 6A, 1.6 (paraphrase) | Results with q21 to q40 or machine-written items say so; no claim label or judge data for tuning; calibration and evaluation data are kept apart. | rule | PREREGISTRATION | planned: see AR rows | none | fixture | planned | none |
| C6 | owner's prompt for Phase 6A, 1.6 (paraphrase) | AR-1 to AR-20 stay binding; AR-21 to AR-26 are added. | rule | PLAN 7 | planned: see AR rows | none | fixture | planned | none |
| C7 | owner's prompt for Phase 6A, 1.6 (paraphrase) | The owner closes gates. | rule | none | planned: see AR rows | none | fixture | planned | none |

## Rules

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| AR-1 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Boundary tests at limit-1, limit, limit+1 through the real interface. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-2 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Error mappings tested with the real exception classes of the libraries. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-3 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Hostile-input timing: bounded at maximum size. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-4 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Every new path, store, report and response has an explicit bound. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-5 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Privacy channel matrix with canaries made at run time. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-6 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Every new setting has a safe default, fails startup closed and never echoes a value. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-7 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Every error mapping and branch is reached through the real path. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-8 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Every number in a document matches the facts source, code or output. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-9 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Procedure and criterion committed before the first run; every run listed. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-10 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Behavioural changes to audited code are listed and tested. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-11 | owner's prompt for Phase 6, part 4, kept by Phase 6A | No leftovers; the whole integration suite passes in three random orders and each test alone. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-12 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Every persisted step has an answer to being killed. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-13 | owner's prompt for Phase 6, part 4, kept by Phase 6A | README, CONTRIBUTING and API examples work from a fresh clone. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-14 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Resource and quality claims state load, duration, machine and noise. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-15 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Every guard of a record is backed by committed, checkable state; its limits are documented. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-16 | owner's prompt for Phase 6, part 4, kept by Phase 6A | The document check covers figures, gate states and the judge status of Phase 6 documents. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-17 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Every threshold comparison has tests on both sides, and a mutation of it is caught. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-18 | owner's prompt for Phase 6, part 4, kept by Phase 6A | No writer of files overwrites anything outside its own output. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-19 | owner's prompt for Phase 6, part 4, kept by Phase 6A | Tests are independent of order and of each other. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-20 | owner's prompt for Phase 6, part 4, kept by Phase 6A | AI-written data, mechanical items, overlaps and shared passages are disclosed with every result. | rule | tests | planned: assigned with the code | none | fixture | planned | none |
| AR-21 | owner's prompt for Phase 6A, 1.6 (paraphrase) | New tables follow the pattern of application role and owner role; the application role has only the rights each table needs. | rule | PLAN 7 | planned: assigned with the code | none | fixture | planned | none |
| AR-22 | owner's prompt for Phase 6A, 1.6 (paraphrase) | Every stored record that a decision rests on is covered by a hash over the whole record and verified when it is read. | rule | PLAN 7 | planned: assigned with the code | none | fixture | planned | none |
| AR-23 | owner's prompt for Phase 6A, 1.6 (paraphrase) | Thresholds are checked against the effects they must detect by a sweep before any live run. | rule | PLAN 7 | planned: assigned with the code | none | fixture | planned | none |
| AR-24 | owner's prompt for Phase 6A, 1.6 (paraphrase) | The document check covers the figures, gate states and judge status of Phase 6A; at least 45 false statements in at least 9 categories are all caught. | rule | PLAN 7 | planned: assigned with the code | none | fixture | planned | none |
| AR-25 | owner's prompt for Phase 6A, 1.6 (paraphrase) | The whole unit, contract and integration suites run before every push that changes code, migrations, Compose or schemas. | rule | PLAN 7 | planned: assigned with the code | none | fixture | planned | none |
| AR-26 | owner's prompt for Phase 6A, 1.6 (paraphrase) | No live trial of variants; parameters are pre-registered and run once. | rule | PLAN 7 | planned: assigned with the code | none | fixture | planned | none |

## Not in scope

| What | Where it belongs |
|---|---|
| Acknowledge, resolve, reopen, grouping, cooldown, evidence graph, investigation | ADR-0002 item 3; Phase 9 |
| Alerts screen | F-47; Phase 10A |
| Benchmark, scenario schema and runner | Phase 7; ADR-0016 |
| ML drift and references that are not requests | Phase 8, P8-8 |
| Sending alerts to somebody | J3 |
