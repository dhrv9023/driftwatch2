# DriftWatch — Master Development Roadmap v1.0

**Product:** AI Reliability, Observability & Evaluation Platform  
**Build approach:** Local-first, zero-mandatory-API-cost, provider-independent  
**Implementation partner:** Claude Code  
**Roadmap status:** Planning baseline; implementation must begin only after Phase 0 audit and approval

---

## 0. Product definition

DriftWatch monitors AI/ML applications, records their execution, evaluates output quality, detects degradation, compares prompt/model versions, and prevents unreliable releases through automated evaluation gates.

### Product promise

A developer can instrument an AI application, send telemetry to DriftWatch, investigate request quality and operational performance, compare a candidate prompt/model against a fixed baseline, and block a regression before release. DriftWatch can also demonstrate that its detectors work by running controlled failure-injection experiments and reporting detection quality.

### v1 success criteria

1. A sample RAG application produces real requests and sends telemetry to DriftWatch.
2. Events travel through FastAPI → Redis Streams → workers → PostgreSQL.
3. The system exposes operational metrics to Prometheus and traces through OpenTelemetry.
4. Engineers can inspect latency, token usage, estimated provider cost, prompt/model versions and selected request evidence.
5. RAG responses can be evaluated for groundedness against retrieved context.
6. LLM-as-a-judge results are compared against a manually labelled holdout set.
7. A fixed evaluation set can compare a candidate prompt/model with a baseline and return a deterministic pass/fail decision under a versioned policy.
8. Failure-injection experiments report true positives, false positives, false negatives, true negatives, precision, recall, F1 and time-to-detect.
9. A separate classical-ML pipeline detects statistical feature/prediction drift and can evaluate performance when labels arrive.
10. Alerts can be traced to relevant requests, trace IDs, prompt/model versions and detector evidence.
11. The demo can be started with one documented `docker compose up` workflow, with a documented local Ollama prerequisite or optional model profile.
12. Tests and CI validate DriftWatch itself, not just the sample application.

### Explicit v1 non-goals

- Kubernetes, Helm or service-mesh deployment.
- Multi-tenant SaaS, organization management, role-based access control or billing.
- Large-scale enterprise authentication.
- Many model-provider integrations.
- Automated model retraining or autonomous remediation.
- Claims of universal hallucination detection.
- Claims of production-scale throughput based only on a developer laptop.
- Paid inference APIs as a required dependency.

---

## 1. Product and engineering principles

1. **Local-first:** Ollama is the default inference runtime. External providers are optional adapters.
2. **No mandatory paid APIs:** every core workflow must run locally after dependencies and model weights are installed.
3. **Evidence over claims:** a feature is complete only when tests, artifacts or repeatable demonstrations prove it works.
4. **Schema-first:** define and version event/API contracts before implementing dependent services.
5. **At-least-once queue delivery with idempotent processing:** do not pretend Redis Streams provides exactly-once processing.
6. **Separate event data from operational metrics:** PostgreSQL stores detailed records; Prometheus stores bounded-cardinality metrics.
7. **Evaluation is not ground truth:** label judge output as an estimate and validate it against human-labelled examples.
8. **Drift is not degradation:** input-distribution changes and model-quality degradation are separate findings.
9. **No causal overclaiming:** a root-cause view presents evidence and correlations, not a causal conclusion unless demonstrated.
10. **Reproducibility:** datasets, model references, prompt versions, evaluation policies, detector parameters and random seeds must be recorded.
11. **Privacy by default:** raw prompts, responses, documents and personal data are not stored by default in general telemetry. Content capture must be explicit, documented and redaction-aware.
12. **Phase discipline:** implement only the current approved phase. Do not silently pull future-phase features into the current milestone.

---

## 2. Target architecture

### 2.1 High-level topology

```text
                SAMPLE RAG APPLICATION
          (FastAPI app + local Ollama gateway)
                         |
                DriftWatch Python SDK
                         |
                 FastAPI Ingestion API
                         |
                  Redis Streams
                         |
                 Consumer-Group Workers
                    /          \
                   /            \
          PostgreSQL          Prometheus
       requests/evaluations   bounded metrics
       versions/alerts        throughput/latency
       benchmark results      queue/worker health
                   \            /
                    \          /
                 DriftWatch Backend APIs
                         |
                  DriftWatch Web UI
             comparisons / evals / alerts / RCA

     OpenTelemetry traces → local OTEL Collector → trace backend
     (local demo may use Jaeger or another pinned local backend)

     Grafana → Prometheus (infrastructure/service health only)
```

### 2.2 Service boundaries

- **Sample RAG app:** generates realistic RAG requests and emits telemetry. It is a customer/example workload, not part of the DriftWatch core.
- **Python SDK:** creates validated event envelopes and sends them to the ingestion API. It must not contain database or queue logic.
- **Ingestion API:** validates, authenticates the local project token if enabled, applies size/rate limits, accepts events and writes them to Redis Streams. It must not run expensive evaluations synchronously.
- **Worker:** consumes queue entries, normalizes and persists events, creates derived operational records, acknowledges successful processing, and retries/reclaims failures.
- **PostgreSQL:** system of record for request metadata, prompt/model versions, evaluation runs, alerts and benchmark evidence.
- **Prometheus:** service-level time series with bounded labels; no request-level identifiers or raw content.
- **OTel Collector:** receives traces/metrics/logs and exports to local backends. GenAI convention mapping is isolated behind an internal adapter.
- **Evaluation engine:** deterministic evaluators first; optional local LLM judge as one evaluator, not the source of truth.
- **Detection engine:** LLM/RAG regression rules and a separate statistical ML-drift pipeline.
- **Backend API:** query and command surface for the DriftWatch UI and CLI.
- **Web UI:** product-specific views for request investigation, evaluations, comparisons, release decisions, alerts and root-cause evidence.
- **Grafana:** infrastructure health and service operations only. Do not recreate Grafana panels in the product UI.

