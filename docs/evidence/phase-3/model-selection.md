# Phase 3 Stage F: model choice (P3-11)

Procedure and thresholds: [MODEL-SELECTION.md](../../phase-3/MODEL-SELECTION.md), written before the first run and not changed. Home laptop, 2026-12-25, kind `live-model`, commit `9b72bea` (chat); the embedding part ran from `1280c77` with an uncommitted fix to the script itself, committed in `9b72bea`. Raw records: [model-selection-embedding.json](outputs/model-selection-embedding.json), [model-selection-chat.json](outputs/model-selection-chat.json). Answers were scored in memory and not stored.

## Choice

- **Chat: `qwen2.5:1.5b`**, digest `65ec06548149...`. The only candidate that passed F1 to F3. It then also passed F4 to F7 on a quiet machine ([results.md](p3-12/results.md)): p95 answer time 0.91 s, lowest Windows memory 3,004 MB, lowest VM memory 2,670 MiB, throughput 0.913 and latency 1.164 of the run without a model.
- **Embedding: `nomic-embed-text:v1.5`**, digest `0a109f422b47...`.

The application's default was `granite4:3b` before this measurement and is now `qwen2.5:1.5b`.

## Chat models

| Model | F1 licence | GPU share | F2 fits | Well formed (F3) | Score of the 3 passes | Facts, median | Cites an expected document | Tokens/s |
|---|---|---|---|---|---|---|---|---|
| granite4:3b | Apache-2.0, pass | 0.849 | **fail** | not run | not run | | | 31.4 |
| phi4-mini | MIT, pass | 0.635 | **fail** | not run | not run | | | 20.2 |
| **qwen2.5:1.5b** | Apache-2.0, pass | 1.0 | pass | 60 of 60 | 0.8833, 0.8833, 0.8833 | 0.833 | 60 of 60 | 90.9 |
| qwen2.5:7b | Apache-2.0, pass | 0.448 | **fail** | not run | not run | | | 7.1 |
| qwen2.5:3b (reference) | **fail**, Qwen Research | 1.0 | pass | 60 of 60 | 0.9358, 0.9533, 0.9533 | 0.933 | 60 of 60 | 50.3 |

- A model that failed F2 was not asked the questions, so nothing is known here about its answers.
- F2 fails for real, not through a rounding of the figure: the Ollama log shows layers of all three models left on the CPU. Ollama keeps about 1 GB of the 4 GB free. The browser that was open used no memory of this GPU.
- The reference model scored 0.07 higher. Its licence excludes it. **Owner decision:** whether a model for research use only is acceptable in this project.
- `qwen2.5:1.5b` missed a required fact in q07, q15, q17 and q18, the same in all three passes.

## Embedding models

| Model | Hit rate at 4 | Second pass |
|---|---|---|
| **nomic-embed-text:v1.5** | 20 of 20 | identical |
| all-minilm:l6-v2 | **failed**: refused a passage (HTTP 400) | not run |

`all-minilm` has a smaller context, and the application asks Ollama to refuse a text that does not fit rather than cut it silently. So this is a finding about the 1,200-character passages (D8), not about how well the model retrieves. A hit rate of 20 of 20 also means that these questions are too easy to separate good embedding models.

## The `qwen2.5:7b` observation of P2-17

It was background, not a result. It made the risk visible: about three times worse throughput and latency while the model was split between GPU and CPU. Filter F2 turns that into a rule that applies to every candidate, and the 7b model was measured again here under the same rule: 45 % on the GPU, 7.1 tokens per second.

## Runs that did not count

Two starts of the embedding part ended before any measurement: one refused because a model of the preceding proof was still loaded, one asked the database before the migration had finished. Both were faults of the scripts and are fixed.
