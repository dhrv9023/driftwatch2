# DriftWatch: Product Requirements

- **Status:** Baseline v1.0, approved by the project owner on 2026-12-18 (Phase 0)
- **Date:** 2026-12-18 (first written 2026-12-14)
- **Authority:** this file restates the requirements of docs/ROADMAP.md as amended by accepted ADRs 0001-0016 (0009-0016 accepted by the project owner 2026-12-18). Under CLAUDE.md only an accepted ADR overrides the roadmap; this file does not override it on its own authority. The roadmap itself is not edited.

## 1. Product definition

DriftWatch is a local-first AI reliability, observability and evaluation platform. It records the execution of an AI application, evaluates output quality, detects degradation on live traffic, compares prompt/model versions against a fixed baseline, and blocks unreliable releases with a statistically-aware gate. It demonstrates that its detectors work by running controlled failure-injection experiments and reporting detection quality.

**Why it exists (interview framing):** most observability tools show that something changed; DriftWatch is built to show *whether its own detectors are right*, and to refuse to make quality claims it cannot support (judge validated against human labels, A/A-tested gate, honest unknowns).

## 2. Releases

| Release | Scope | Authority |
|---|---|---|
| **v1** | Phases 0-7 + 6A (live detectors, basic alert model), 3 UI screens (request detail, comparison, alerts), v1 hardening, load test, demo | ADR-0001, 0002, 0007 |
| **v1.1** | Classical-ML monitoring, delayed labels, ML benchmark scenarios | ADR-0003, 0007 |
| **v1.2** | Alert lifecycle, evidence graph, root-cause investigation, full UI, remaining CLI | ADR-0002, 0007 |

## 3. Feature catalogue

Feature IDs are stable labels, not an ordering; the release is given by the section a feature is listed in. The **primary phase** of each feature is in docs/PHASE_GATES.md section 4 (exactly one per feature). F-45 to F-47 were added during Phase 0 remediation (ADR-0016); F-48 and F-49 are unused. Totals: 42 v1, 5 v1.1, 5 v1.2 = 52.

### v1

| ID | Feature | Source |
|---|---|---|
| F-01 | Versioned telemetry event contract and validation | Roadmap §3.1, Phase 1 |
| F-02 | Engineering foundation: typed settings, structured logging with redaction, lint/type/test harness | Phase 1 |
| F-03 | CI for DriftWatch itself, with fixture-versus-live separation | Phase 1, §5 |
| F-04 | PostgreSQL schema and migrations for projects, versions and request observations | Phase 2 §A |
| F-05 | Versioned ingestion API (batch, limits, accepted-versus-processed semantics) | Phase 2 §B |
| F-06 | Redis Streams pipeline with AOF durability, documented loss window, no trimming of unprocessed entries | Phase 2 §C, ADR-0004 |
| F-07 | Worker: idempotent persistence, retry, pending recovery, dead letter | Phase 2 §D |
| F-08 | Python SDK minimum viable release | Phase 2 §E |
| F-09 | Docker Compose base stack (Redis, PostgreSQL, API, worker) | ADR-0008 |
| F-10 | Provider interface, Ollama adapter, embedding adapter, deterministic stub | Phase 3 §A |
| F-11 | Sample RAG application over a fixed corpus with pgvector | Phase 3 §B; corpus choice per ADR-0014 |
| F-12 | OpenTelemetry instrumentation, collector and trace-to-request correlation | Phase 3 §C-D |
| F-13 | Opt-in content capture with redaction and retention (enabled for the sample app) | §3.3, Phase 3, ADR-0001 |
| F-14 | Prometheus metrics with bounded labels and operational alert rules | Phase 4 |
| F-15 | Grafana dashboards for infrastructure and sample workload health | Phase 4 |
| F-16 | Token and cost accounting (measured / estimated / unknown) with versioned pricing catalog | Phase 4 |
| F-17 | Request summary and time-series query APIs | Phase 4 |
| F-18 | Dataset system and evaluation runner (versioned, hashed, repeat-run capable) | Phase 5 §A, §E |
| F-19 | Deterministic evaluators (retrieval relevance, citation support, answer relevance, reference correctness) | Phase 5 §B |
| F-20 | Claim-level groundedness evaluator | Phase 5 §C |
| F-21 | Local LLM judge behind the evaluator interface | Phase 5 §D |
| F-22 | Judge validation against held-out human labels with pre-registered minimum accuracy and advisory status | Phase 5 §D, ADR-0006 |
| F-23 | Immutable prompt/model/retrieval version registry | Phase 6 §A |
| F-24 | Paired comparison engine | Phase 6 §B |
| F-25 | Release policy, gate decision and artifact (JSON and Markdown) with CLI | Phase 6 §C-E |
| F-26 | Gate statistical rigour: A/A test, repeat runs, uncertainty on paired differences, inconclusive state | ADR-0005 |
| F-27 | Live latency detector (windows and baselines) | ADR-0001 |
| F-28 | Live token-usage detector | ADR-0001 |
| F-29 | Live sampled-quality detector | ADR-0001, ADR-0006 |
| F-30 | Basic alert model and read API | ADR-0002 |
| F-31 | Failure-injection scenario framework and runner | Phase 7 §A |
| F-32 | LLM-side failure scenario library (scenarios 1-6 and the no-fault control 9) | Phase 7 §B, ADR-0003 |
| F-33 | Detector benchmark metrics (TP/FP/TN/FN, precision, recall, F1, specificity, time-to-detect to first alert) and reports | Phase 7 §C-D |
| F-34 | UI: request detail screen | ADR-0007 |
| F-35 | UI: comparison screen (paired deltas, uncertainty, gate decision) | ADR-0007 |
| F-36 | UI: alerts screen (read-only list and evidence references) | ADR-0007 |
| F-37 | Reliability and security hardening pass | Phase 11 §A |
| F-38 | Load test with published methodology and raw results | Phase 11 §B |
| F-39 | One-command demo, seeded journey, README, limitations and demo recording | Phase 11 §C-E |
| F-45 | Request-detail API (usage and cost labelled measured/estimated/unknown, versions, trace link, redacted content only if captured); consumed by the UI | Phase 4; ADR-0016; needed by ADR-0007 screen F-34 |
| F-46 | Comparison API (paired deltas, intervals, A/A status, repeat count, advisory-judge status, gate decision); consumed by the UI | Phase 6; ADR-0016; needed by ADR-0007 screen F-35 |
| F-47 | CLI foundation and `health` command; the v1 CLI is `health`, `eval run`, `release check` and `benchmark run` | Roadmap Phase 10 CLI list, v1 subset; ADR-0016 |