### 2.3 Proposed repository layout

Adapt this to the existing repository after the Phase 0 audit; do not overwrite an established structure just to match this example.

```text
driftwatch/
├── apps/
│   ├── api/                    # FastAPI ingestion and product APIs
│   ├── worker/                 # Redis Streams consumers
│   ├── web/                    # React + TypeScript UI
│   └── sample-rag/             # Demonstration RAG workload
├── packages/
│   ├── python-sdk/             # Public instrumentation SDK
│   ├── core/                   # Domain types, settings, shared contracts
│   ├── providers/               # Ollama and optional provider adapters
│   ├── evaluations/            # Evaluation interfaces and implementations
│   ├── detection/              # Alert rules and statistical detectors
│   └── otel-adapter/            # OTel-to-internal-schema mapping
├── migrations/                 # Database migrations
├── datasets/
│   ├── rag/                    # Versioned RAG eval datasets and labels
│   └── classical-ml/           # Reference data, labels and scenarios
├── benchmarks/
│   ├── scenarios/              # Failure-injection definitions
│   ├── runners/                # Reproducible benchmark runners
│   └── reports/                # Generated, versioned benchmark reports
├── infra/
│   ├── compose/
│   ├── prometheus/
│   ├── grafana/
│   └── otel/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   └── e2e/
├── docs/
├── scripts/
├── .github/workflows/
├── docker-compose.yml
├── .env.example
├── Makefile                    # or equivalent task runner
└── README.md
```

Avoid creating packages solely for theoretical cleanliness. Keep boundaries clear but implementation small.

---

## 3. Canonical event and data model

The exact schema is finalized in Phase 1/2 and then versioned. The following is the minimum conceptual contract.

### 3.1 Telemetry event envelope

Required or conditionally required fields:

- `event_id`: globally unique UUID; idempotency key.
- `schema_version`: explicit event schema version.
- `event_type`: request, retrieval, model invocation, tool call or evaluation event.
- `occurred_at`: UTC timestamp generated by the instrumented application.
- `received_at`: UTC timestamp assigned by DriftWatch.
- `project_id`: local project identifier; no multi-tenant implementation is implied.
- `environment`: bounded value such as development, test or production.
- `request_id`: application request correlation ID.
- `trace_id`, `span_id`, `parent_span_id`: optional trace correlation fields.
- `operation`: bounded operation category.
- `provider_name`: e.g. `ollama`; nullable if unavailable.
- `model_id` and `model_version`: exact configured model reference where available.
- `prompt_id`, `prompt_version`: immutable prompt reference where available.
- `retrieval_config_version`: optional retrieval configuration reference.
- `duration_ms`: measured duration; do not infer missing durations.
- `input_tokens`, `output_tokens`, `total_tokens`: nullable measured usage.
- `status`: success, error, timeout or cancelled.
- `error_type`: bounded error category, not arbitrary exception text as a metric label.
- `attributes`: validated, size-limited, non-sensitive metadata.

Content fields such as input text, output text, retrieved passages, citations and documents are **opt-in**. When captured, they must use an explicit content-capture setting and redaction path. Do not store secrets or raw personal data by default.

### 3.2 Core relational entities

At minimum, plan for:

- `projects`
- `model_versions`
- `prompt_versions`
- `requests` or `observations`
- `retrieval_observations` (only where needed)
- `evaluation_datasets`
- `evaluation_cases`
- `evaluation_runs`
- `evaluation_results`
- `release_policies`
- `release_decisions`
- `detectors`
- `alerts`
- `alert_evidence`
- `benchmark_runs`
- `benchmark_scenarios`
- `ml_reference_profiles`
- `ml_prediction_observations`
- `ml_delayed_labels`

Use migrations. Use foreign keys and unique constraints where appropriate. Do not store every metric sample as an unbounded relational row if it belongs in Prometheus.

### 3.3 Data retention and privacy

- Default telemetry stores metadata, not raw content.
- Evaluation datasets and outputs are stored separately with explicit retention and provenance.
- Add configurable retention for captured request content and benchmark payloads.
- Redact configured sensitive patterns before persistence and before debug logging.
- Limit event size, batch size and attribute count.
- Never log API tokens, model credentials or full environment variables.

---

# 4. Phase-by-phase development plan

## Phase 0 — Repository audit, feasibility and architecture freeze

**Objective:** establish the real starting point and remove assumptions before Claude Code writes implementation code.

### Workstreams

1. Inspect the existing DriftWatch repository, branches, commits, uncommitted changes and current implementation.
2. Inventory languages, frameworks, dependency managers, test commands and deployment files.
3. Inspect the local development environment: Python, Node, Docker/Compose, PostgreSQL tooling, Redis availability, Ollama availability and GPU/runtime constraints.
4. Identify existing code that should be preserved, repaired or retired. Do not delete or rewrite it without explicit approval.
5. Produce an architecture decision record for the stack and service boundaries.
6. Define the local-first inference strategy and optional-provider boundary.
7. Define the initial RAG sample use case and classical-ML demonstration use case.
8. Record risks: local memory/GPU limits, Docker networking to host Ollama, model download size, CI runner constraints and Windows compatibility.
9. Define the phase gate and exact evidence format for all future phases.

