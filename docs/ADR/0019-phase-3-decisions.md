# ADR-0019: Phase 3 decisions (model gateway, sample RAG application, traces)

- **Status:** **Accepted by the owner** (2026-12-26; see the addendum of that date). Written on 2026-12-25 under standing delegation.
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

## Addendum 2026-12-25: models (P3-11)

Chosen by the pre-registered procedure: chat `qwen2.5:1.5b` (the only candidate with a permissive licence that fits the GPU completely), embedding `nomic-embed-text:v1.5` (20 of 20 questions). Rejected: `granite4:3b`, `phi4-mini` and `qwen2.5:7b` (parts run on the CPU), `qwen2.5:3b` (licence for research only; it scored 0.95 against 0.88), `all-minilm:l6-v2` (refuses passages of the chosen size). The timed filters F4 to F7 are measured separately. Evidence: [model-selection.md](../evidence/phase-3/model-selection.md).

## Addendum 2026-12-26: measurement block (P3-11, proposed P3-12)

The chat model also passed F4 to F7, so its choice is final under the procedure. The VM-memory re-measurement passed its delegated criterion: at least 2,670 MiB of the VM and 3,004 MB of Windows memory stayed available, with the core and sample profiles and both models running. D19 (one optional profile for the Collector and the sample application) therefore stays as it is. Evidence: [results.md](../evidence/phase-3/p3-12/results.md).

## Addendum 2026-12-26: accepted by the owner

The owner reviewed and accepted D1 to D23 on 2026-12-26. This includes the chat model `qwen2.5:1.5b` over `qwen2.5:3b` (its licence is for research only), the beta trace exporter (D20), the shortened NOTICE of the corpus, redaction in the API (D15), and memory refusals as 503 `backpressure` (D21). Gate P3-12 (D16) is added. Conditions and limits:

- **D6, D7 (corpus and source ids):** chunking is frozen before any Phase 5 label exists, because a source id contains the chunk's position.
- **D14, D15 (capture and redaction; gate P3-6):** the closing audit found credential shapes that the patterns miss (F1). They are fixed in Phase 4. **Hard rule until the redaction gaps (audit F1) are fixed: no non-public text may be captured. The capture allowlist may contain only the public-corpus sample project (`sample-rag`).**
- **D17 (retention):** 30 days; dead-letter entries are not covered.
- **D19 (Compose profile):** built before the measurement that ADR-0011 asks for, and confirmed by it afterwards (note of 2026-12-26 in PHASE_GATES section 6).

Statements above that the owner's review is pending describe the state before this addendum.

## Addendum, 2026-12-26 (builder, under standing delegation; owner review pending)

- **D15 (redaction):** the credential shapes of audit F1 are fixed on branch `phase-4/implementation` (ADR-0020, row B2). The hard rule above is lifted for code from that branch onwards; earlier code stays under it. What redaction does not find: [redaction.md](../phase-4/redaction.md).

**Note, 2026-12-26:** the owner confirmed the lifting of the hard rule, with a caveat: ADR-0020, addendum "accepted by the owner".