### v1.1

| ID | Feature |
|---|---|
| F-40 | Reproducible classifier, reference profile and feature schema |
| F-41 | PSI/KS monitoring with documented binning, smoothing and multiple-testing correction |
| F-42 | Delayed-label ingestion and performance metrics with coverage |
| F-43 | Classical-ML benchmark scenarios (moved by ADR-0003: input shift, benign shift, missing/delayed labels, plus Phase 8 §D scenarios); ML detections create alerts in the Phase 6A alert model with typed non-request evidence |
| F-44 | v1.1 packaging: Compose profile, docs and demo extension |

### v1.2

| ID | Feature |
|---|---|
| F-50 | Alert lifecycle (acknowledge, resolve, reopen), grouping, cooldown, resolution notes |
| F-51 | Evidence graph and investigation API (evidence, not causal claims) |
| F-52 | Remaining UI screens (overview, requests list, evaluations, release gates, investigation, ML drift, settings) |
| F-53 | Remaining CLI commands (dataset validation, comparison, report export; the v1 commands are F-47, F-25 and F-33) |
| F-54 | v1.2 packaging and demo extension |

## 4. v1 success criteria (replaces roadmap §0 list)

Each criterion must be demonstrable with evidence defined in docs/PHASE_GATES.md. "Exactly once" means exactly once in the logical PostgreSQL record set, under at-least-once delivery.

1. A sample RAG application, using local Ollama, produces real requests and sends telemetry to DriftWatch. (F-10, F-11, F-08)
2. Events flow FastAPI → Redis Streams → workers → PostgreSQL with retries, idempotency, AOF persistence, a documented loss window, no trimming of unprocessed entries, and a passing Redis-restart-under-load test. (F-05, F-06, F-07, F-09)
3. The system exposes operational metrics to Prometheus with bounded labels and traces through OpenTelemetry. (F-12, F-14, F-15)
4. Engineers can inspect latency, token usage, estimated provider cost, prompt/model versions and selected request evidence, with measured, estimated and unknown values distinguished. (F-16, F-17, F-34, F-45)
5. RAG answers can be evaluated for groundedness against retrieved context. (F-19, F-20)
6. The LLM judge is validated against a held-out human-labelled set with a minimum accuracy fixed before testing; below it, the judge is advisory and cannot block a release. (F-21, F-22)
7. A fixed evaluation set compares a candidate with a baseline and returns a reproducible decision under a versioned policy; the gate has passed an A/A test, supports repeat runs and reports uncertainty on paired differences. (F-23 to F-26, F-35, F-46)
8. Live detectors for sampled quality, latency and token usage, with defined windows and baselines, raise alerts through the basic alert model. (F-27 to F-30, F-36)
9. Failure-injection experiments report TP, FP, TN, FN, precision, recall, F1, specificity and time-to-detect (fault start to first alert), with synthetic, fixture and live-model results separated. (F-31 to F-33)
10. Alerts link to relevant request IDs, trace IDs, prompt/model versions and detector evidence (basic linking; the evidence graph and investigation view are v1.2). (F-30, F-34, F-36)
11. The demo starts with one documented `docker compose up` workflow, with a documented local Ollama prerequisite. (F-39)
12. Tests and CI validate DriftWatch itself, not only the sample application. (F-03)
13. A load test with published methodology and raw results shows ingestion throughput and durable processing, with reconciliation. (F-38)

