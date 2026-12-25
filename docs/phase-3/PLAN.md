# Phase 3 plan: local model gateway, sample RAG application, OpenTelemetry traces

- **Status:** written 2026-12-25 on `phase-3/implementation`. The decisions below were made by the builder under the owner's standing delegation; **owner review pending**. They are also listed in [ADR-0019](../ADR/0019-phase-3-decisions.md).
- **Authority:** CLAUDE.md, then accepted ADRs with addenda, then docs/PHASE_GATES.md, then docs/ROADMAP.md. Where a source is silent, the narrowest reading is taken and recorded.
- **Evidence kinds:** `stub` (stub provider), `fixture` (no model involved), `live-model` (Ollama, home laptop only).

## 1. Scope

A small question-answering application over a fixed document collection. It calls a local model through a provider interface, and sends correlated spans to a trace backend and correlated events to DriftWatch through the released contract 1.0.

**Out of scope** (ROADMAP Phase 3 "Do not build", PHASE_GATES Phase 3): multiple cloud providers, agents, tools, complex orchestration. Also not built: evaluation or a judge (Phase 5), Prometheus and Grafana dashboards or alerts (Phase 4), detectors (Phase 6A), any UI (Phase 10A), streaming answers and a reranker (not named in the roadmap).

### 1.1 Gates and their evidence

Gate wording is in docs/PHASE_GATES.md and is not repeated in full, so that it cannot drift.

| Gate | Test, proof or measurement | Kind |
|---|---|---|
| P3-1 real RAG request with Ollama | `poe proof-rag --live`: request, answer metadata, model tag and digest | live-model |
| P3-2 correlated spans in the trace backend | integration test reads the trace back from Jaeger and checks the parent links; exported trace JSON. The gate asks for a **human-captured** screenshot: only the owner can supply it | stub, live-model |
| P3-3 event carries the same request and trace ids | contract test on the mapping; integration test compares the PostgreSQL rows with the Jaeger trace | stub |
| P3-4 failure, timeout, model not installed | one stub test per error kind with its error event; Ollama adapter tests against a mock transport; one live check for a model that is not installed | stub, live-model |
| P3-5 stub tests without a model | CI: unit, contract and the Linux integration job | stub |
| P3-6 capture off by default, redaction, retention | tests: default off; on for one project and off for another; canaries absent from logs, spans, errors, metrics and database; redaction before enqueue and export; retention purge. Kill proofs | fixture |
| P3-7 pgvector, explicit top-k and similarity, versioned chunking | integration test with real pgvector | stub |
| P3-8 corpus, licence, ids, questions, answers | data files with a checksum manifest; a test checks every id and hash | fixture |
| P3-9 pinned OTel and convention versions, mapping tests | uv.lock; mapping contract tests against attribute names taken from the pinned release | fixture |
| P3-10 Compose services and Ollama connectivity | integration test of the profile; connectivity check from the container | stub, live-model |
| P3-11 model chosen by measurement | [MODEL-SELECTION.md](MODEL-SELECTION.md) | live-model |
| **P3-12 (proposed row, D16)** VM memory re-measured with a working sampler and the chosen model | [VM-REMEASUREMENT.md](VM-REMEASUREMENT.md) | live-model |

## 2. Decisions

Each names the choice, one rejected alternative, the reason, the consequence, and how costly it is to reverse.

