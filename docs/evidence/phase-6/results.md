# Phase 6: results of the live measurements

Kind: `live-model`. 2026-12-28, 03:35 to about 05:12 UTC, machine `home`, mains power, commit `d015841`. Models: `qwen2.5:1.5b` for answers and `nomic-embed-text:v1.5` for the search, both wholly on the GPU; one PostgreSQL container. Procedure, values and criteria: [PREREGISTRATION.md](../../phase-6/PREREGISTRATION.md), committed as `4e00a36` before any code of the gate and unchanged since. Every run is listed; none was invalid and none was repeated. Free memory was 6.1 GB before the start, about 3 GB during the trials and 1.3 GB at the end. Nobody used the keyboard.

**In short**

- A/A test: PASS. 0 false fails in 30 trials. **It says little about quality**, see section 1.
- The deliberately degraded prompt: inconclusive, exit code 12. **Expected was a regression, exit code 10. P6-10 is not met for a live model.** The candidate was not let through, but the gate did not show that it is worse.
- The reworded prompt: pass, exit code 0, as expected. It broke one question for good, see section 2.
- 4 of 4 repeated decisions were the same byte for byte.

**The questions:** 40, of which q21 to q40 (20) were drafted by an AI and reviewed by nobody. The first 15 were known from Phase 5 when the values were chosen. No judge ran. The evaluators compare words, not truth.

## 1. A/A test (I1, gate P6-5)

30 trials, each with 6 passes of the same release in the order A B B A A B. Bounds: exact, one-sided 95 %.

| Trials | Pass | Inconclusive | False fail | Invalid | Bounds of the rate | Tolerated | Result |
|---|---|---|---|---|---|---|---|
| 30 | 30 | 0 | 0 | 0 | 0.0000 to 0.0950 | 0.10 | PASS |

| Rule | Pass | Inconclusive | Fail |
|---|---|---|---|
| `cost:per_request` | 30 | 0 | 0 |
| `latency:p95_ms` | 30 | 0 | 0 |
| `latency:p95_ratio` | 30 | 0 | 0 |
| `quality:answer_relevance:regression` | 30 | 0 | 0 |
| `quality:citation_support:regression` | 30 | 0 | 0 |
| `quality:groundedness_lexical:minimum` | 30 | 0 | 0 |
| `quality:groundedness_lexical:regression` | 30 | 0 | 0 |

**What this does not show.** At temperature 0 the model nearly always gives the same answer: 35 of the 40 cases had the same scores and the same length in all 180 answers, and in every trial the measured change of each quality metric was exactly 0. So for quality the test had almost no noise to resist, and the 30 trials are far from 30 independent ones. The real noise was in the latency: the ratio of the P95 went from 0.88 to 1.04, against a limit of 1.5. With a warmer model, another runtime or a busy computer the rate can be higher.

## 2. Degraded and reworded prompt (I2 and I3, gate P6-10)

| Check | Outcome | Exit code | A/A | Failed answers: baseline, candidate, repeat |
|---|---|---|---|---|
| i2-degraded | inconclusive | 12 | PASS | 0 of 120, 0 of 120, 0 of 120 |
| i3-within-policy | pass | 0 | PASS | 0 of 120, 3 of 120, 0 of 120 |

| Check | Rule | Value | 95 % interval | Limit | Verdict |
|---|---|---|---|---|---|
| i2-degraded | `quality:groundedness_lexical:regression` | -0.02903 | -0.1582 to 0.09319 | 0.15 | inconclusive |
| i2-degraded | `quality:groundedness_lexical:minimum` | 0.646 | 0.5042 to 0.7767 | 0.3 | pass |
| i2-degraded | `quality:citation_support:regression` | -0.07486 | -0.2221 to 0.06864 | 0.15 | inconclusive |
| i2-degraded | `quality:answer_relevance:regression` | 0.06667 | 0 to 0.15 | 0.15 | pass |
| i2-degraded | `cost:per_request` | 0 | 0 to 0 | 0.01 | pass |
| i2-degraded | `latency:p95_ratio` | 1.379 | 0.8099 to 2.272 | 1.5 | inconclusive |
| i2-degraded | `latency:p95_ms` | 1306 | 1022 to 2096 | 5000.0 | pass |
| i3-within-policy | `quality:groundedness_lexical:regression` | -0.02917 | -0.09177 to 0.01667 | 0.15 | pass |
| i3-within-policy | `quality:groundedness_lexical:minimum` | 0.6458 | 0.5 to 0.7833 | 0.3 | pass |
| i3-within-policy | `quality:citation_support:regression` | -0.03333 | -0.1167 to 0.03333 | 0.15 | pass |
| i3-within-policy | `quality:answer_relevance:regression` | 0 | -0.075 to 0.075 | 0.15 | pass |
| i3-within-policy | `cost:per_request` | 0 | 0 to 0 | 0.01 | pass |
| i3-within-policy | `latency:p95_ratio` | 1.146 | 1.01 to 1.187 | 1.5 | pass |
| i3-within-policy | `latency:p95_ms` | 1132 | 927.7 to 1758 | 5000.0 | pass |

**The degraded prompt.** It has no instruction to use only the passages, to say when the answer is missing, or to cite. The effect on this model was small and mixed: `groundedness_lexical` was the same for 29 of the 40 cases, better for 5 and worse for 6; `citation_support` was the same for 26, better for 6 and worse for 8. The differences spread more than planned (standard deviation 0.41 and 0.47, planned about 0.35), so 40 cases cannot tell such a change from chance. Two explanations fit, and this measurement cannot separate them: the prompt is hardly worse for this model, or it is worse in a way that the lexical metrics do not see. **Nothing was changed and nothing was run again after this result.** That the gate catches a clear loss is shown with a stand-in for the model only ([outputs/proof-release.json](outputs/proof-release.json), kind `stub`).

**The reworded prompt.** It passed, but q15 has no usable answer in any of its three repeats (`model_other`): the answer was empty, too long or not of the required form. Which one is not known, because no text is kept. That is 3 failed answers of 120, below the limit of 0.05. **So a candidate that breaks one question every time can pass**; the failed case is named in the report, and a reader has to look.

## 3. Deciding again (I4, gate P6-9)

Two more processes for each saved run, with `PYTHONHASHSEED` 1 and 2; JSON and Markdown compared by SHA-256.

| Decisions | Repeated | Identical |
|---|---|---|
| 2 | 4 | 4 |

## 4. Raw files

In [release/](release/): `i1-aa-trials.jsonl` (all 7,200 answers of the trials), a folder for each check with the saved run and the decision, `i4-repeated-decisions.json`, `sessions.jsonl`. `poe check-docs` computes the tables above from them again.
