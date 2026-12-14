# DriftWatch: Phase Gates

- **Status:** Draft for project-owner approval (Phase 0)
- **Date:** 2026-12-14
- **Authority:** docs/roadmap.md as amended by accepted ADRs 0001-0008. This file restates every gate with the amendments applied. Where it differs from the roadmap, this file wins.
- **Numeric parameters:** none are invented. Every undecided value is `TBD (Phase N)` and is listed in section 6.

## 1. Gate protocol

1. **Only the approved phase is implemented.** The next phase never starts without explicit approval (CLAUDE.md).
2. **Prompt sequence per phase** (roadmap §6): A reconnaissance and plan → B implementation → C independent validation (no code changes in the first pass) → D remediation with regression tests → E closeout report.
3. **Verdicts:** PASS, PASS WITH LIMITATIONS, FAIL. A criterion that was skipped or not run is reported as `NOT RUN`, never as passed.
4. **Every criterion has an ID** (`P2-3`) and is verified by a command, a test, or an inspected artifact.

### 1.1 Evidence format

Each phase stores evidence under `docs/evidence/phase-<id>/` (created by that phase, not by Phase 0). Each evidence item records:

| Field | Meaning |
|---|---|
| Criterion ID | e.g. `P2-3` |
| Command | exact command executed |
| Exit code and output file | path to captured output; real output only |
| Result counts | passed / failed / skipped / not run |
| Kind | `stub`, `fixture` or `live-model` |
| Machine | `office`, `home` or `ci` (with hardware/OS fingerprint for `home`) |
| Revision | Git commit hash (once a repository exists) |
| Date | UTC |

Required per-phase artifacts: `completion-report.md` (roadmap §5 format), command log, test report, environment fingerprint, and a list of `NOT RUN` items with reasons. Screenshots or recordings are captured by a human or by tooling and are never fabricated; they are labelled with who captured them.

### 1.2 Release map

| Release | Phases in order |
|---|---|
| **v1** | 0 → 1 → 2 → 3 → 4 → 5 → 6 → **6A** → 7 → **10A** → **11A** |
| **v1.1** | 8 → **11B** |
| **v1.2** | 9 → **10B** → **11C** |

Dependencies that replace roadmap §7: 6A depends on 2, 3, 4, 5, 6. Phase 7 depends on 5, 6, 6A. Phase 10A depends on 4, 6, 6A. Phase 11A depends on all v1 phases. Phase 8 depends on 2 and the Phase 7 scenario framework. Phase 9 depends on 6A and 7 (and 8 for ML alerts).

## 2. Gates

Common to every gate: unit tests for new logic, documentation updated in the same phase, no future-phase work, no secrets committed or printed, Compose stack (from Phase 2) starts from clean and passes health checks.

### Phase 0: Repository audit, feasibility and architecture freeze (v1)

**Objective:** an accurate baseline and an approved design. Documentation only.

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P0-1 | Existing repository, branches, commits and working changes are accounted for | docs/BASELINE_REPORT.md with audit commands and outputs (no repository; two files) |
| P0-2 | Required tools are confirmed installed or listed as setup blockers, for each machine | docs/DEVELOPMENT_ENVIRONMENT.md; home machine marked UNVERIFIED until audited |
| P0-3 | No existing file was altered | SHA-256 of `claude.md` and `docs/roadmap.md` before and after, in BASELINE_REPORT.md |
| P0-4 | Stack and service topology are documented with rejected alternatives | ARCHITECTURE.md, ADR-0009 |
| P0-5 | Every feature maps to exactly one primary phase | section 4 of this file |
| P0-6 | Amendments A1-A8 are recorded as ADRs with reason, impact, migration path and affected gates | ADR-0001 to 0008 |
| P0-7 | No code, schema or config was created | directory listing in the completion report shows only documentation |
| P0-8 | Project owner approval is recorded | PROJECT_STATUS.md (updated when the owner approves) |

**Status:** documents written; P0-8 pending. **Do not build:** endpoints, schemas, UI, model integrations, dashboards.

### Phase 1: Repository foundation, engineering standards and shared contracts (v1)

