# DriftWatch: Architecture

- **Status:** Baseline v1.0, approved by the project owner on 2026-12-18 (Phase 0). Nothing described here is implemented.
- **Date:** 2026-12-18 (first written 2026-12-14)
- **Authority:** docs/ROADMAP.md §2-3 as amended by accepted ADRs 0001-0016 (0009-0016 accepted by the project owner 2026-12-18). This file does not override the roadmap on its own authority.
- **Rule:** no schema, application configuration or code exists yet (the only non-documentation files are the repository-hygiene files of ADR-0012). Entities below are conceptual; the schemas are created in Phases 1-2.

## 1. Service boundaries

| Component | Responsibility | Must not | Phase | Release |
|---|---|---|---|---|
| **Sample RAG app** | Generates realistic RAG requests over a fixed corpus; emits telemetry through the SDK. A customer-style workload, not DriftWatch core | Contain provider-specific branching; write to DriftWatch tables | 3 | v1 |
| **Python SDK** | Builds validated event envelopes; sends batches; exposes delivery failures and counters | Contain database or queue logic; drop events silently | 2 | v1 |
| **Ingestion API (FastAPI)** | Validates, checks the local project token, applies size/rate/batch limits, assigns `received_at`, appends to the stream. Returns "accepted", never "processed" | Run evaluation; depend on PostgreSQL in the accept path (ADR-0009) | 2 | v1 |
| **Redis Streams** | Durable (AOF) at-least-once queue with a consumer group, dead-letter stream and back-pressure (ADR-0004) | Trim unprocessed entries | 2 | v1 |
| **Worker** | Re-validates, normalises, persists transactionally, acknowledges only after commit, retries, reclaims pending entries, dead-letters poison messages | Acknowledge before commit; count infrastructure outages as poison (ADR-0015) | 2 | v1 |
| **PostgreSQL (+pgvector)** | System of record: projects, versions, observations, evaluations, policies, decisions, detections, alerts, benchmark evidence; vectors for the sample RAG | Store raw content unless capture is on; store per-sample metrics that belong in Prometheus | 2 (3 for vectors) | v1 |
| **Provider gateway** | `ModelProvider` interface: Ollama adapter, embeddings, deterministic stub; normalised errors and usage (ADR-0010) | Be imported by core packages in an optional-provider form | 3 | v1 |
| **OTel Collector + trace backend** | Receive and export traces; the GenAI mapping sits behind an internal adapter | Carry raw content unless capture is on and redacted | 3 | v1 |
| **Prometheus + Grafana** | Infrastructure and service health with bounded labels only | Hold request-level identifiers or content | 4 | v1 |
| **Evaluation engine** | Dataset runner, deterministic evaluators, claim-level groundedness, optional judge with advisory flag | Treat judge output as ground truth | 5 | v1 |
| **Registry and release gate** | Immutable prompt/model/retrieval versions; paired comparison; policy decision with A/A, repeats and uncertainty; JSON and Markdown artifacts; CLI | Pass when incomplete, invalid or inconclusive | 6 | v1 |
| **Detector runner** | Live latency, token and sampled-quality detectors with declared windows and baselines; writes detections and alerts. Placement (worker role or separate service) TBD (Phase 6A) | Run in the ingestion request path; report missing data as healthy | 6A | v1 |
| **Alert store (basic)** | Alert records with fingerprint, typed evidence references (extensible so Phase 8 ML alerts can reference features, windows and labels), duplicate suppression, read API (ADR-0002) | Implement lifecycle transitions (v1.2) | 6A (extended in 8) | v1 |
| **Benchmark harness** | Scenario schema, runner and metrics for failure injection; separates stub/fixture/live-model results | Tune thresholds on the held-out benchmark | 7 | v1 |
| **Backend query API** | Request summary and time series (F-17) and request detail (F-45) from Phase 4; comparison (F-46) from Phase 6; alerts read API (F-30) from Phase 6A. The UI and CLI consume these; Phase 10A adds no endpoints | Duplicate Grafana panels | 4, 6, 6A | v1 |
| **Web UI** | v1: request detail, comparison, alerts (read-only). v1.2: remaining screens | Present estimates as measurements | 10A, 10B | v1 / v1.2 |
| **ML monitoring pipeline** | PSI/KS, delayed labels, ML scenarios; independent of the LLM pipeline | Share evaluation code paths with the LLM judge | 8 | v1.1 |
| **Alert lifecycle and investigation** | Ack/resolve/reopen, grouping, cooldown, evidence graph | Claim causality | 9 | v1.2 |