| # | Choice | Rejected, and why | Consequence | Reversal |
|---|---|---|---|---|
| **D1** layout | `packages/providers` (interface, stub, Ollama) and `apps/sample-rag` (application) | Everything in one app: the Phase 5 judge needs the provider without the RAG code (ADR-0010) | Two more workspace members | cheap |
| **D2** provider interface | `ModelProvider` with `chat`, `embed`, `identity`, `close`. One `ProviderError` whose `kind` is exactly one of the contract's six `error_type` values | Ollama's OpenAI-compatible endpoint: it does not return the model digest, which ADR-0010 item 5 needs | The error kind needs no translation before it enters an event | cheap |
| **D3** default provider | `stub`; the stub hashes words into vectors and answers from the passages it is given | Ollama by default: ADR-0011 makes the stub the development default | A live run is an explicit setting | cheap |
| **D4** Ollama address | `DRIFTWATCH_OLLAMA_URL`, accepted only for `127.0.0.1`, `localhost`, `[::1]` or `host.docker.internal` | Any URL: prompts could be sent to another machine by a typing error | Fails closed at start-up | cheap |
| **D5** structured answers | Ollama's `format` with a JSON schema `{answer, citations}`; output that does not match is a provider error of kind `other` | Free text with citation markers: parsing is guesswork | P3-11 can measure structured output directly | cheap |
| **D6** corpus | 14 Markdown files of the Prometheus documentation, release v3.17.0, commit `09044a3c117f4690a75518ae0ef591a9c7181939`, Apache-2.0, unmodified, with LICENSE and the part of NOTICE that concerns the pages | PostgreSQL documentation (SGML, needs a converter); Redis documentation (share-alike licence, the ADR-0014 objection to Wikipedia) | About 90 KB, checked by SHA-256 | cheap before Phase 5 labels exist, expensive after |
| **D7** source ids | `prom/<path>` for a document, `prom/<path>#<n>` for a chunk | Random ids: not reproducible | Stable while corpus and chunking version are unchanged | expensive after Phase 5 |
| **D8** chunking | By heading, then paragraph, at most 1,200 characters, overlap 150, never inside a code fence unless the fence alone is too long. Version = hash of the parameters and algorithm number | Fixed-size windows: cut code samples in half | `retrieval_config_version` changes whenever chunking, embedding model, top-k or threshold changes | cheap |
| **D9** retrieval | Cosine similarity, exact scan, `top_k` 4, minimum similarity 0.0 (explicit, no filtering), both settings | HNSW index: approximate and pointless for about 100 rows | Deterministic retrieval | cheap |
| **D10** vector storage | Migration `0002`: extension `vector`, schema `sample_rag`, in the same database | A second database: another credential and migration chain (ADR-0009 allows either) | The down migration drops the schema | cheap |
| **D11** spans | `POST /v1/ask` (server) with children `retrieval` (which contains `embeddings`), `prompt_construction`, `chat`, `response_completion`; the names of semantic-conventions-genai **v0.1.0**, commit `d0e74ba6c48bcc4ded473b1828a8212f06b23753`, held in one mapping module | Automatic instrumentation packages: more dependencies and less control over content | Conventions are still "Development"; one module changes when they do | cheap |
| **D12** events | Three per question: `request`, `retrieval`, `model_invocation`, one batch, through the SDK and the API. Each carries `request_id`, `trace_id` and its own span's `span_id` | One event per question: loses retrieval timing | Volume is three times the number of questions | cheap |
| **D13** telemetry failure | Never fails an answer. Undelivered events are counted, logged by id, and visible in `/readyz` as `degraded` | Failing the request: an observability tool must not break its host | A lost event is visible, not silent | cheap |
| **D14** capture | One variable, `DW_CAPTURE_ALLOWLIST` (default `[]`), gives the same list to API, worker and sample app, so Compose cannot create a mismatch (F7). The documented live run sets `["sample-rag"]` | Capture on by default in the profile: breaks "off by default" | If API and worker are configured apart by hand, the worker still dead-letters the event: it is kept and visible, never stored without permission | cheap |
| **D15** redaction | One function in `driftwatch_core`. The sample app applies it before building an event. The API applies it again to accepted content before the queue write. Spans never carry content. Patterns: email addresses, bearer and basic credentials, private-key blocks, common API-key shapes, `password=`-style pairs, IPv4 addresses other than loopback | Redacting in the worker only: Redis writes to disk first | Pattern matching is best effort and is documented so | cheap |
| **D16** P3-12 | Add the row above to the Phase 3 gates | Only a plan item: easier to overlook at closeout | The owner decides at closeout | cheap |
| **D17** retention | `DRIFTWATCH_CONTENT_RETENTION_DAYS`, default 30. The worker clears `content` of older rows once an hour; rows and citations stay | A script nobody runs; deleting whole rows (loses metrics) | Dead-letter entries are not covered (never trimmed, ADR-0018 D13). Reported to the owner | cheap |
| **D18** trace path | App to OpenTelemetry Collector to Jaeger 2 with in-memory storage | App straight to Jaeger: the gate asks for a collector; Tempo needs Grafana (Phase 4) | Traces are lost on restart | cheap |
| **D19** Compose | One optional profile `sample`: sample app, Collector, Jaeger. The default profile is unchanged. Membership is confirmed by the memory figures of VM-REMEASUREMENT condition R | Adding them to the default profile: ADR-0011 keeps it to four services | `docker compose --profile sample up --wait` | cheap |
| **D20** exporter | The official OTLP/JSON HTTP exporter | The protobuf exporter: 11 new packages against a limit of 8, for the same data | Its version is a beta (0.67b2), like all OTel Python exporters of that line | cheap |
| **D21** unmapped Redis errors (F1 follow-up) | A refusal for memory in `take_rate` and `depth` becomes `backpressure`; every other Redis error stays 500 `internal`. | Mapping everything to `queue_unavailable`: tells clients to retry a permission or programming error forever | Existing codes only | cheap |
| **D22** image digests (F11) | Written policy: refresh once per phase and for a relevant advisory, by hand, one image per commit, with the integration suite as the check | An update bot: an account and pull requests nobody asked for | Digests are not changed in this phase | cheap |
| **D23** sample API errors | Internal, documented codes; not the registry, which belongs to the ingestion API | New registry codes: a released file | `docs/phase-3/sample-rag.md` lists them | cheap |