*Removed from v1 (now v1.1):* roadmap criterion 9 (classical-ML pipeline). *Reworded:* criterion 10 (basic linking only), 8 (live detectors added), 7 (A/A and uncertainty), 6 (pre-registered minimum).

## 5. v1 "done" checklist (replaces roadmap §8)

- [ ] A clean local setup works using documented prerequisites (home machine, and CI for the non-live parts).
- [ ] A real RAG request uses local Ollama and produces correlated telemetry.
- [ ] FastAPI → Redis Streams → worker → PostgreSQL works with retries and idempotency.
- [ ] Redis AOF is enabled, the loss window is documented, and the restart-under-load test passed with reconciled counts.
- [ ] Prometheus/Grafana show operational metrics without unbounded labels.
- [ ] OpenTelemetry traces can be followed across retrieval and generation.
- [ ] Token and cost reporting distinguishes measured, estimated and unknown values.
- [ ] Groundedness evaluation is backed by a human-labelled validation set with a pre-registered minimum accuracy; the judge is advisory if it did not meet it.
- [ ] Release gate compares a candidate against a fixed baseline and blocks a known regression, with an A/A result, repeat runs and uncertainty reported.
- [ ] Live latency, token and sampled-quality detectors raise alerts with evidence references.
- [ ] Failure injection reports TP, FP, TN, FN, precision, recall, F1 and time-to-detect.
- [ ] Request detail, comparison and alerts screens work against the real backend, with honest empty and error states.
- [ ] CI tests DriftWatch itself and distinguishes fixtures from live model inference.
- [ ] Load-test methodology and measured results are published honestly.
- [ ] `docker compose up` starts the demo stack from documented prerequisites without paid API credentials.
- [ ] A short demo recording shows a regression, an alert and a blocked release (recorded by the project owner).
- [ ] Known limitations are documented, including: no classical-ML, no alert triage, no investigation view, no benign-shift control, single-annotator labels (if so).

## 6. v1.1 and v1.2 success criteria (summary)

- **v1.1:** one reproducible classifier with PSI/KS monitoring and a multiple-testing correction; delayed-label evaluation that reports label coverage and never reports "unchanged" for missing labels; a harmful-shift scenario and a benign-shift control both reported; the ML path runs independently of the LLM pipeline.
- **v1.2:** alert lifecycle with deduplication, grouping and cooldown; investigation view that links alerts to evidence and uses "possible contributor" language; remaining UI screens and CLI commands; no duplication of Grafana panels.

## 7. Non-goals

Roadmap §0 non-goals still apply: Kubernetes, multi-tenant SaaS, RBAC, billing, many provider integrations, automated retraining or remediation, universal hallucination claims, production-scale throughput claims from a laptop, and any required paid API.

Additionally out of v1 by ADR-0007: classical-ML monitoring, alert triage workflow, evidence graph, root-cause investigation, full UI.

## 8. Cross-cutting requirements

- **Privacy:** raw prompts, responses and documents are not stored unless content capture is explicitly enabled. For v1 it is enabled for the sample app only (ADR-0001). Retention period and redaction patterns are TBD (Phase 3).
- **Honesty:** results are labelled `stub`, `fixture` or `live-model`; unknowns are never zero; skipped tests are never reported as passed.
- **Reproducibility:** datasets, model references (with digest where available), prompt versions, policies, detector parameters and seeds are recorded.
- **Local-first:** no paid API is required for any core workflow.
- **Numeric parameters:** none are fixed in Phase 0. They are listed in the TBD register in docs/PHASE_GATES.md with the phase that sets them.

## 9. Open points that need the owner's confirmation

1. The boundary of the "basic alert model" (ADR-0002).
2. The classification of Phase 7 scenarios 7, 8, 10 as the classical-ML set (ADR-0003).
3. Whether an LLM-side benign-change control should be added in Phase 7 (v1 currently has none).
4. Repository visibility, and confirmation of the default branch name (`main`, created by the owner's `git init`) (ADR-0012, Accepted).
5. Whether Python may be installed on the office laptop (ADR-0011).
