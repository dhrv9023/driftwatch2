# The sample RAG application

A small service that answers questions about Prometheus from 14 of its documentation pages. It exists so that DriftWatch has a real application to observe. Decisions: [ADR-0019](../ADR/0019-phase-3-decisions.md), with reasons in [PLAN.md](PLAN.md) section 2.

```text
question -> sample-app -> embed -> pgvector (top 4) -> prompt -> chat model -> answer with sources
                 |
                 +-- 3 events -> DriftWatch API -> Redis -> worker -> PostgreSQL
                 +-- 6 spans  -> OpenTelemetry Collector -> Jaeger
```

## Run it

Set these in your shell, never in a tracked file: `DRIFTWATCH_REDIS_PASSWORD`, `DRIFTWATCH_DATABASE_PASSWORD`, `DRIFTWATCH_DATABASE_OWNER_PASSWORD`, and the token of project `sample-rag` in two forms. `uv run --locked poe new-token sample-rag` prints both: the hash goes into `DRIFTWATCH_PROJECT_TOKEN_HASHES`, the token into `DRIFTWATCH_SAMPLE_API_TOKEN`.

```text
docker compose --profile sample up --build --wait
curl -s http://127.0.0.1:8100/v1/ask -H "content-type: application/json" -d "{\"question\": \"How long does Prometheus keep samples by default?\"}"
```

Traces are at `http://127.0.0.1:16686` (service `driftwatch-sample-rag`). They are kept in memory only.

The default provider is `stub`: no model, always the same answer. For a real model, install one in Ollama on the host and set:

| Variable | Default | Meaning |
|---|---|---|
| `DW_MODEL_PROVIDER` | `stub` | `stub` or `ollama` |
| `DW_CHAT_MODEL` | `qwen2.5:1.5b` | Ollama tag of the chat model |
| `DW_EMBEDDING_MODEL` | `nomic-embed-text:v1.5` | Ollama tag of the embedding model |
| `DW_OLLAMA_URL` | `http://host.docker.internal:11434` | Only this host or loopback is accepted, so a typing error cannot send a prompt to another machine |
| `DW_CAPTURE_ALLOWLIST` | `[]` | JSON list of project ids whose content may be stored. `["sample-rag"]` turns capture on for this application |
| `DW_CONTENT_RETENTION_DAYS` | `30` | Captured content older than this is cleared |
| `DW_TRACE_EXPORT` | `on` | `off` sends no spans |

**From a container to Ollama.** With Docker Desktop, `host.docker.internal` reaches a server on the host's loopback address, so Ollama stays bound to `127.0.0.1` and is not opened to the network. On Linux without Docker Desktop that name does not exist by default; that setup is not tested here.

The first question, or `/readyz`, builds the index: every document is cut into chunks and embedded once. A restart uses the stored index. With a real embedding model the first build took about 70 s on the home laptop, most of it loading the model; it runs in the background, and questions asked meanwhile wait for it.

## HTTP

| Request | Answer |
|---|---|
| `POST /v1/ask` with `{"question": "..."}`, 1 to 1,000 characters | 200 with `answer`, `citations`, `retrieved` (source ids and similarity), `model`, `prompt_version`, `retrieval_config_version`, `request_id`, `trace_id` |
| `GET /livez` | 200 while the process runs |
| `GET /readyz` | 200 `ready`; 200 `degraded` when the last events did not reach DriftWatch; 503 `not_ready` when the model or the index is missing. While the index is built, `index` is `building` |

A W3C `traceparent` header is continued. If no passage is found, the answer says so and no model is called.

### Error codes

These belong to this application. They are not in the DriftWatch error registry, which is for the ingestion API (D23). A body never repeats the question or a model's text. `error_type` is what the events carry; it is always a value of contract 1.0.

| Status | `error` | `error_type` | Meaning |
|---|---|---|---|
| 413 | `body_too_large` | no event | More than 16 KiB |
| 422 | `invalid_question` | no event | Not the form above |
| 503 | `model_not_installed` | `model_not_installed` | Ollama does not have the tag. Install it with `ollama pull` |
| 503 | `model_unavailable` | `unavailable` | Ollama does not answer |
| 504 | `model_timeout` | `timeout` | No complete answer in time |
| 502 | `model_invalid_request` | `invalid_request` | Ollama refused the request |
| 502 | `model_internal` | `internal` | Ollama failed |
| 502 | `model_other` | `other` | The output does not have the required form |
| 503 | `store_unavailable` | `unavailable` | PostgreSQL does not answer |
| 500 | `internal` | `internal` | An unexpected error; the log holds its type and the request id |

## Spans and events

| Span | Parent | Event |
|---|---|---|
| `POST /v1/ask` | the caller's span, if any | `request`, operation `rag.ask` |
| `retrieval` | `POST /v1/ask` | `retrieval`, operation `rag.retrieve` |
| `embeddings <model>` | `retrieval` | |
| `prompt_construction` | `POST /v1/ask` | |
| `chat <model>` | `POST /v1/ask` | `model_invocation`, operation `rag.generate` |
| `response_completion` | `POST /v1/ask` | |

An event is made from its finished span, so `trace_id`, `span_id` and `duration_ms` are the same in both. Every span also has `driftwatch.request_id`. Attribute names come from the OpenTelemetry GenAI conventions v0.1.0, which are still marked "Development"; only `mapping.py` knows them, and a contract test compares them with the pinned release.

Events are sent after the answer. If DriftWatch or the Collector is away, the answer is not affected: spans are dropped, and undelivered events are counted, logged by request id and shown by `/readyz`. **They are not kept for later**, so an outage of the API or Redis leaves a gap in the data.

## Content and privacy

- Questions, answers and passages are stored only if `sample-rag` is in `DW_CAPTURE_ALLOWLIST`. The list is empty by default.
- Captured text is redacted before the event is built, and again by the API before it writes to Redis. The patterns find private keys, bearer and basic credentials, `password=`-like pairs, common API-key shapes, credentials in URLs, e-mail addresses and IPv4 addresses other than loopback. **This is pattern matching: it does not find names, phone numbers or a secret of an unknown shape.**
- Spans never carry content. The application refuses attribute names outside a fixed list, and the Collector applies the same list again.
- The worker clears captured content after the retention time, at start and then every hour. The row, its figures and its source ids stay. Since Phase 4, dead-letter entries lose their content after the same time as well. **Not covered:** database backups, the PostgreSQL write-ahead log and the append-only file of Redis until Redis rewrites it.
- Content that makes the `request` event larger than `DRIFTWATCH_MAX_EVENT_BYTES` is left out. The event is sent with the attribute `content_omitted`.
- Of the W3C trace headers only `traceparent` is read. `tracestate` is free text and is ignored.

## The document collection

14 files of the Prometheus documentation, release v3.17.0, Apache-2.0, unmodified, with `LICENSE` and the part of `NOTICE` that concerns these pages (the rest lists program code of the Prometheus binary, and holds addresses of people). `corpus.json` records the source commit and a SHA-256 per file; a changed file is refused. `questions.json` has 20 questions with the documents that answer them, the facts an answer must contain and a reference answer. The reference answers were drafted by the builder; the owner reviewed them and approved them as written on 2026-12-26 (ADR-0014, gate P3-8).

`retrieval_config_version` changes when the chunking, the embedding model or its digest, `top_k` or the similarity threshold changes.