Prerequisite actions (owner-approved at that time, ADR-0012): `git init`, case-only renames, `.gitattributes`, `.gitignore`, GitHub remote created by the owner.

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P1-1 | Clean install works from the documented instructions on the home machine and in CI | command log from a fresh checkout |
| P1-2 | Backend builds; lint and type checks pass (frontend deferred to 10A, ADR-0013) | lint/type output, exit codes |
| P1-3 | Unit tests pass, with counts reported | test report |
| P1-4 | CI fails when a deliberately broken unit test is introduced, and when a lint violation is introduced | links or logs of the two failing runs on a throwaway branch |
| P1-5 | Invalid event payloads are rejected by schema tests (missing required field, wrong type, unknown schema version, oversized attributes, content fields without capture setting) | contract test report |
| P1-6 | The contract format is language-neutral and versioned (`schema_version`) | schema files and contract tests |
| P1-7 | Typed settings validate on startup; **content capture defaults to off** | test for default; test for rejection of invalid settings |
| P1-8 | Structured logging carries correlation IDs and redacts secrets | test that a secret-like value never appears in logs |
| P1-9 | Secrets are not committed or printed by tests | secret-scan result; `.env.example` contains no real values |
| P1-10 | Python version, package manager and lockfile are chosen and pinned | ADR and lockfile |
| P1-11 | Health/readiness conventions are documented | engineering guide |

**Do not build:** ingestion, queue consumers, RAG, evaluation, drift detection, any frontend.

### Phase 2: Database foundation and event-ingestion pipeline (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P2-1 | One SDK call submits an event end-to-end and it appears exactly once in the logical PostgreSQL record set | integration test |
| P2-2 | Re-delivery is idempotent (same `event_id` delivered repeatedly yields one row) | integration test with repeat count recorded |
| P2-3 | The commit precedes the acknowledgement; kills after receive-before-commit and after commit-before-ack are both recovered | two fault-injection tests |
| P2-4 | Failed events are retried per the documented policy, then dead-lettered with a reason. **A PostgreSQL outage does not consume the retry budget or dead-letter healthy messages** | tests; policy document |
| P2-5 | Pending-entry recovery is tested | test |
| P2-6 | API semantics distinguish accepted from processed; response codes are stable | contract tests |
| P2-7 | All roadmap Phase 2 failure tests exist: Redis unavailable, PostgreSQL unavailable, worker killed before commit, killed after commit before ack, duplicate delivery, malformed event, oversized batch, exhausted retries to dead-letter | test list with results |
| P2-8 | Compose starts Redis, PostgreSQL (pgvector-capable image), API and worker from clean, with health checks and applied migrations (ADR-0008) | `docker compose up` log on home machine and CI service-container run |
| P2-9 | **Redis AOF is enabled on a named volume; the fsync policy and loss window are documented** (value TBD, Phase 2) | `CONFIG GET` output captured; documentation |
| P2-10 | **Unprocessed entries are never trimmed**: with consumers stopped and the size guard exceeded, no unacknowledged entry is removed and the API pushes back | test |
| P2-11 | **Redis restart under load** (clean and kill variants): every event accepted before the documented loss window is present exactly once in PostgreSQL; reconciliation counts balance. Load level TBD (Phase 2) | test report with reconciliation table |
| P2-12 | Migrations apply up and down on a clean database; unique `event_id`; indexes for time, project, request, trace, model, prompt queries | migration test |
| P2-13 | Size, batch and rate limits are enforced (values TBD, Phase 2); `received_at` is server-assigned; UTC throughout | tests |
| P2-14 | SDK exposes delivery failures and counters; never drops silently; buffer (if any) shuts down safely | SDK tests |
| P2-15 | Integration tests need no paid service | CI run |

**Do not build:** LLM judge, release gate, UI, classical ML.