### Deliverables

- `docs/PROJECT_STATUS.md`
- `docs/PRODUCT_REQUIREMENTS.md`
- `docs/ARCHITECTURE.md`
- `docs/ADR/` with key architecture decisions
- `docs/PHASE_GATES.md`
- `docs/DEVELOPMENT_ENVIRONMENT.md`
- Baseline test/build report
- Risk register

### Acceptance gate

- Existing repository and working changes are accounted for.
- All required tools are either confirmed installed or listed as setup blockers.
- No existing functionality was removed.
- The chosen stack and service topology are documented.
- Every v1 feature is mapped to a phase.
- No code implementation is started beyond documentation/bootstrap approved for this phase.

**Do not build:** API endpoints, database schema, UI features, model integrations or dashboards.

---

## Phase 1 — Repository foundation, engineering standards and shared contracts

**Objective:** create a reliable development foundation and stable domain contracts before service implementation.

### Workstreams

1. Establish or normalize the monorepo structure while preserving useful existing code.
2. Configure Python dependency management and lockfiles; configure Node package manager and lockfile.
3. Add formatting, linting, static checks and type-checking appropriate to the chosen tools.
4. Establish shared settings/configuration with typed validation and safe defaults.
5. Define domain types for projects, request events, model references, prompt references, evaluations, alerts and release decisions.
6. Define API/event schemas with explicit versions.
7. Add structured logging with correlation IDs and secret redaction.
8. Add health/readiness endpoint conventions.
9. Add unit-test and integration-test harnesses.
10. Add a CI baseline that runs lint, type checks, unit tests and build checks.
11. Define migration discipline and local environment conventions.

### Deliverables

- Stable repo layout
- Locked dependencies
- `.env.example` with no real secrets
- Shared typed contracts
- Schema validation tests
- Logging/configuration utilities
- CI workflow
- `CONTRIBUTING.md` or equivalent engineering guide

### Acceptance gate

- Clean install works from documented instructions.
- Backend and frontend build from a clean checkout.
- Lint/type checks pass.
- Unit tests pass.
- CI fails when a deliberately broken unit test or lint violation is introduced.
- Invalid event payloads are rejected by schema tests.
- Secrets are not committed or printed by tests.

**Do not build:** business logic for ingestion, queue consumers, RAG, evaluation or drift detection.

---

## Phase 2 — Database foundation and event-ingestion pipeline

**Objective:** deliver the real path `SDK/API → FastAPI → Redis Streams → worker → PostgreSQL`.

### Workstreams

#### A. Database

- Create initial migrations for projects, model/prompt versions and request observations.
- Add unique event ID constraints for idempotency.
- Add indexes for time range, project, request, trace, model and prompt queries.
- Use UTC consistently.
- Add migration-up and migration-down validation where supported.

#### B. Ingestion API

- Implement a versioned event endpoint, including batch ingestion.
- Validate envelope/schema version and payload size.
- Generate `received_at` server-side.
- Return accepted/rejected counts and stable error codes.
- Add local project-token protection or a clearly documented local-only development mode; do not build user management.
- Apply rate and batch-size limits.
- Do not run expensive evaluation during request ingestion.

#### C. Redis Streams

- Publish accepted events to a named stream.
- Use a consumer group for worker processing.
- Define retry count, backoff and pending-entry recovery.
- Implement a dead-letter stream for exhausted failures.
- Define bounded retention/trim behavior.
- Acknowledge a message only after durable processing succeeds.

#### D. Worker

- Read from the consumer group.
- Validate/normalize event data again at the trust boundary.
- Persist transactionally.
- Ensure repeated delivery does not create duplicate request rows.
- Recover abandoned pending messages.
- Track poison messages and dead-letter reasons.

#### E. Python SDK

- Provide a small SDK with typed event creation and batch sending.
- Support configurable endpoint, token, timeout and retry policy.
- Use bounded client-side buffering only if it can be shut down safely.
- Do not silently drop events; expose delivery failures and local counters.

### Required failure tests

- Redis unavailable.
- PostgreSQL unavailable.
- Worker killed after receiving but before committing.
- Worker killed after committing but before acknowledging.
- Duplicate event delivered repeatedly.
- Malformed event.
- Oversized batch.
- Exhausted retries and dead-letter routing.

### Deliverables

- Migrations and database models
- Versioned ingestion API
- Redis Streams producer/consumer
- Python SDK minimum viable release
- Worker health and queue metrics
- Integration tests for retry, idempotency and recovery
- API/SDK usage example

### Acceptance gate

- One SDK call can submit an event end-to-end and the event appears exactly once in the logical PostgreSQL record set.
- Re-delivery is idempotent.
- Successful DB commit precedes acknowledgement.
- Failed events are retried and then dead-lettered under the documented policy.
- Recovery of pending messages is tested.
- API response semantics distinguish accepted from processed.
- Integration tests run without external paid services.

**Do not build:** LLM judge, release gate, full UI or classical-ML drift.

---

## Phase 3 — Local model gateway, sample RAG application and OpenTelemetry traces

**Objective:** create a real AI workload that emits useful, correlated telemetry.

### Workstreams

#### A. Provider-independent model interface

Define a minimal interface for:

- Chat/generation
- Embeddings
- Model identity/capabilities
- Usage reporting
- Timeout/error normalization

Implement Ollama first. Keep external adapters optional and isolated. The sample application must not contain provider-specific conditional logic throughout its codebase.

