# ADR-0019: Phase 3 decisions (model gateway, sample RAG application, traces)

- **Status:** Accepted under standing delegation, **owner review pending** (2026-12-25). Until the owner confirms it, it does not override the roadmap or any accepted ADR.
- **Date:** 2026-12-25
- **Source:** the owner's Phase 3 prompt (standing delegation); roadmap Phase 3; ADR-0009, ADR-0010, ADR-0011, ADR-0014
- **Affected gates:** P3-1 to P3-11; proposes P3-12

## Context

Phase 3 needs a real AI workload that sends correlated spans and events. The accepted ADRs fix the frame: a small provider interface with a stub (ADR-0010), a small openly licensed technical corpus (ADR-0014), vectors kept apart from DriftWatch's tables (ADR-0009), and optional services outside the default Compose profile (ADR-0011). They leave the values below open.

## Decision

The full reasoning, consequence and reversal cost of each is in [docs/phase-3/PLAN.md](../phase-3/PLAN.md) section 2, under the same number.

| # | Decision | Rejected |
|---|---|---|
| D1 | Two workspace members: `packages/providers`, `apps/sample-rag` | One package for both |
| D2 | `ModelProvider` with one error type whose kinds are the contract's `error_type` values | Ollama's OpenAI-compatible endpoint (no digest) |
| D3 | The stub is the default provider | Ollama as default |
| D4 | The Ollama address is limited to loopback and `host.docker.internal` | Any URL |
| D5 | Answers use a JSON schema; output that does not match is an error | Parsing free text |
| D6 | Corpus: 14 files of the Prometheus v3.17.0 documentation, Apache-2.0 | PostgreSQL and Redis documentation |
| D7 | Source ids from path and chunk number | Random ids |
| D8 | Chunking by heading and paragraph, 1,200 characters, overlap 150, version = hash of the configuration | Fixed windows |
| D9 | Cosine, exact scan, `top_k` 4, minimum similarity 0.0 | HNSW index |
| D10 | Migration `0002`: schema `sample_rag` in the same database | A second database |
| D11 | Manual spans, names from semantic-conventions-genai v0.1.0, one mapping module | Automatic instrumentation |
| D12 | Three events per question in one batch | One event per question |
| D13 | A telemetry failure never fails an answer, and is counted | Failing the request |
| D14 | One Compose variable feeds the capture allowlist of all three services; default empty | Capture on by default in the profile |
| D15 | Pattern redaction in the app before the event exists, and in the API before the queue write | Only in the worker |
| D16 | Propose gate P3-12 for the VM-memory re-measurement | A plan item only |
| D17 | Captured content is cleared after 30 days by the worker | A manual script; deleting rows |
| D18 | Collector, then Jaeger 2 with in-memory storage | App straight to Jaeger; Tempo |
| D19 | One optional Compose profile, `sample` | Adding to the default profile |
| D20 | The official OTLP/JSON HTTP exporter | The protobuf exporter (11 new packages, limit 8) |
| D21 | Memory refusals in the rate and depth calls become `backpressure`; other Redis errors stay `internal` | Everything `queue_unavailable` |
| D22 | Image digests are refreshed by hand, once per phase or for an advisory | An update bot |
| D23 | The sample app has its own documented error codes | New registry codes |

Models are chosen by the procedure in [MODEL-SELECTION.md](../phase-3/MODEL-SELECTION.md); the result is added here as a dated addendum.

## Consequences

- Eight new Python packages, two images, up to 5.91 GB of models.
- D6, D7 and D8 become expensive to change once Phase 5 labels refer to these source ids.
- The contract, the error registry and the default Compose profile are unchanged.
- Redaction by pattern is best effort. It reduces accidental exposure; it is not a guarantee.

## Migration path

Migration `0002` adds a schema and an extension and changes no existing table.
