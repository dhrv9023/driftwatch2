# P3-11: model selection procedure and criteria

**DELEGATED criterion, owner review pending.** Written 2026-12-25, before any candidate was compared. Not edited after the first scored run; a change before that is a dated amendment. The commit that adds this file must be older than every output it judges.

## 1. Candidates

Chat: `granite4:3b`, `phi4-mini`, `qwen2.5:1.5b` (new); `qwen2.5:3b` and `qwen2.5:7b` (already present). Embedding: `nomic-embed-text:v1.5`, `all-minilm:l6-v2`. Tags, digests and licences: [PLAN.md](PLAN.md) section 3.3.

`qwen2.5:7b` enters through the P2-17 observation (about three times lower throughput and three times higher latency of the core stack while it generated). It is larger than the GPU's 4 GB, so filter F2 is expected to exclude it. F2 is measured for it once; it gets no further runs if it fails.

`qwen2.5:3b` is measured as the reference used by P2-17. Its licence fails filter F1, so it cannot be chosen.

## 2. Fixed parameters

`num_ctx` 4096, `num_predict` 512, `temperature` 0, `seed` 42, `keep_alive` 10 minutes, request timeout 120 s, prompt version and retrieval settings as committed with the application. The 20 seeded questions, each asked **3 times** per model, in file order. One model loaded at a time besides the embedding model. No tuning of the prompt for one candidate.

Before each model: record which models are resident; do not start if another session's model is loaded. Unload only what this procedure loaded.

## 3. Embedding model, chosen first

Figure: **hit rate at 4** = share of the 20 questions with at least one expected document among the four retrieved passages. The higher rate wins. Within 0.05, the smaller model wins. Retrieval is deterministic, so one pass is enough; a second pass must give identical results, or the run is INCONCLUSIVE.

## 4. Chat model

### Filters: all must pass

| Id | Filter | Threshold |
|---|---|---|
| F1 | Licence | Apache-2.0, MIT or BSD. The project is public and may be reused commercially |
| F2 | Fits the GPU | `/api/ps` GPU share at least 0.99 at `num_ctx` 4096 |
| F3 | Structured output | at least 57 of 60 answers match the JSON schema |
| F4 | Answer time | p95 of the whole `/v1/ask` request at most 20 s |
| F5 | Host memory | lowest Windows available memory at least 1,536 MB (P2-17 item C5) |
| F6 | VM memory | lowest VM available memory at least 400 MiB (P2-17 item C6), with a complete sampler record |
| F7 | Core stack beside the model | ingestion throughput at least 0.80 of the run without a model; p95 batch latency at most 1.50 times (P2-17 items C8 and C9 for condition C) |

F4 to F7 need a quiet machine and run in the Stage H block. F1 to F3 and the score do not.

### Score, for models that pass

`score = 0.7 x facts + 0.3 x citations`

- **facts:** each question lists 1 to 3 required facts, each with its accepted spellings, fixed in the question file before this comparison. The value is the mean share of facts found (case-insensitive, white space normalised).
- **citations:** share of answers that cite at least one expected document.

A failed or malformed answer scores 0 on both. The highest median of the three repetitions wins. **Tie rule:** within 0.05 of the best, the lower p95 answer time wins; if those are within 10 %, the smaller model.

If no candidate passes the filters, the result is **no choice**, with options for the owner. Thresholds are not relaxed.

## 5. What is recorded

Per model: tag, full digest, size, GPU share, load time, tokens per second, answer time (median, p95, range), schema failures, facts and citations per repetition, and every excluded or failed run. Answers are scored in memory and **not stored**.

## 6. Limits

String matching measures the presence of expected facts, not correctness of the whole answer. 20 questions written by the builder are a small sample. The result supports a default for this laptop, not a claim about the models.