#### B. Local RAG sample

- Use a small, fixed document collection with reproducible source IDs.
- Implement chunking with versioned configuration.
- Generate embeddings through the local embedding model.
- Store vectors using PostgreSQL + pgvector.
- Implement retrieval with explicit top-k and similarity configuration.
- Generate answers through Ollama.
- Return source/citation references in a predictable format.
- Include seeded questions with expected relevant documents and reference answers.
- Provide a deterministic stub provider for tests when Ollama is absent.

#### C. Instrumentation

Create spans for:

- Incoming application request
- Embedding operation
- Retrieval operation
- Prompt construction
- Model generation
- Response completion

Propagate trace/request IDs into DriftWatch events. Record model/provider, prompt version, retrieval configuration version, duration and measured token usage where available.

#### D. OpenTelemetry adapter

- Pin the chosen OpenTelemetry SDK/exporter versions.
- Pin the GenAI semantic-convention release or commit used by the integration.
- Maintain an internal mapping layer from external OTel attributes to DriftWatch's own event model.
- Keep the mapping covered by contract tests.
- Make content capture opt-in and redact before export.

### Deliverables

- Provider interface
- Ollama adapter
- Embedding adapter
- Sample RAG application
- Seed documents and sample questions
- pgvector migration
- OTel instrumentation and local collector config
- Trace-to-request correlation
- Offline/stub integration tests

### Acceptance gate

- A real local RAG request completes using Ollama.
- A request produces correlated spans for retrieval and generation.
- The event submitted to DriftWatch carries the same request/trace correlation identifiers.
- Provider failure, timeout and model-not-installed conditions produce useful errors.
- Stub-based tests run without a model download.
- No raw content is captured unless explicitly enabled.

**Do not build:** multiple cloud providers, agents, tools or complex orchestration.

---

## Phase 4 — Operational observability: latency, usage, cost and Grafana

**Objective:** make the ingestion and sample workload operationally observable.

### Workstreams

1. Define metrics for API request count, accepted/rejected events, ingestion latency, worker processing duration, retries, dead letters, queue depth/pending entries and DB failures.
2. Define model metrics for generation latency, retrieval latency, input/output token counts, request errors and throughput.
3. Use counters, gauges and histograms correctly.
4. Use bounded labels only. Never attach request IDs, trace IDs, prompt text, user IDs or arbitrary exception messages as Prometheus labels.
5. Create Grafana dashboards for API health, worker/queue health, database health and sample AI workload health.
6. Define operational alerts for service unavailability, queue growth, repeated worker failures and error-rate spikes.
7. Implement cost accounting with an explicit, versioned pricing catalog for providers that expose token usage and have a known price entry.
8. Distinguish `measured`, `estimated` and `unknown` token/cost values.
9. For local Ollama, report provider API spend as zero while separately showing local compute/latency; do not imply that local compute has no real-world cost.
10. Provide API queries for request summaries and time-series aggregates.

### Deliverables

- Prometheus instrumentation
- Prometheus scrape configuration
- Grafana dashboards and provisioning files
- Operational alert rules
- Cost catalog and estimator
- Request summary API
- Documentation of metric meanings and limitations

### Acceptance gate

- A sample workload visibly changes Grafana metrics.
- P50/P95/P99 latency are derived from histogram data, not averages mislabeled as percentiles.
- Token usage is not fabricated when the provider omits it.
- Cost calculations are reproducible from the saved pricing-catalog version.
- Prometheus label-cardinality review passes.
- Queue backlog and dead-letter behavior are visible.

**Do not build:** product comparison dashboard or model-quality claims.

---

## Phase 5 — Evaluation engine and human-validated groundedness

**Objective:** implement trustworthy offline evaluation for RAG outputs.

### Workstreams

#### A. Dataset system

- Define a versioned JSONL or equivalent dataset format.
- Each case contains question, source/context references, expected relevant evidence and optional reference answer.
- Record dataset version/hash, case ID and provenance.
- Separate development/calibration data from held-out evaluation data.
- Keep test cases deterministic and reproducible.

#### B. Evaluation interfaces

Implement evaluators as independent components with a common input/output contract. Initial metrics:

- Groundedness: are answer claims supported by retrieved context?
- Citation support: does the cited source support the associated claim?
- Retrieval relevance: are retrieved chunks relevant to the query?
- Answer relevance: does the answer address the question?
- Reference-answer correctness, only where an appropriate gold answer exists.

Do not report a universal "hallucination score". Use groundedness terminology for context support and describe exactly what each metric tests.

#### C. Groundedness methodology

- Decompose responses into checkable claims.
- Classify each claim as supported, unsupported, contradicted or insufficient-context where feasible.
- Calculate supported-claim ratio with an explicit denominator and exclusion policy.
- Preserve claim-level evidence and source references.
- Record evaluator version and model/prompt used by any judge.
- Surface claim-extraction failures rather than silently ignoring them.

#### D. LLM-as-a-judge

- Add a local Ollama-based judge behind an evaluator interface.
- Require structured output and validate it against a schema.
- Keep the judge optional; deterministic metrics must work without it.
- Create a manually labelled dataset. Target approximately 150–200 balanced claim/context examples if feasible; document the actual sample size and class distribution.
- Keep a held-out human-labelled set that is not used to tune the judge prompt.
- Report confusion matrix, precision, recall, F1, specificity and confidence intervals where sample size permits.
- Inspect disagreement examples manually.
- If two independent human annotators are available, report inter-annotator agreement; do not claim inter-annotator reliability from a single annotator.

