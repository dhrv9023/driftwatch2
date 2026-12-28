<!-- driftwatch-decision/2 -->
# Release decision: regression

Evidence kind: **live-model: answers of a real model**. Exit code 10.

Saved run: made by the runner of this gate.

| Item | Value |
|---|---|
| Decision | 8acdb76f-4637-51a3-b041-13de7dd127ce |
| Project | sample-rag |
| Baseline | sample-rag@1 |
| Candidate | sample-rag@3 |
| Policy | sample-rag 2 (c69872818718) |
| Saved run | a0e352c8-01f6-44a9-8004-c63df42c3aea (b4d8acb725b6), completed |
| Started, finished | 2026-12-28T14:18:52.688+00:00, 2026-12-28T14:23:39.728+00:00 |
| Dataset | prometheus-rag 2 (685f7bdf2d6e) |
| Cases | 40, of these 20 are drafts that no person has reviewed |
| Repeats per arm | 3 |
| A/A status | PASS |

## Reasons

- `question_always_fails` at q15
- `interval_too_wide` at quality:citation_support:regression

## Questions that always fail

- q15: new, never failed in the baseline

## Rules

The interval is a percentile bootstrap over the cases at level 0.95, 10000 resamples, seed 20261228. A change is candidate minus baseline.

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.675 | 0.645833 | -0.0291667 | -0.0917708 to 0.0166667 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.645833 | 0.645833 | 0.5 to 0.783333 | 40 | 0 |
| quality:citation_support:regression | inconclusive | 0.1 | 0.5625 | 0.529167 | -0.0333333 | -0.116667 to 0.0333333 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.75 | 0.75 | 0 | -0.075 to 0.075 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 999.34 | 1124.54 | 1.12529 | 0.998704 to 1.19262 | 39 | 1 |
| latency:p95_ms | pass | 5000 | 999.34 | 1124.54 | 1124.54 | 922.522 to 1740.57 | 39 | 1 |

## The baseline against itself (A/A)

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.675 | 0.675 | 0 | 0 to 0 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.675 | 0.675 | 0.5375 to 0.8125 | 40 | 0 |
| quality:citation_support:regression | pass | 0.1 | 0.5625 | 0.5625 | 0 | 0 to 0 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.75 | 0.75 | 0 | 0 to 0 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 949.001 | 970.24 | 1.02238 | 0.990723 to 1.04377 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 949.001 | 970.24 | 970.24 | 873.928 to 1741.45 | 40 | 0 |

## Shown, not judged

| Metric | Baseline | Candidate | Change | Interval | Cases | Advisory |
|---|---|---|---|---|---|---|
| retrieval_relevance | 0.821429 | 0.821429 | 0 | 0 to 0 | 28 | no |
| reference_correctness | 0.77381 | 0.755952 | -0.0178571 | -0.0535714 to 0 | 28 | no |

Judge: not used, status ADVISORY. Results of a judge without a passing validation by a person never decide.

## Releases

| Part | baseline | candidate |
|---|---|---|
| release | sample-rag@1 (ac758ea46485) | sample-rag@3 (48422b947dab) |
| prompt | sample-rag-answer@1 (03cc3c3caf94) | sample-rag-answer@3 (d473946ae2e2) |
| model | qwen2.5:1.5b@1 (57e351ea31c0) | qwen2.5:1.5b@1 (57e351ea31c0) |
| model digest | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b |
| runtime | 0.40.26 | 0.40.26 |
| retrieval | sample-rag-retrieval@1 (d7f74a8fc392) | sample-rag-retrieval@1 (d7f74a8fc392) |

## Arms

| Arm | Answers | Failed | P95 ms | Input tokens | Output tokens | Cost |
|---|---|---|---|---|---|---|
| baseline | 120 | 0 | 949.001 | 108036 | 5409 | 0 USD (estimated; local_no_provider_charge) |
| candidate | 120 | 3 | 1124.54 | 105588 | 5252 | 0 USD (estimated; local_no_provider_charge) |
| repeat | 120 | 0 | 970.24 | 108036 | 5409 | 0 USD (estimated; local_no_provider_charge) |

## Cases that failed or lost most

- candidate: q15, repeat 1, model_other
- candidate: q15, repeat 2, model_other
- candidate: q15, repeat 3, model_other
- groundedness_lexical: q23, 1 to 0
- groundedness_lexical: q22, 1 to 0.5
- citation_support: q23, 1 to 0
- citation_support: q24, 1 to 0
- answer_relevance: q15, 1 to 0