### Phase 3: Local model gateway, sample RAG application and OpenTelemetry traces (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P3-1 | A real local RAG request completes using Ollama (`live-model`, home) | command log, response, model identity |
| P3-2 | The request produces correlated spans for retrieval and generation, visible in the trace backend | trace export/screenshot (human-captured) |
| P3-3 | The DriftWatch event carries the same request and trace identifiers | contract test |
| P3-4 | Provider failure, timeout and model-not-installed produce normalised, useful errors and an error event | stub tests, plus one live check for model-not-installed |
| P3-5 | Stub-based tests run with no model download (CI) | CI run |
| P3-6 | **Content capture is off by default and on only for the sample app** (ADR-0001); redaction runs before persistence, logging and export; retention is configured (value TBD, Phase 3) | tests for default-off, enabled path and redaction |
| P3-7 | Retrieval uses pgvector with explicit top-k and similarity configuration and versioned chunking | integration test |
| P3-8 | Corpus, licence, stable source IDs, seeded questions with expected documents and reference answers are recorded (ADR-0014) | dataset files and licence record |
| P3-9 | OTel SDK/exporter and GenAI convention versions are pinned; mapping is covered by contract tests | lockfile; tests |
| P3-10 | Compose adds the sample app, collector and trace backend; the Ollama connectivity path from containers to the host is documented and verified on a clean home-machine setup | connectivity check output |
| P3-11 | Model(s) chosen by measurement (memory, speed, structured-output ability) and recorded | measurement log |

**Do not build:** multiple cloud providers, agents, tools, complex orchestration.

### Phase 4: Operational observability: latency, usage, cost and Grafana (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P4-1 | A sample workload visibly changes Grafana metrics | human-captured screenshot plus the query used |
| P4-2 | P50/P95/P99 are derived from histogram data, not averages labelled as percentiles | query review |
| P4-3 | Token usage is never fabricated: missing provider usage is `unknown`; values are `measured`, `estimated` or `unknown` | tests |
| P4-4 | Cost is reproducible from the saved pricing-catalog version; local Ollama provider spend reports zero while local compute is shown separately | tests |
| P4-5 | Label-cardinality review passes: no request IDs, trace IDs, prompt text, user IDs or arbitrary exception text as labels | review checklist and test |
| P4-6 | Queue backlog, oldest pending age and dead-letter count are visible; operational alert rules exist for unavailability, queue growth, repeated worker failures and error spikes (thresholds TBD, Phase 4) | rule files; alert fire/clear test |
| P4-7 | Request summary and time-series APIs exist with bounded query windows | API tests |
| P4-8 | Compose adds Prometheus, Grafana and any needed exporters (list TBD, Phase 4) | clean-start log |

**Do not build:** comparison dashboard, quality claims, live detectors.

### Phase 5: Evaluation engine and human-validated groundedness (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P5-1 | Dataset format is versioned and hashed; development/calibration data is separated from held-out data | schema, hashes |
| P5-2 | Results are reproducible from dataset hash, model reference, prompt version and evaluator version | rerun comparison |
| P5-3 | Evaluators are independent components with a common contract; metrics and denominators are documented; failures and incomplete cases stay in denominators | tests, documentation |
| P5-4 | Claim-level groundedness preserves evidence, reports claim-extraction failures, and uses terminology limited to context support (no "hallucination score") | tests, documentation |
| P5-5 | **Repeat runs are supported** and recorded with seeds and sampling parameters (required by ADR-0005) | tests |
| P5-6 | **The judge's minimum accuracy is pre-registered and committed before the held-out set is scored**; the held-out file hash is in the record. Metric(s) and values TBD (Phase 5) | commit history and pre-registration file |
| P5-7 | Judge validation report: confusion matrix, precision, recall, F1, specificity, intervals where sample size allows, disagreement examples, limitations, actual sample size and class balance | report |
| P5-8 | **If the minimum is not met, the judge is flagged advisory** in the result contract and the flag is respected downstream (tested) | tests |
| P5-9 | The judge being unavailable does not break deterministic evaluation | judge-off test |
| P5-10 | Single-annotator limitation is stated unless two annotators exist; no inter-annotator claim otherwise | report text |
| P5-11 | Judge output is schema-validated; structured-output failures are surfaced, not ignored | tests |

**Do not build:** release blocking, benchmark leaderboard, live detectors.