#### E. Evaluation execution

- Run dataset through selected prompt/model configuration.
- Persist run metadata and per-case results.
- Support repeat runs where generation is non-deterministic.
- Preserve failures and incomplete cases; do not silently drop them from denominators.

### Deliverables

- Evaluation dataset schema and versioning
- Evaluation runner and CLI/API entry point
- Groundedness evaluator
- Retrieval and answer relevance evaluators
- Local LLM judge adapter
- Human-labelled examples and annotation guide
- Judge-validation report
- Evaluation result tables and API

### Acceptance gate

- Evaluation results are reproducible from dataset hash, model reference, prompt version and evaluator version.
- A held-out human-labelled set is used to validate the judge.
- Metrics and denominators are documented.
- The judge can be unavailable without breaking deterministic evaluation.
- A report includes disagreement examples and limitations.
- No unsupported claim of universal hallucination detection is made.

**Do not build:** release blocking or benchmark leaderboard yet.

---

## Phase 6 — Prompt/model versioning, comparisons and CI release gate

**Objective:** compare a candidate prompt or model against a known baseline and fail a release when policy thresholds are breached.

### Workstreams

#### A. Immutable version registry

- Register prompt identity, version, content hash, template, parameters and creation metadata.
- Register model provider, exact model tag/digest where available, runtime and generation parameters.
- Register retrieval configuration and embedding model version.
- Never mutate a released version in place; create a new version.

#### B. Paired evaluation

Run baseline and candidate against the same fixed cases. Preserve case pairing so comparisons are meaningful. Record sampling parameters, random seed where supported, model digest, dataset hash, evaluator version and runtime environment.

#### C. Release policy

Support configurable constraints for:

- Minimum quality/groundedness.
- Maximum allowed quality regression versus baseline.
- Maximum estimated cost per request or per fixed evaluation batch.
- Maximum P95 latency regression or absolute latency.
- Minimum completed sample count.
- Maximum allowed error/incomplete-case rate.

A gate must fail closed when the evaluation is incomplete, invalid, has insufficient sample size, uses an unknown baseline or cannot verify required metadata.

#### D. Decision artifact

Produce machine-readable JSON and human-readable Markdown containing:

- Baseline and candidate identifiers.
- Dataset and evaluator versions.
- Quality metrics and paired deltas.
- Cost and latency measurements.
- Thresholds and policy version.
- Pass/fail decision and reason codes.
- Failed cases and evidence links.

#### E. CI integration

- Provide a CLI such as `driftwatch release check`.
- Return stable exit codes for pass, policy regression and invalid/incomplete run.
- GitHub-hosted CI must run unit/contract tests and deterministic gate-engine tests using fixtures.
- A genuine local-model release evaluation should run on the developer machine or a self-hosted runner with Ollama and the required model installed. Do not pretend a fixture-based GitHub job executed a new model inference.
- Make optional cloud-free-tier adapters non-blocking and never mandatory.

### Deliverables

- Prompt/model/retrieval version registry
- Comparison engine
- Release-policy configuration
- Release-check CLI
- JSON and Markdown reports
- CI workflow and example pipeline
- Tests for pass, fail, invalid and incomplete outcomes

### Acceptance gate

- A deliberately degraded prompt fails the gate.
- A candidate within policy passes.
- Quality, cost and latency rules are independently testable.
- Missing token/cost data is treated according to explicit policy, not silently as zero.
- The same saved run produces the same decision under the same policy.
- CI clearly distinguishes real model execution from fixture-based testing.

**Do not build:** automatic production deployment or automated rollback.

---

## Phase 7 — Failure-injection framework and detector benchmark

**Objective:** prove that DriftWatch detects known failures and quantify its misses and false alarms. This is the primary product differentiator.

### Workstreams

#### A. Scenario framework

Each scenario must declare:

- Scenario ID and version.
- Detector under test.
- Fault type and severity.
- Injection point and parameters.
- Start/end time or affected request range.
- Expected detector behavior.
- Ground-truth labels for affected observations.
- Random seed and repeat count.
- Whether the scenario is synthetic, deterministic-fixture-based or real model-backed.

#### B. Initial failure scenarios

1. **Prompt regression:** remove or weaken grounding/citation instructions.
2. **Retrieval degradation:** lower top-k, filter relevant chunks or change retrieval configuration.
3. **Weaker model:** compare against a genuinely different smaller/weaker local model where available; separately label any deterministic degraded stub experiment.
4. **Groundedness regression:** force unsupported answers in a controlled dataset.
5. **Token/cost increase:** inflate prompt/context length or simulate provider-reported usage; no paid calls required.
6. **Latency increase:** inject a controlled delay at the adapter boundary.
7. **Input distribution shift:** alter a known subset of input features.
8. **Benign input shift:** change input distribution without causing quality loss, to test whether the platform overreacts.
9. **No-fault control:** run the normal workload to measure false alarms.
10. **Missing/delayed labels:** verify the system does not report model-quality conclusions before the labels are available.

#### C. Metrics

Report a confusion matrix and:

- True positives
- False positives
- True negatives
- False negatives
- Precision
- Recall
- F1
- Specificity
- Time-to-detect (fault start to first valid alert)
- Detection delay distribution
- Alert count per scenario
- Missed scenario rate

Define the unit of analysis (request, time window, feature or scenario) before calculating the metrics. Avoid mixing request-level and scenario-level denominators.

#### D. Experimental hygiene