## 2. Diagram

```mermaid
flowchart LR
  subgraph WL["Customer-style workload"]
    RAG["Sample RAG app (P3)"]
    SDK["Python SDK (P2)"]
    RAG --> SDK
  end

  OLL["Ollama on host (P3)"]
  RAG -->|"generate / embed via ModelProvider"| OLL

  subgraph CORE["DriftWatch core"]
    API["Ingestion API (P2)"]
    RS[("Redis Streams, AOF (P2)")]
    DLQ[("Dead-letter stream (P2)")]
    WRK["Worker (P2)"]
    PG[("PostgreSQL + pgvector (P2)")]
    DET["Detector runner (P6A)"]
    EVAL["Evaluation engine + judge (P5)"]
    GATE["Registry + release gate (P6)"]
    BENCH["Benchmark harness (P7)"]
    QAPI["Query API (P4, P6, P6A)"]
    API --> RS
    RS --> WRK
    WRK --> PG
    RS -.->|"exhausted retries"| DLQ
    PG --> DET
    DET -->|"detections, basic alerts"| PG
    PG --> EVAL
    EVAL --> PG
    PG --> GATE
    GATE --> PG
    BENCH -->|"injects faults, reads alerts"| DET
    PG --> QAPI
  end

  SDK -->|"HTTP batch (local only)"| API
  EVAL -->|"judge calls"| OLL
  GATE -->|"live eval runs"| OLL

  subgraph OBS["Operations observability"]
    PROM["Prometheus (P4)"]
    GRAF["Grafana (P4)"]
    OTEL["OTel Collector (P3)"]
    TRACE["Trace backend (P3)"]
    PROM --> GRAF
    OTEL --> TRACE
  end

  API -.->|"metrics"| PROM
  WRK -.->|"metrics"| PROM
  RS -.->|"queue metrics"| PROM
  RAG -.->|"spans"| OTEL
  API -.->|"spans"| OTEL

  UI["Web UI: 3 screens (P10A)"] --> QAPI
  CLI["CLI: health, eval run (P5); release check (P6); benchmark run (P7)"] --> GATE
```

Solid arrows are data flow; dashed arrows are metrics, spans or failure routes. The diagram shows the v1 target; the v1.1 ML pipeline and v1.2 lifecycle/investigation attach to PostgreSQL and the Query API and are omitted.

## 3. Data flows

### 3.1 Ingestion (Phase 2)
1. The instrumented app builds an event with the SDK (`event_id`, `schema_version`, timestamps, versions, usage; content fields only if capture is on).
2. The SDK posts a batch to the API. The API validates schema version, size and batch limits, assigns `received_at`, and appends each event to the stream. **HTTP success means "accepted into the stream", not "processed".**
3. A worker reads through the consumer group, re-validates, and persists in one transaction. A unique constraint on `event_id` makes redelivery idempotent.
4. Only after commit does the worker acknowledge. Failures retry with backoff; exhausted failures go to the dead-letter stream with a reason.
5. Abandoned pending entries are reclaimed by another or restarted worker.

### 3.2 Telemetry from the sample RAG (Phase 3)
Request → embed → retrieve (pgvector) → build prompt → generate (Ollama) → respond. Each step is a span; the same request/trace IDs go into the DriftWatch event. Content (question, answer, retrieved passages) is attached only when capture is explicitly on for the project (ADR-0001), redacted before persistence and export.