**Contract gaps.** None blocks this phase. Two workarounds: contract 1.0 has no field for top-k or similarity scores, so they go in `attributes` (`top_k`, `passages_returned`, `best_similarity`); it has no field for the embedding model, so the `retrieval` event names it in `provider_name`, `model_id` and `model_version`.

## 3. Dependencies, images, models

### 3.1 Python packages: 8 new, counting everything they pull in

All Apache-2.0 except urllib3 (MIT). `opentelemetry-api` 1.46.2 is already in uv.lock and becomes a direct dependency. No existing package produces OpenTelemetry spans.

| Package | Version | Why |
|---|---|---|
| opentelemetry-sdk | 1.46.2 | creates and batches spans (P3-9) |
| opentelemetry-exporter-otlp-json-http | 0.67b2 | sends spans to the Collector |
| opentelemetry-semantic-conventions | 0.67b2 | required by the SDK |
| opentelemetry-exporter-otlp-common | 0.67b2 | required by the exporter |
| opentelemetry-exporter-otlp-json-common | 0.67b2 | required by the exporter |
| opentelemetry-exporter-http-transport | 0.67b2 | required by the exporter |
| opentelemetry-proto-json | 0.67b2 | required by the exporter |
| urllib3 | 2.8.1 | required by the exporter's transport |

Not added: the `pgvector` package (a vector is passed as text and cast), an Ollama client (httpx is already present), any RAG framework.

### 3.2 Images: 2 new (limit 3)

| Image | Digest | Compressed size (amd64) | Licence |
|---|---|---|---|
| otel/opentelemetry-collector 0.167.0 | `sha256:5aa3a4501ec3748a48ec7bc1558ce8803d8250f3f859cd8fbc789f3f771dac83` | 45 MiB | Apache-2.0 |
| jaegertracing/jaeger 2.23.0 | `sha256:3823829974ccfc2485d2e48b165579091f32295022ae80ca49704e2f4834116e` | 54 MiB | Apache-2.0 |

### 3.3 Models: at most 5.91 GB new (limit 6 GB)

| Model | Manifest | Size | Licence | Purpose |
|---|---|---|---|---|
| granite4:3b | `89962fcc7523` | 2.10 GB | Apache-2.0 | chat candidate |
| phi4-mini | `78fad5d182a7` | 2.49 GB | MIT | chat candidate |
| qwen2.5:1.5b | `65ec06548149` | 0.99 GB | Apache-2.0 | chat candidate |
| nomic-embed-text:v1.5 | `0a109f422b47` | 0.27 GB | Apache-2.0 | embedding candidate |
| all-minilm:l6-v2 | `1b226e2802db` | 0.05 GB | Apache-2.0 | embedding candidate |
| qwen2.5:3b (present) | `357c53fb659c` | 1.93 GB | **Qwen Research** (not permissive) | reference only |
| qwen2.5:7b (present) | `845dbda0ea48` | 4.68 GB | Apache-2.0 | larger than the GPU's memory; P2-17 observation |