- Use separate data for threshold calibration and held-out benchmark evaluation.
- Include clean/no-failure control runs.
- Repeat seeded experiments; record every seed and run.
- Report sample size and uncertainty; do not overstate small samples.
- Record detector configuration and software commit.
- Publish both successes and failures.
- Do not tune thresholds on the final held-out benchmark and then present it as unbiased.

### Deliverables

- Scenario schema and runner
- Initial failure-scenario library
- Detector benchmark harness
- Results exporter (JSON/CSV/Markdown)
- Confusion matrices and time-to-detect calculations
- Reproducible benchmark report

### Acceptance gate

- Every scenario is reproducible from its recorded configuration.
- At least one controlled failure is caught and at least one negative control demonstrates how false alarms are measured.
- False negatives and false positives are included, not hidden.
- Time-to-detect is measured from an explicit fault start timestamp.
- Synthetic/stub results are clearly separated from real model-backed results.
- The benchmark can report a detector that performs poorly without changing its results to look successful.

**Do not build:** a leaderboard claiming general superiority over commercial observability products.

---

## Phase 8 — Classical ML monitoring and delayed-label evaluation

**Objective:** add one complete classical-ML monitoring path without mixing it with LLM evaluation.

### Workstreams

#### A. Demonstration model

- Generate or use a small fixed, redistributable classification dataset.
- Train one baseline scikit-learn classifier.
- Save the model artifact, training-data hash, feature schema and reference distributions.
- Record predictions and stable observation IDs.

#### B. Input/data-quality monitoring

- Validate schema, missingness, types and allowed ranges.
- Implement PSI for numeric/categorical features with documented binning and smoothing.
- Implement KS tests for suitable continuous numeric features.
- Apply a multiple-testing correction (e.g. Benjamini–Hochberg) when testing many features.
- Detect prediction-distribution changes separately from input-feature changes.
- Handle categorical and low-cardinality variables explicitly; do not misuse KS for categorical data.

#### C. Delayed ground truth

- Accept labels later using a stable prediction/observation ID.
- Compute classification metrics once labels become available.
- Track label coverage and label delay.
- Show that absence of labels means quality is unknown, not unchanged.
- Distinguish covariate shift, prediction drift and observed concept/performance degradation.

#### D. Scenarios

- Stable baseline.
- Feature distribution shift with little/no accuracy impact.
- Feature shift that degrades accuracy.
- Concept drift with labels demonstrating a changed relationship.
- Data-quality failure such as missing or out-of-range features.
- Delayed-label and partial-label scenarios.

### Deliverables

- One reproducible classifier and reference profile
- Feature schema and reference statistics
- PSI and KS implementations/tests
- Label ingestion endpoint/job
- Performance metric calculation
- ML drift alerts and scenario fixtures
- Documentation explaining each signal's meaning

### Acceptance gate

- PSI/KS implementations pass known-value and edge-case tests.
- Binning, smoothing, missing-value and multiple-testing behavior are documented.
- A benign feature shift does not automatically become an accuracy-degradation claim.
- Performance metrics are calculated only when labels are present and coverage is shown.
- One harmful drift scenario and one benign-shift control are both demonstrated.

**Do not build:** automated retraining or a general-purpose ML feature store.

---

## Phase 9 — Alert lifecycle, evidence graph and root-cause investigation

**Objective:** make detections actionable and connect them to the evidence needed for investigation.

### Workstreams

1. Define alert types, severity, status and deduplication fingerprint.
2. Implement alert lifecycle: new, acknowledged, resolved; document reopen behavior.
3. Link alert to detector, evaluation run/ML window, time range and policy version.
4. Link affected requests to trace IDs, prompt versions, model versions, retrieval configuration and evaluator evidence.
5. Display before/after comparison and representative failed examples.
6. Show contributing changes as evidence, not definitive causes.
7. Preserve alert history and resolution notes.
8. Prevent alert storms through deduplication, grouping and cooldown rules.
9. Test missing evidence and partial trace cases.

### Deliverables

- Alert domain model and APIs
- Alert lifecycle logic
- Evidence-linking queries
- Investigation detail API
- Deduplication and grouping rules
- Root-cause evidence tests

### Acceptance gate

- Every displayed alert has an explainable detector and evidence record.
- A prompt/model regression alert links to the relevant versions and failing requests.
- A classical ML alert links to the affected feature/window and available labels.
- UI language says “possible contributor” or equivalent where causality is unproven.
- Duplicate signals do not create uncontrolled duplicate alerts.

---

## Phase 10 — DriftWatch product UI and CLI experience

**Objective:** build a focused product interface for model quality and investigation while leaving infrastructure charts in Grafana.

### Product navigation

1. **Overview:** recent request volume, quality status, open regressions and recent alerts.
2. **Requests:** searchable request list with status, latency, model/prompt references and trace link.
3. **Request detail:** retrieval evidence, generation metadata, usage and optional redacted content.
4. **Evaluations:** dataset runs, metric breakdown, claim-level groundedness and judge-validation context.
5. **Comparisons:** baseline vs candidate prompt/model with paired deltas.
6. **Release gates:** policy, decision, failed thresholds and downloadable report.
7. **Alerts:** lifecycle, severity and deduplicated groups.
8. **Investigation:** linked prompt/model/config changes and affected requests.
9. **ML drift:** feature-level PSI/KS, label coverage and delayed performance metrics.
10. **Settings:** local project configuration, provider availability and retention settings only as needed for v1.

### UI requirements