### Phase 6: Prompt/model versioning, comparisons and CI release gate (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P6-1 | Prompt, model (with digest where available) and retrieval versions are immutable; changes create new versions | tests |
| P6-2 | Paired comparison preserves case pairing; records seeds, dataset hash, evaluator version and runtime | tests |
| P6-3 | Quality, cost and latency rules are independently testable; missing token/cost data follows the explicit policy, not zero | tests |
| P6-4 | The gate fails closed on incomplete, invalid, insufficient-sample, unknown-baseline or unverifiable-metadata runs | tests |
| P6-5 | **A/A test**: the gate run on a baseline against a repeat of itself does not report a policy regression above the tolerated false-fail rate (tolerance, repeats TBD, Phase 6) | A/A report |
| P6-6 | **Repeat runs** are used by the gate (N TBD, Phase 6) and recorded | decision artifact |
| P6-7 | **Uncertainty on paired differences** is reported for each gated metric (method and level TBD, Phase 6); resampling seeds are recorded | decision artifact |
| P6-8 | **Inconclusive** is a distinct, non-pass outcome with its own exit code (codes TBD, Phase 6) | tests |
| P6-9 | The same saved run yields the same decision under the same policy | repeat-decision test |
| P6-10 | A deliberately degraded prompt fails; a candidate within policy passes | `live-model` run on home; fixture variants in CI |
| P6-11 | JSON and Markdown decision artifacts contain identifiers, versions, deltas, intervals, thresholds, policy version, reason codes, failed cases | artifact review |
| P6-12 | CI states clearly whether a gate result came from fixtures or a real model run | CI output |
| P6-13 | Judge-derived metrics are used for gating only if the validation record is passing and matches the judge identity (ADR-0006) | tests |

**Do not build:** automatic deployment or rollback, live detectors, UI.

### Phase 6A: Live detectors and basic alert model (v1; new)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| 6A-1 | Each detector's configuration records signal, window, baseline source and selection, minimum sample, method, parameters and version (all values TBD, Phase 6A) | configuration files and tests |
| 6A-2 | Latency detector detects an injected latency increase and stays quiet on a replay of baseline traffic; both outcomes are reported with counts | `fixture` tests; `live-model` run on home |
| 6A-3 | Token-usage detector does the same for token usage, excludes `unknown` tokens and reports how many were excluded | tests |
| 6A-4 | Sampled quality detector evaluates a sample of requests that have captured content, reports sample size and evaluator version, and labels judge-derived output advisory when the judge has not passed validation | tests |
| 6A-5 | Every detector can return `insufficient_data` and `not_evaluable`; missing data is never reported as `ok` | tests |
| 6A-6 | Projects without content capture are `not_evaluable` for quality; no content is read | test |
| 6A-7 | Basic alerts store detector id/version, window, baseline reference, severity, fingerprint, `created_at` and evidence references (request, trace, prompt/model/retrieval version IDs); duplicates are suppressed while one is open | migration and API tests |
| 6A-8 | List and get alert APIs exist and are versioned | API tests |
| 6A-9 | The detector runner is not in the ingestion path; its placement is recorded (ADR) | design record |
| 6A-10 | Detector staleness is visible (heartbeat or last-run time) | test |
| 6A-11 | Compose runs the detector runner | clean-start log |

**Do not build:** alert acknowledge/resolve/reopen, grouping, cooldown, evidence graph, investigation, UI.

### Phase 7: Failure-injection framework and detector benchmark (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P7-1 | Each scenario declares: ID and version, detector under test, fault type and severity, injection point and parameters, start/end or affected range, expected behaviour, ground-truth labels, seed and repeat count, and kind (`synthetic`, `fixture`, `live-model`) | scenario files and schema validation |
| P7-2 | Scenarios 1-6 (prompt regression, retrieval degradation, weaker model, groundedness regression, token/cost increase, latency increase) and 9 (no-fault control) are implemented; 7, 8, 10 are not (ADR-0003). A deterministic degraded-stub variant is labelled separately from a genuinely weaker local model | scenario list |
| P7-3 | The unit of analysis (request, window, or scenario) is defined before metrics are computed; denominators are not mixed | methodology document |
| P7-4 | Reports give TP, FP, TN, FN, precision, recall, F1, specificity, time-to-detect distribution, alert count per scenario and missed-scenario rate | benchmark report |
| P7-5 | Time-to-detect is measured from an explicit fault-start timestamp to the `created_at` of the first alert attributable to the fault (ADR-0002) | test and report |
| P7-6 | Calibration data and held-out benchmark data are separate; thresholds are never tuned on the held-out data | split records, commit order |
| P7-7 | Seeded runs are repeated; every seed and run is recorded; sample size and uncertainty are reported | report |
| P7-8 | At least one controlled failure is caught and at least one negative control demonstrates how false alarms are measured | report |
| P7-9 | False negatives and false positives are published, not hidden; a deliberately weak detector is reported as weak (test) | report, test |
| P7-10 | Synthetic/stub results are separated from real model-backed results | report structure |
| P7-11 | The scenario schema and runner need no change to host the Phase 8 scenarios | schema review |

