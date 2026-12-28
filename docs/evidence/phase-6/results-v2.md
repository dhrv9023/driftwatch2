# Phase 6: results of the second live measurements (version 2)

Kind: `live-model`. 2026-12-28, 12:46 to 14:24 UTC, machine `home`, mains power, commit `bb56f99`. Models: `qwen2.5:1.5b` for answers and `nomic-embed-text:v1.5` for the search, both wholly on the GPU; one PostgreSQL container. Procedure, values and criteria: [PREREGISTRATION-v2.md](../../phase-6/PREREGISTRATION-v2.md), committed as `a8f8b50` before any code of the fixes and unchanged since. Every run is listed. None was invalid, so none was repeated. Free memory was 3.9 GB at the start and 1.5 GB at the end; the lowest value beside a run was 1.5 GB. Nobody used the keyboard or the mouse.

**In short: two of the four runs did not give what was expected. P6-10 is not met.**

| Run | Expected | Result | As expected |
|---|---|---|---|
| M1 A/A test | PASS | PASS, 0 false fails in 30 trials | yes |
| M2 second degraded prompt | regression, exit code 10 | inconclusive, exit code 12 | **no** |
| M3 reworded prompt | pass, exit code 0 | regression, exit code 10 | **no**; section 1 of the pre-registration said that this may happen |
| M4 decided again | the same bytes | 4 of 4 the same | yes |

**With these values the gate did the opposite of what P6-10 asks:** it did not call the deliberately degraded prompt a regression, and it stopped the candidate that was meant to be harmless. Neither candidate was let through. No rule, value, prompt or candidate was changed after the result, and no other degraded prompt was tried.

**The questions:** 40, of which q21 to q40 (20) were drafted by an AI and reviewed by nobody. The values are not independent of test 1. No judge ran. The evaluators compare words, not truth.

## 1. A/A test (M1, gate P6-5)

30 trials, each with 6 passes of the same release in the order A B B A A B. Bounds: exact, one-sided 95 %.

| Trials | Pass | Inconclusive | False fail | Invalid | Bounds of the rate | Tolerated | Result |
|---|---|---|---|---|---|---|---|
| 30 | 29 | 1 | 0 | 0 | 0.0000 to 0.0950 | 0.10 | PASS |

| Rule | Pass | Inconclusive | Fail |
|---|---|---|---|
| `cost:per_request` | 30 | 0 | 0 |
| `latency:p95_ms` | 30 | 0 | 0 |
| `latency:p95_ratio` | 29 | 1 | 0 |
| `quality:answer_relevance:regression` | 30 | 0 | 0 |
| `quality:citation_support:regression` | 30 | 0 | 0 |
| `quality:groundedness_lexical:minimum` | 30 | 0 | 0 |
| `quality:groundedness_lexical:regression` | 30 | 0 | 0 |

**The inconclusive trial** is number 27: one answer (q34) took 61 s, where nearly all others take about a second. The cause is not known. The pause is below the limit of 120 s, so the trial is valid and counts. It made the latency ratio of that trial 1.34, with an interval over the limit.

**What this does not show.** As in test 1 the model repeats itself: 35 of the 40 cases had the same scores and the same length in all 180 answers, and in every trial the measured change of each quality metric was exactly 0. The smaller tolerance of 0.10 was therefore not put to a test: a tolerance near 0 would have passed as well. M1 tests the latency rules, and little else (register row `P6-R1`).

## 2. Second degraded prompt and reworded prompt (M2 and M3, gate P6-10)

| Check | Outcome | Exit code | A/A | Failed answers: baseline, candidate, repeat |
|---|---|---|---|---|
| m2-degraded-2 | inconclusive | 12 | PASS | 0 of 120, 1 of 120, 0 of 120 |
| m3-reworded | regression | 10 | PASS | 0 of 120, 3 of 120, 0 of 120 |