- Clear empty/loading/error states.
- Explicit distinction between measured, estimated and unavailable data.
- Time-zone-aware timestamps with UTC stored internally.
- Pagination and bounded query windows.
- Links between request, trace, evaluation and alert records.
- No invented data or fabricated successful states.
- Accessible color contrast and keyboard navigation.
- UI tests for critical flows.

### CLI requirements

Provide a small CLI for:

- Health check.
- Dataset validation.
- Evaluation run.
- Prompt/model comparison.
- Release check.
- Failure-injection benchmark run.
- Report export.

### Acceptance gate

- A reviewer can navigate from an alert to its evidence and representative requests.
- A reviewer can compare two prompt/model versions and open the release decision report.
- No infrastructure-only Grafana functionality is duplicated in the product UI.
- Empty and failed backend responses are handled honestly.
- Critical UI flows have automated tests.

---

## Phase 11 — End-to-end hardening, load testing and one-command demo release

**Objective:** prove the complete system can be installed, exercised, measured and understood by someone who did not build it.

### A. Reliability and security

- Verify configuration and secrets handling.
- Test invalid tokens, malformed payloads, oversized requests and rate limits.
- Test DB/Redis restarts and worker recovery.
- Verify migrations from a clean database.
- Verify retention and deletion behavior for captured content.
- Check CORS and local network exposure.
- Pin container image tags and dependency lockfiles.
- Add container health checks and deterministic startup dependencies.
- Add backup/export instructions for the demo database if required.

### B. Load test

Use Locust or an equivalent tool. Run a documented matrix, for example 1, 5, 10 and 25 concurrent clients, adjusted to actual machine capability.

Measure:

- Ingestion requests/second.
- Events accepted/second.
- Events durably processed/second.
- API P50/P95/P99 latency.
- Worker processing duration.
- Queue depth and oldest pending age.
- Error and retry rates.
- Dead-letter count.
- Duplicate-event behavior.
- Time for the queue to drain after load stops.

Publish test machine, OS, Docker/runtime versions, payload size, event mix, concurrency, duration, worker count and configuration. Separate API throughput tests using synthetic events from end-to-end LLM tests; model generation latency must not obscure ingestion throughput.

Do not claim events are processed just because the API returned an accepted response. Verify durable processing counts and reconciliation totals.

### C. Docker Compose demo

The documented default should start:

- DriftWatch API
- DriftWatch worker
- PostgreSQL + pgvector
- Redis
- Prometheus
- Grafana
- OpenTelemetry Collector
- Local trace backend
- DriftWatch frontend
- Sample RAG app

Ollama can run on the host or via an optional container profile. On Windows, document the chosen host/container networking path and verify it on a clean setup. Do not assume that a container can reach a host-local Ollama endpoint without configuring and testing it.

### D. Seeded demo journey

A first-time reviewer should be able to:

1. Start the stack.
2. Verify service health.
3. Load seed documents and the fixed RAG dataset.
4. Send several normal RAG queries.
5. See requests and traces arrive.
6. Open Grafana and inspect service health.
7. Run a baseline evaluation.
8. inject a deliberately degraded prompt or retrieval configuration.
9. Observe the quality regression and alert.
10. Run the release gate and see it fail.
11. Open the alert and trace it to affected requests and prompt/model versions.
12. Run the failure benchmark and view its report.
13. Run the classical-ML drift demonstration.

### E. Documentation and public evidence

- README with architecture diagram and quick start.
- One-command setup instructions.
- Windows-specific setup and Ollama connectivity guidance.
- `.env.example` and model pull instructions.
- Troubleshooting guide.
- API and SDK examples.
- Dataset and metric definitions.
- Failure-injection benchmark methodology and raw results.
- Load-test methodology and raw results.
- Limitations and known issues.
- Short screen-recorded demo showing an alert firing and a release gate failing.

### Acceptance gate

- Clean-start Docker Compose workflow succeeds from documented prerequisites.
- Seed/demo sequence works without paid API keys.
- At least one RAG regression is detected and blocks a candidate release.
- At least one failure benchmark report includes misses and false alarms.
- Classical ML drift demo works independently of the LLM pipeline.
- Load test report includes reproducible configuration and measured outcomes.
- No known critical data-loss, duplicate-processing or secret-exposure bug remains.
- README claims match actual implementation and evidence.

---

## 5. Continuous quality requirements for every phase

These are not deferred to the final hardening phase. Every phase must add appropriate tests and documentation.

### Test layers

- **Unit:** pure functions, validators, metrics, evaluators, detectors and policy decisions.
- **Contract:** SDK/API schemas, event versions, provider adapter contracts and OTel mapping.
- **Integration:** PostgreSQL, Redis, migrations, workers and API interactions.
- **End-to-end:** a real sample request through ingestion to persistence and UI/query APIs.
- **Failure:** restarts, timeouts, duplicate deliveries, malformed messages and unavailable dependencies.
- **Regression:** fixed golden datasets and known detector scenarios.

### Minimum CI checks

1. Formatting and lint.
2. Static type checks.
3. Unit tests.
4. Contract/schema tests.
5. Integration tests using service containers where practical.
6. Database migration check.
7. Frontend lint/type/build/test.
8. Docker image build.
9. Secret scanning or equivalent repository check.
10. Deterministic release-gate engine tests.

A hosted CI runner should not claim to run live Ollama inference unless it actually provisions the model and runtime. The model-backed release gate can run locally or on an appropriately configured self-hosted runner. Public GitHub repositories have different Actions billing treatment from private repositories; confirm current account limits before assuming all hosted CI usage is free.

### Required phase completion report