Full digests are recorded with the evidence.

## 4. Phase 3 rows of the TBD register

| # | Row | Assignment |
|---|---|---|
| 1 | One Windows CI run failed once (S4) | **Accept.** Not seen again. CI now names a failing test, so a recurrence can be diagnosed |
| 2 | Does the host honour `fsync` under WSL2 (S3) | **Defer to Phase 11A.** Needs a real power cut, which risks the owner's data. The documented claim stays "simulation" |
| 3 | `verify-wheel` checks only core | **Do, Stage D** |
| 4 | Restart scenario with clients sending during the outage | **Do, Stage D** |
| 5 | Usage example against the real stack | **Do, Stage D** |
| 6 | F5 limits at the boundary | **Do, Stage D** |
| 7 | F6 untested paths | **Do, Stage D** |
| 8 | F7 allowlist through Compose, mismatch | **Do, Stage B** (D14) |
| 9 | F9 SIGTERM during an outage | **Do, Stage D** |
| 10 | F10 retry test asserts configuration | **Do, Stage D** |
| 11 | F11 image digest policy | **Do, Stage D** (D22) |
| 12 | Audit items not verified | **Do, Stage D:** dead-letter write failure, SIGTERM in mid-batch, quote characters in names. **Done:** CI failures readable without login (`0cadac7`). Power loss: see row 2 |
| 13 | VM-memory re-measurement | **Do, Stage H** (P3-12) |
| 14 | Sampler defect | **Do:** replaced and proven in Stage D, used in Stage H |
| 15 | Unmapped Redis error classes | **Do, Stage D** (D21; owner review) |
| 16 | Models, chunking, top-k, corpus, retention, redaction, trace backend | **Do:** D6 to D9, D15, D17, D18; models in Stage F |
| 17 | Compose membership of Collector and sample app | **Do:** D19, confirmed by measurement in Stage H |

## 5. Tests and kill proofs

- **Unit and contract** (both systems, no Docker, no model): settings, provider errors, stub determinism, Ollama adapter over a mock transport (timeout, refused, 404, 500, invalid JSON, empty, very long, wrong vector size), chunking, corpus manifest, prompt, mapping, redaction, sample API.
- **Integration** (Linux CI and home, stub provider): full profile, index and ask, trace read back from Jaeger, rows compared with the trace, capture on and off, Collector down, PostgreSQL and Redis restart, retention, migration up and down.
- **Kill proofs** (remove the protection, see the test fail, restore), only for privacy and contract rules: capture default, allowlist check in the sample app, redaction in the app, redaction in the API, no content in spans, no content in logs, error kind to contract value.

## 6. Risks, assumptions, limits

| Risk | Response |
|---|---|
| 4 GB GPU shared with the desktop | Candidates near 2 GB; the GPU share is recorded; live runs with other work stopped |
| 4 GB Docker VM must also hold three more services | Memory limits on the new containers; condition R of the re-measurement |
| Conventions change | Pinned release, one mapping module, contract test |
| Reference answers are drafted by the builder | Marked "owner review pending"; ADR-0014 makes the labels the owner's work |
| A small model invents facts | Not judged here (Phase 5). Citations are checked only for existence among the retrieved passages |

**Cannot be verified here:** the human-captured screenshot (P3-2); "a clean home-machine setup" (P3-10) beyond clean containers and volumes; power-loss durability; answer quality beyond the 20 seeded questions.

## 7. Stages

A plan; B settings, providers, Compose; C application, telemetry, capture, tests; D backlog; E integration proof; F model choice (answer quality first, timed part in the measurement block); G records; H measurement block. Each stage ends with a push and green CI.