### 3.3 Offline evaluation and release check (Phases 5-6)
Dataset (hashed, versioned) → run baseline and candidate on identical cases, N repeats → evaluators (deterministic first, judge only if validated) → paired deltas with uncertainty → policy → decision (pass / policy regression / invalid / inconclusive) → JSON and Markdown artifact and an exit code. An A/A result accompanies the report (ADR-0005).

### 3.4 Live detection and alerting (Phase 6A)
Persisted observations → windowed comparison against the declared baseline → detection state (`ok`, `detected`, `insufficient_data`, `not_evaluable`) → on `detected`, a basic alert with evidence references. The quality detector draws a sample of requests that have captured content, evaluates them, and labels judge-derived output advisory if the judge has not passed validation (ADR-0006).

### 3.5 Failure-injection benchmark (Phase 7)
Scenario definition (fault, injection point, seed, start/end, ground-truth labels, kind: stub/fixture/live-model) → run against the detectors → compare alerts with ground truth → confusion matrix, precision, recall, F1, specificity, time-to-detect (fault start to first alert), with calibration and held-out data kept separate.

## 4. Delivery semantics and durability

- **At-least-once** delivery with **idempotent** processing. Exactly-once is not claimed (roadmap principle 5).
- **Durability:** AOF on a named volume; the fsync policy is chosen and measured in Phase 2. The **loss window is TBD (Phase 2)** and documented; it applies to crash or power loss, not to a clean restart.
- **No trimming of unprocessed entries.** If the size guard is reached, the API pushes back instead of trimming (ADR-0004).
- **Accepted ≠ processed.** Reconciliation counts (accepted, persisted, dead-lettered, pending) must balance in tests and in the load test.

## 5. Failure behaviour

| Dependency down | Ingestion API | Workers | SDK / app | Detectors, evaluation, UI | Recovery and tests |
|---|---|---|---|---|---|
| **Redis unavailable** | Cannot append: returns a retryable error (not "accepted"); health/readiness fails; metrics record the failure | Cannot read; retry connection with backoff; nothing lost from PostgreSQL | SDK retries within its policy, buffers only if bounded and safely shut down, exposes failures and counters; never silently drops | Existing PostgreSQL data stays queryable; no new data arrives, so detectors report `insufficient_data` rather than `ok` | On return, workers resume from the consumer group. Tests: Redis unavailable (P2); **Redis restart under load, clean and kill variants (P2, P11A)** |
| **Redis restarted with data** | Accepts again after restart | Pending entries are reclaimed; entries within the documented loss window after a crash may be absent | SDK-side counters show sent versus acknowledged so gaps can be reconciled | Detectors recompute from PostgreSQL | AOF replay verified; reconciliation shows no loss outside the documented window |
| **PostgreSQL unavailable** | **Still accepts** events into Redis (accept path does not touch PostgreSQL, ADR-0009); query endpoints return a clear 503 (from Phase 4, P4-7); readiness reports degraded | Cannot commit, therefore cannot acknowledge; entries stay pending. A database outage is classified as transient and **must not** consume the retry budget or dead-letter healthy messages ([ADR-0015](ADR/0015-postgresql-outage-does-not-consume-retry-budget.md); values TBD, Phase 2) | Unaffected | Detectors, evaluation runs and the UI cannot read or write; they fail visibly, not as "healthy" | Backlog and oldest-pending-age alerts (thresholds TBD, Phase 4). Tests: PostgreSQL unavailable (P2-7); outage without budget loss, recovery drains the backlog and reconciliation balances (P2-4) |
| **Worker down or killed** | Unaffected; stream grows and back-pressure applies only at the size guard | Killed before commit: entry stays pending and is reclaimed. Killed after commit, before ack: redelivery is absorbed by the unique `event_id` constraint | Unaffected | Data freshness decreases; detectors report `insufficient_data` if the window lacks data | Tests: kill after receive before commit; kill after commit before ack; pending recovery (P2) |
| **Ollama unavailable, slow or model missing** | Unaffected (ingestion does not call models) | Unaffected | Sample app returns a normalised error (`unavailable`, `timeout`, `model_not_installed`); a telemetry event with `status=error` and a bounded `error_type` is still emitted | Evaluation runs mark affected cases **incomplete** (kept in denominators). Judge unavailable: deterministic evaluators continue, judge results are `unavailable`; the quality detector falls back to deterministic-only or reports `not_evaluable`; the gate fails closed if the policy requires judge metrics | Tests: provider failure, timeout, model-not-installed (P3); judge-off evaluation (P5) |
| **OTel Collector or trace backend down** | Unaffected | Unaffected | Spans are dropped (best effort); app unaffected | Trace links show "unavailable", not an empty trace | Documented; no data-loss claim is made for traces |
| **Prometheus or Grafana down** | Unaffected | Unaffected | Unaffected | Operational dashboards unavailable; product UI unaffected | Documented |
| **Detector runner down** | Unaffected | Unaffected | Unaffected | No new detections; UI shows last-detection time so silence is visible | Heartbeat metric and "detector stale" signal (TBD, Phase 6A) |