Every Claude Code phase must finish with:

- Verdict: PASS / PASS WITH LIMITATIONS / FAIL.
- Scope implemented.
- Files added/changed.
- Architecture decisions made or changed.
- Exact commands executed.
- Test results with counts.
- Build/type/lint results.
- Manual validation performed.
- Known gaps and risks.
- Evidence paths (logs, reports, screenshots or generated artifacts).
- Confirmation that no future phase was implemented without authorization.
- Recommended next phase, without starting it.

---

## 6. Phase execution protocol for Claude Code

Do not give Claude Code one enormous prompt to build the entire product. Use a controlled prompt sequence for each phase.

### Prompt A — Reconnaissance and phase planning

Claude Code inspects the current repository, identifies relevant files and dependencies, maps the phase requirements to the existing implementation, and proposes a file-level plan. It must not edit files unless the prompt explicitly authorizes documentation-only changes.

### Prompt B — Implementation

Authorize only the approved phase. Require minimal, cohesive changes, tests alongside implementation, migration updates where needed, documentation updates and backward compatibility where applicable. Do not allow work to spill into later phases.

### Prompt C — Independent validation

Ask Claude Code to test the phase as an auditor, not as its author. It must run commands, inspect actual outputs, test negative paths and report evidence. It must not modify code during the first validation pass.

### Prompt D — Remediation

Only after reviewing the validation report, authorize fixes for identified defects. Require regression tests for every defect.

### Prompt E — Phase closeout

Require the standardized completion report, a clean git diff review, updated project status and a recommendation for the next phase. Do not automatically begin that next phase.

### Mandatory prompt constraints

- Inspect before editing.
- Preserve uncommitted user changes.
- Never delete or replace files wholesale without explaining why and obtaining approval where destructive.
- Do not fabricate test results, screenshots, benchmark figures or successful API calls.
- Do not mark skipped tests as passed.
- Do not hide known failures behind broad exception handling or loose mocks.
- Do not implement future-phase features.
- Keep providers optional and local inference as the default.
- Do not introduce a new dependency without explaining why it is needed.
- Pin dependencies and update lockfiles deliberately.
- Keep privacy-safe telemetry defaults.
- Update docs and tests in the same phase as the behavior they describe.

---

## 7. Suggested milestone sequence and dependencies

| Order | Phase | Depends on | Main proof |
|---:|---|---|---|
| 0 | Repository audit and architecture freeze | Existing repo/environment | Accurate baseline and approved design |
| 1 | Engineering foundation and contracts | Phase 0 | Clean build, schemas and CI baseline |
| 2 | Database and ingestion pipeline | Phase 1 | Idempotent end-to-end event processing |
| 3 | Local RAG, provider gateway and tracing | Phase 2 | Real RAG request with correlated trace/event |
| 4 | Operational observability | Phases 2–3 | Metrics, Grafana and honest cost accounting |
| 5 | Evaluation and groundedness | Phase 3 | Human-validated evaluation report |
| 6 | Versioning and release gate | Phases 4–5 | Candidate regression fails policy gate |
| 7 | Failure-injection benchmark | Phases 5–6 | Detection metrics and time-to-detect report |
| 8 | Classical ML drift | Phase 2 foundation; independent of LLM eval | PSI/KS plus delayed-label demonstration |
| 9 | Alerting and root-cause evidence | Phases 4–8 | Alert links to concrete evidence |
| 10 | Product UI and CLI | Phases 4–9 | Complete investigation and comparison journey |
| 11 | Hardening, load test and demo release | All previous phases | Reproducible zero-paid-API demonstration |

Some work may overlap only when its contracts are already stable. Do not skip a dependency gate to save time.

---

## 8. What counts as “done” for DriftWatch v1

DriftWatch v1 is complete only when all of the following are demonstrated:

- [ ] A clean local setup works using documented prerequisites.
- [ ] A real RAG request uses local Ollama and produces correlated telemetry.
- [ ] FastAPI → Redis Streams → worker → PostgreSQL path works with retries and idempotency.
- [ ] Prometheus/Grafana show operational metrics without unbounded labels.
- [ ] OpenTelemetry traces can be followed across retrieval and generation.
- [ ] Token and cost reporting distinguishes measured, estimated and unknown values.
- [ ] Groundedness evaluation is backed by a human-labelled validation set.
- [ ] Prompt/model release gate compares a candidate against a fixed baseline and blocks a known regression.
- [ ] Failure injection reports TP, FP, TN, FN, precision, recall, F1 and time-to-detect.
- [ ] A benign input shift is tested to avoid equating drift with performance loss.
- [ ] One classical ML model has PSI/KS monitoring and delayed-label evaluation.
- [ ] Alerts link to relevant request, trace and version evidence.
- [ ] Product UI is separate from Grafana's infrastructure role.
- [ ] CI tests DriftWatch itself and clearly distinguishes fixtures from live model inference.
- [ ] Load-test methodology and measured results are published honestly.
- [ ] `docker compose up` starts the demo stack from documented prerequisites without paid API credentials.
- [ ] A short demo recording shows a failure, an alert and a blocked release.
- [ ] Known limitations are documented.

## 9. Recommended first implementation action

Start with **Phase 0 only**. Give Claude Code an audit-and-planning prompt that prohibits implementation changes. Review its findings and freeze the actual architecture against the repository that exists today. Only then write the Phase 1 prompt.

This roadmap is the v1 planning baseline. Changes are allowed, but every change should be recorded as an architecture decision with the reason, impact, migration path and affected phase gates.