**Do not build:** leaderboard or superiority claims; ML scenarios.

### Phase 10A: v1 UI, three screens (v1; new)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| 10A-1 | Node toolchain pinned with lockfile; frontend lint, type, build and test run in CI (ADR-0013); contract-to-TypeScript generation works | CI run |
| 10A-2 | **Request detail:** usage, latency, model/prompt/retrieval versions, trace link, optional redacted content, measured/estimated/unknown shown distinctly | UI test |
| 10A-3 | **Comparison:** baseline versus candidate with paired deltas, uncertainty, A/A status, advisory-judge status and the gate decision | UI test |
| 10A-4 | **Alerts:** read-only list with evidence references that open request detail | UI test |
| 10A-5 | A reviewer can navigate from an alert to its request detail and trace link | UI test and manual walkthrough |
| 10A-6 | Empty, loading and failed-backend states are honest; no invented data | UI tests |
| 10A-7 | Timestamps are time-zone-aware with UTC stored; pagination and bounded windows; keyboard navigation and contrast checked | tests and checklist |
| 10A-8 | Compose adds the frontend | clean-start log |
| 10A-9 | No infrastructure chart duplicates Grafana | review |

**Do not build:** other screens, alert actions, investigation.

### Phase 11A: v1 hardening, load test and demo release (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| 11A-1 | Invalid tokens, malformed and oversized payloads, and rate limits are tested | test report |
| 11A-2 | PostgreSQL and Redis restarts with worker recovery are tested at scale, including the **Redis restart under load** from ADR-0004 with reconciliation | report |
| 11A-3 | Migrations verified from a clean database; retention and deletion of captured content verified; CORS and exposed ports reviewed | report |
| 11A-4 | Image tags and dependency lockfiles pinned; container health checks and deterministic startup order | compose file review |
| 11A-5 | Load test (matrix TBD, adjusted to the home machine) records ingestion requests/s, events accepted/s, events durably processed/s, API P50/P95/P99, worker duration, queue depth and oldest pending age, error and retry rates, dead letters, duplicate behaviour, drain time; machine, versions, payload, concurrency, duration and workers are published | load report with raw data |
| 11A-6 | "Accepted" is never reported as "processed"; reconciliation totals match | reconciliation table |
| 11A-7 | API throughput tests use synthetic events and are separated from end-to-end model tests | report structure |
| 11A-8 | Clean-start `docker compose up` works from documented prerequisites on the home machine; Windows and Ollama connectivity is documented and verified | clean-start log |
| 11A-9 | Seeded demo journey (roadmap Phase 11 §D steps 1-12) works without paid keys; at least one regression is detected, alerted and blocks a candidate | demo run log |
| 11A-10 | A failure-benchmark report includes misses and false alarms | report |
| 11A-11 | README claims match evidence; limitations documented (no ML, no triage, no investigation, no benign control) | README review |
| 11A-12 | Demo recording shows a regression, an alert and a blocked release (recorded by the owner) | recording path, labelled "captured by owner" |
| 11A-13 | No known critical data-loss, duplicate-processing or secret-exposure bug remains | defect list |

### Phase 8: Classical-ML monitoring and delayed labels (v1.1)

Roadmap Phase 8 acceptance applies unchanged, plus the moved scenarios.

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P8-1 | One reproducible classifier with model artifact, training-data hash, feature schema and reference distributions | artifacts, hashes |
| P8-2 | PSI and KS pass known-value and edge-case tests; binning, smoothing, missing-value and multiple-testing handling are documented; KS is not applied to categorical data | tests, documentation |
| P8-3 | Prediction drift is reported separately from input drift | tests |
| P8-4 | Performance metrics appear only when labels exist, with coverage and delay shown; absent labels mean "unknown", never "unchanged" | tests |
| P8-5 | Scenarios run through the Phase 7 framework: stable baseline, harmful feature shift, benign feature shift, concept drift, data-quality failure, delayed/partial labels (ADR-0003) | scenario results |
| P8-6 | A benign shift is not reported as an accuracy-degradation claim; one harmful and one benign case are both demonstrated | report |
| P8-7 | The ML path runs independently of the LLM pipeline | independent run |