## 6. Conceptual data entities

From roadmap §3.2, extended by accepted ADRs. Names are indicative and **no schema is created in Phase 0**.

- **v1:** projects, model versions, prompt versions, retrieval-configuration versions, request observations, retrieval observations, captured content (opt-in, retention-limited), evaluation datasets, evaluation cases, evaluation runs, evaluation results (with `advisory` flag), judge validation records, release policies, release decisions (including A/A and repeat-run metadata), detector configurations and detection states, alerts (basic) and alert evidence, benchmark runs and scenarios.
- **v1.1:** ML reference profiles, ML prediction observations, ML delayed labels.
- **v1.2:** alert status history, groups, resolution notes, evidence links.

Rules: UTC everywhere; foreign keys and unique constraints (notably `event_id`); migrations only; per-sample metrics stay in Prometheus.

## 7. Compose topology by phase

See ADR-0008 for the full table. Summary: Phase 2 starts with Redis, PostgreSQL, API and worker; later phases add the sample app, OTel, trace backend, Prometheus, Grafana, detector runner and web frontend. Ollama runs on the host by default. Heavier services use profiles to fit a 16 GB machine: the default is the core profile (Redis, PostgreSQL, API, worker); Prometheus, Grafana, the trace backend and the frontend are optional profiles (ADR-0011 amendment, with measurements in BASELINE_REPORT.md section 8.3).

## 8. Environments

| Environment | Role | What it may claim |
|---|---|---|
| Office laptop | Authoring | Nothing executed beyond Git/editor (ADR-0011) |
| Home laptop | Compose stack, live models, validation, benchmarks, load tests | `stub`, `fixture` and `live-model` results, with hardware recorded |
| Hosted CI | Lint, types, unit, contract, service-container integration, migrations, image builds | `stub` and `fixture` only; never live inference |

## 9. Security and privacy posture

- Content capture off by default; on only for the sample app (ADR-0001); redaction before persistence, logging and export; retention 30 days (ADR-0019 D17).
- Local project token, optional in development, no user management (roadmap Phase 2).
- Transport between the SDK and the API is plain HTTP and is for local use only; no TLS is designed and the API is not to be exposed beyond the local machine. Exposed ports and CORS are reviewed in Phase 11A.
- No secrets in the repository, logs or test output.

## 10. Known limitations of this design (Phase 0)

- Hardware limits (4096 MiB VRAM, 15.2 GB RAM, VERIFIED 2026-12-18, BASELINE_REPORT.md section 8.2) may restrict model quality and the load matrix; the measured headroom is in section 8.3.
- Sampled live evaluation is an estimate.
- v1 has no triage workflow and no benign-shift control (ADR-0003, ADR-0007).
- GPU inference may be nondeterministic; the design relies on repeats and A/A tests instead of assuming determinism.

## 11. Decision index

ADR-0001 to 0008 (accepted amendments), 0009 to 0016 (accepted 2026-12-18) are listed in docs/ADR/README.md.
