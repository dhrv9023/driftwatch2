# ADR-0009: Stack and service topology

- **Status:** Accepted, 2026-12-18. Approved by the project owner in conversation on that date.
- **Date:** 2026-12-14 (written); 2026-12-18 (accepted)
- **Source:** the stack is given by docs/ROADMAP.md §2; the rationale and rejected alternatives below are added here because CLAUDE.md requires a reason and a rejected alternative for every significant decision.

## Context

The roadmap fixes the topology: SDK → FastAPI ingestion → Redis Streams → consumer-group workers → PostgreSQL, with Prometheus/Grafana for infrastructure metrics, OpenTelemetry for traces, Ollama for inference, and a React UI. It does not say why, or what was rejected. The project must be defensible in interviews and must run on a 16 GB / 4 GB-VRAM home machine (ADR-0011).

## Decisions

| # | Decision | Reason | Rejected alternative (and why) |
|---|---|---|---|
| 1 | **Python + FastAPI** for the ingestion and product APIs, the SDK, workers and evaluators | One language across SDK, API, evaluators and the later scikit-learn work; typed validation and OpenAPI come with the framework | **Flask:** no built-in typed validation/schema generation. **Django:** heavier than needed for an event API. **Node/NestJS:** splits the backend across two languages |
| 2 | **Redis Streams with consumer groups** as the queue | Gives at-least-once delivery, pending-entry recovery and replay with one small service; fits the roadmap's goal of demonstrating idempotent processing | **Kafka/Redpanda:** operational weight on a laptop that also runs a model. **RabbitMQ:** adds a service without clear benefit over Streams here. **PostgreSQL `SKIP LOCKED` queue:** viable and simpler, rejected because the portfolio goal is to show stream semantics (acknowledged trade-off). **In-process queue:** loses events on crash |
| 3 | **PostgreSQL** as system of record, with **pgvector** for the sample RAG | One datastore for relational records and vectors; strong constraints give idempotency (unique event id) | **SQLite:** weak concurrency story for API plus workers. **ClickHouse/Timescale:** extra service for a data volume that does not need it. **Separate vector DB (Qdrant, Chroma):** another service to run and reason about |
| 4 | **Ingest accept path depends on Redis only**, not PostgreSQL. Project-token checking uses local configuration, not a database lookup | An outage of PostgreSQL must not stop acceptance of events (they queue durably, ADR-0004) | **Write-through to PostgreSQL in the API:** couples availability and violates "no expensive work during ingestion" (roadmap Phase 2 §B) |
| 5 | **Prometheus + Grafana** for infrastructure only; product views in the DriftWatch UI | Matches roadmap principle 6 and the Grafana/UI split (§2.2) | **Putting request-level data in Prometheus:** unbounded cardinality. **Duplicating Grafana panels in the UI:** wasted effort |
| 6 | **OpenTelemetry SDK + Collector**, with an internal mapping layer for GenAI attributes (versions pinned) | The GenAI conventions are still evolving (roadmap Phase 3 §D); an adapter isolates churn | **Vendor SDK/proprietary tracing:** conflicts with local-first |
| 7 | **JSON Schema (or an equivalent language-neutral contract) as the event contract source of truth**; format finalised in Phase 1 | Python and TypeScript must share contracts; the frontend arrives late (ADR-0013) | **Python types only:** forces re-declaration in TypeScript |
| 8 | **Detectors and evaluators run outside the ingestion request path** (worker roles or jobs); worker-role versus separate-service is **TBD (Phase 6A)** | Keeps ingestion fast and isolates GPU/CPU-heavy judge work | **Synchronous evaluation in the API:** forbidden by roadmap Phase 2 §B |

## Decisions deliberately left open (with the phase that closes them)

Python version and package manager (Phase 1); migration tool (Phase 1/2); async model of the worker (Phase 2); trace backend, Jaeger or equivalent (Phase 3); alert delivery component for operational alerts (Phase 4); detector method and runner placement (Phase 6A).

## Consequences

- Redis Streams requires explicit durability and trimming rules (ADR-0004).
- Using one language limits TypeScript to the UI.
- PostgreSQL carries both relational and vector workloads; the sample app's vectors use a separate schema or database from DriftWatch's own tables (recommended in Phase 3 planning, not decided here).

## Migration path

None (no existing code).