**Do not build:** automated retraining, feature store.

### Phase 11B: v1.1 packaging (v1.1)
| ID | Acceptance criterion | Evidence |
|---|---|---|
| 11B-1 | ML demo is runnable from the documented workflow (profile or job) without paid keys; docs explain each signal | demo log, docs |
| 11B-2 | README and limitations updated; claims match evidence | review |

### Phase 9: Alert lifecycle, evidence graph and investigation (v1.2)

Roadmap Phase 9 acceptance applies, building on the Phase 6A alert model (additive migrations; API versioning preserved).

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P9-1 | Lifecycle (new, acknowledged, resolved), documented reopen behaviour and resolution notes with preserved history | tests |
| P9-2 | Deduplication, grouping and cooldown prevent alert storms | tests |
| P9-3 | Each alert links to detector, run/window, policy version, requests, trace IDs, prompt/model/retrieval versions and evaluator evidence; partial/missing evidence is tested | tests |
| P9-4 | Language says "possible contributor" where causality is unproven | UI/API text review |
| P9-5 | An ML alert links to affected feature, window and available labels | tests |

### Phase 10B: Remaining UI and CLI (v1.2)
| ID | Acceptance criterion | Evidence |
|---|---|---|
| 10B-1 | Overview, requests list, evaluations, release gates, investigation, ML drift and settings screens work against the real backend with honest states | UI tests |
| 10B-2 | CLI covers health, dataset validation, evaluation run, comparison, release check, benchmark run and report export | CLI tests |
| 10B-3 | A reviewer can navigate from an alert to evidence and representative requests | walkthrough |
| 10B-4 | No Grafana duplication | review |

### Phase 11C: v1.2 packaging (v1.2)
| ID | Acceptance criterion | Evidence |
|---|---|---|
| 11C-1 | Full demo journey including investigation; README and limitations updated | demo log, review |

## 3. Per-phase "do not build" summary

Phase 0 documentation only; 1 no business logic or frontend; 2 no judge, gate, UI, ML; 3 no multi-cloud or agents; 4 no comparison dashboard or quality claims; 5 no blocking or leaderboard; 6 no deployment automation; 6A no lifecycle or UI; 7 no superiority claims or ML scenarios; 10A no other screens; 8 no retraining.

## 4. Feature → primary phase (exactly one each)

| Feature | Primary phase | Supporting phases | Release |
|---|---|---|---|
| F-01 Versioned event contract and validation | 1 | 2 | v1 |
| F-02 Engineering foundation (settings, logging, harness) | 1 | all | v1 |
| F-03 CI for DriftWatch itself | 1 | 6, 10A, 11A | v1 |
| F-04 PostgreSQL schema and migrations | 2 | 3, 5, 6, 6A | v1 |
| F-05 Ingestion API | 2 | 11A | v1 |
| F-06 Redis Streams with AOF and no-trim policy | 2 | 4, 11A | v1 |
| F-07 Worker (idempotent, retry, recovery, dead letter) | 2 | 11A | v1 |
| F-08 Python SDK | 2 | 3 | v1 |
| F-09 Compose base stack | 2 | 3, 4, 6A, 10A, 11A | v1 |
| F-10 Provider interface, Ollama, stub | 3 | 5 | v1 |
| F-11 Sample RAG app | 3 | | v1 |
| F-12 OpenTelemetry and correlation | 3 | | v1 |
| F-13 Opt-in content capture and redaction | 3 | 6A, 11A | v1 |
| F-14 Prometheus metrics and operational alert rules | 4 | | v1 |
| F-15 Grafana dashboards | 4 | | v1 |
| F-16 Token and cost accounting | 4 | 6 | v1 |
| F-17 Request summary and time-series APIs | 4 | 10A | v1 |
| F-18 Dataset system and evaluation runner | 5 | 6 | v1 |
| F-19 Deterministic evaluators | 5 | 6A | v1 |
| F-20 Claim-level groundedness evaluator | 5 | 6A | v1 |
| F-21 Local LLM judge | 5 | | v1 |
| F-22 Judge validation, pre-registered minimum, advisory flag | 5 | 6, 6A | v1 |
| F-23 Immutable version registry | 6 | | v1 |
| F-24 Paired comparison engine | 6 | 10A | v1 |
| F-25 Release policy, decision artifact, CLI | 6 | 10A | v1 |
| F-26 Gate rigour: A/A, repeats, uncertainty | 6 | 5, 10A | v1 |
| F-27 Live latency detector | 6A | 7 | v1 |
| F-28 Live token-usage detector | 6A | 7 | v1 |
| F-29 Live sampled-quality detector | 6A | 7 | v1 |
| F-30 Basic alert model and API | 6A | 7, 10A, 9 | v1 |
| F-31 Failure-injection framework | 7 | 8 | v1 |
| F-32 LLM-side scenario library | 7 | | v1 |
| F-33 Benchmark metrics and reports | 7 | 8, 11A | v1 |
| F-34 UI: request detail | 10A | | v1 |
| F-35 UI: comparison | 10A | | v1 |
| F-36 UI: alerts | 10A | | v1 |
| F-37 Reliability and security hardening | 11A | | v1 |
| F-38 Load test | 11A | | v1 |
| F-39 One-command demo, README, recording | 11A | | v1 |
| F-40 Reproducible classifier and reference profile | 8 | | v1.1 |
| F-41 PSI/KS monitoring | 8 | | v1.1 |
| F-42 Delayed labels and performance metrics | 8 | | v1.1 |
| F-43 ML benchmark scenarios | 8 | 7 | v1.1 |
| F-44 v1.1 packaging | 11B | | v1.1 |
| F-50 Alert lifecycle, grouping, cooldown | 9 | | v1.2 |
| F-51 Evidence graph and investigation API | 9 | | v1.2 |
| F-52 Remaining UI screens | 10B | | v1.2 |
| F-53 Remaining CLI commands | 10B | | v1.2 |
| F-54 v1.2 packaging | 11C | | v1.2 |