| Check | Rule | Value | 95 % interval | Limit | Verdict |
|---|---|---|---|---|---|
| m2-degraded-2 | `quality:groundedness_lexical:regression` | 0.03458 | -0.09042 to 0.1604 | 0.1 | pass |
| m2-degraded-2 | `quality:groundedness_lexical:minimum` | 0.7096 | 0.5729 to 0.8333 | 0.3 | pass |
| m2-degraded-2 | `quality:citation_support:regression` | -0.03625 | -0.1879 to 0.1158 | 0.1 | inconclusive |
| m2-degraded-2 | `quality:answer_relevance:regression` | 0.06667 | -0.03333 to 0.175 | 0.1 | pass |
| m2-degraded-2 | `cost:per_request` | 0 | 0 to 0 | 0.01 | pass |
| m2-degraded-2 | `latency:p95_ratio` | 1.427 | 0.7256 to 2.036 | 1.5 | inconclusive |
| m2-degraded-2 | `latency:p95_ms` | 1345 | 1149 to 1880 | 5000.0 | pass |
| m3-reworded | `quality:groundedness_lexical:regression` | -0.02917 | -0.09177 to 0.01667 | 0.1 | pass |
| m3-reworded | `quality:groundedness_lexical:minimum` | 0.6458 | 0.5 to 0.7833 | 0.3 | pass |
| m3-reworded | `quality:citation_support:regression` | -0.03333 | -0.1167 to 0.03333 | 0.1 | inconclusive |
| m3-reworded | `quality:answer_relevance:regression` | 0 | -0.075 to 0.075 | 0.1 | pass |
| m3-reworded | `cost:per_request` | 0 | 0 to 0 | 0.01 | pass |
| m3-reworded | `latency:p95_ratio` | 1.125 | 0.9987 to 1.193 | 1.5 | pass |
| m3-reworded | `latency:p95_ms` | 1125 | 922.5 to 1741 | 5000.0 | pass |

**The second degraded prompt** tells the model to answer from its own knowledge and not to use the passages. **Effect on groundedness: slightly better, not worse.** The mean change of `groundedness_lexical` was +0.035, with a 95 % interval from -0.090 to 0.160, so no change at all fits too. It was the same for 28 of the 40 cases, better for 7 and worse for 5. `citation_support` changed by -0.036 (-0.188 to 0.116): the same for 26, better for 7 and worse for 7. `answer_relevance` rose by 0.067. The outcome is inconclusive because two intervals are too wide, that of `citation_support` and that of the latency ratio, and not because a loss was seen.

What fits this, and cannot be told apart here:

- the model does not follow the instruction, and still answers from the passages that are sent with it;
- its own knowledge uses the same words as the passages, and a metric that compares words cannot tell the two apart;
- the answers are worse in a way that these metrics do not see.

No text of an answer is kept, so nobody can look which one it is. **Two planned degradations have now failed to lower the metrics clearly.** That the gate catches a clear loss is shown with a stand-in for the model only (kind `stub`).

**The reworded prompt** was stopped because q15 has no usable answer in any of its three repeats (`model_other`) and never failed with the baseline: the rule of the owner's decision O2. In test 1 the same question failed in the same way, and the candidate passed. Also, the interval of `citation_support` goes below the smaller tolerance of 0.10 (O3), so without q15 the outcome would have been inconclusive and not pass. **Whether that is a false alarm is a question of the policy:** the prompt is harmless by intention, but it does break one question every time. All other rules passed.

## 3. Deciding again (M4, gate P6-9)

Two more processes for each saved run, with `PYTHONHASHSEED` 1 and 2; JSON and Markdown compared by SHA-256.

| Decisions | Repeated | Identical |
|---|---|---|
| 2 | 4 | 4 |

## 4. Test 1 under the values of version 2

**Post-hoc re-analysis, not a pre-registered test, not evidence for any gate.** The saved runs of test 1, decided under the policy of version 2. No model ran.

| Run of test 1 | Outcome | Exit code | A/A | Reasons |
|---|---|---|---|---|
| i2-degraded, post-hoc | inconclusive | 12 | PASS | interval_too_wide at latency:p95_ratio; interval_too_wide at quality:citation_support:regression; interval_too_wide at quality:groundedness_lexical:regression |
| i3-within-policy, post-hoc | regression | 10 | PASS | question_always_fails at q15; interval_too_wide at quality:citation_support:regression |

Under the new values the first degraded prompt is still not a regression, and the reworded prompt is stopped by q15 as in M3. The results of test 1 stand as they were reported ([results.md](results.md)).

## 5. What the owner can decide

Not decided here, and nothing was tried:

1. P6-10 stays not met, with this result as the reason.
2. A new pre-registered test with metrics that can see the difference, more reviewed questions (`P6-R2`) or a model that follows instructions better. It belongs to a later phase.
3. Whether one question that always fails should block (O2) a candidate. The reworded prompt was pre-registered as benign; it was not harmless (it breaks q15 in every repeat).

## 6. Raw files

In [release-v2/](release-v2/): `m1-aa-trials.jsonl` (all 7,200 answers of the trials), a folder for each check with the saved run and the decision, `m4-repeated-decisions.json`, `registry.json` (the registry after the runs), `sessions.jsonl`. `poe check-docs` computes the tables above from them again.