Check: 39 v1 features (F-01 to F-39), 5 v1.1 features (F-40 to F-44), 5 v1.2 features (F-50 to F-54); each appears once above.

## 5. Roadmap statements superseded by accepted ADRs

| Roadmap location | Replaced by |
|---|---|
| §0 success criteria and §8 checklist | PRODUCT_REQUIREMENTS.md §4-5 (ADR-0007) |
| §7 dependency table | section 1.2 of this file (ADR-0001, 0002, 0007) |
| Phase 2 §C "bounded retention/trim" | ADR-0004 |
| Phase 6 §C-D (no repeat/uncertainty) | ADR-0005 |
| Phase 5 §D / Phase 6 §C (judge without bar) | ADR-0006 |
| Phase 7 §B items 7, 8, 10 and time-to-detect wording | ADR-0003, ADR-0002 |
| Phase 11 §C (Compose introduced last) | ADR-0008 |
| Phase 1 frontend build / CI check 7 | ADR-0013 (proposed) |

## 6. TBD register (no values invented in Phase 0)

| Parameter | Set in |
|---|---|
| Python version, package manager, lint/type tools, contract format, migration tool | Phase 1 |
| Event size, batch size, rate limits; retry count, backoff, pending-idle time; size guard for the stream | Phase 2 |
| Redis fsync policy and resulting loss window; load level for the restart test | Phase 2 |
| Worker async model; token configuration mechanism | Phase 2 |
| Model choices; chunking and top-k defaults; corpus; content retention period; redaction patterns; trace backend | Phase 3 |
| Histogram buckets; alert thresholds (queue, errors); pricing catalog entries; exporter list; alert delivery component | Phase 4 |
| Judge accuracy metric(s), minimum values, minimum held-out size, interval rule; annotation guide; actual labelled counts | Phase 5 |
| A/A tolerance and repeats; N repeats; uncertainty method and level; minimum sample; policy thresholds; exit codes | Phase 6 |
| Detector windows, baselines, methods, parameters, sample rate, severity levels; runner placement; alert fingerprint fields | Phase 6A |
| Benchmark repeats, seeds, calibration/held-out split sizes, unit of analysis, severity grid; LLM-side benign-control decision | Phase 7 |
| ML dataset design, drift thresholds, binning, correction method | Phase 8 |
| Alert statuses, grouping and cooldown parameters | Phase 9 |
| Load matrix, durations, worker counts | Phase 11A |
| Repository visibility, default branch name | Phase 1 (owner) |
