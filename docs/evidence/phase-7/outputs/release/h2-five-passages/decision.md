<!-- driftwatch-decision/2 -->
# Release decision: inconclusive

Evidence kind: **live-model: answers of a real model**. Exit code 12.

Saved run: made by the runner of this gate.

| Item | Value |
|---|---|
| Decision | 50e8f5cd-fd2d-549d-a68b-b5382d3f7d41 |
| Project | sample-rag |
| Baseline | sample-rag@1 |
| Candidate | sample-rag@5 |
| Policy | sample-rag 2 (c69872818718) |
| Saved run | db346d4d-c423-429c-8101-453f85fc5790 (8a71523ede64), completed |
| Started, finished | 2027-01-01T11:56:44.953+00:00, 2027-01-01T12:01:08.662+00:00 |
| Dataset | prometheus-rag 2 (685f7bdf2d6e) |
| Cases | 40, of these 20 are drafts that no person has reviewed |
| Repeats per arm | 3 |
| A/A status | PASS |

## Reasons

- `interval_too_wide` at quality:citation_support:regression

## Questions that always fail

None.

## Rules

The interval is a percentile bootstrap over the cases at level 0.95, 10000 resamples, seed 20261228. A change is candidate minus baseline.

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.658333 | 0.675 | 0.0166667 | -0.1 to 0.1375 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.658333 | 0.675 | 0.675 | 0.525 to 0.8125 | 40 | 0 |
| quality:citation_support:regression | inconclusive | 0.1 | 0.520833 | 0.525 | 0.00416667 | -0.1375 to 0.141667 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.775 | 0.8 | 0.025 | -0.05 to 0.125 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 941.149 | 1030.99 | 1.09546 | 1.0264 to 1.16129 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 941.149 | 1030.99 | 1030.99 | 901.391 to 1636.86 | 40 | 0 |

## The baseline against itself (A/A)

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.658333 | 0.65 | -0.00833333 | -0.025 to 0 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.658333 | 0.65 | 0.65 | 0.5 to 0.7875 | 40 | 0 |
| quality:citation_support:regression | pass | 0.1 | 0.520833 | 0.529167 | 0.00833333 | -0.025 to 0.05 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.775 | 0.775 | 0 | 0 to 0 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 941.149 | 1076.24 | 1.14354 | 1.00299 to 1.14354 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 941.149 | 1076.24 | 1076.24 | 805.261 to 1599.53 | 40 | 0 |

## Shown, not judged

| Metric | Baseline | Candidate | Change | Interval | Cases | Advisory |
|---|---|---|---|---|---|---|
| retrieval_relevance | 0.821429 | 0.785714 | -0.0357143 | -0.0678571 to -0.00535714 | 28 | no |
| reference_correctness | 0.755952 | 0.785714 | 0.0297619 | 0 to 0.077381 | 28 | no |

Judge: not used, status ADVISORY. Results of a judge without a passing validation by a person never decide.

## Releases

| Part | baseline | candidate |
|---|---|---|
| release | sample-rag@1 (ac758ea46485) | sample-rag@5 (97122e5800ee) |
| prompt | sample-rag-answer@1 (03cc3c3caf94) | sample-rag-answer@1 (03cc3c3caf94) |
| model | qwen2.5:1.5b@1 (57e351ea31c0) | qwen2.5:1.5b@1 (57e351ea31c0) |
| model digest | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b |
| runtime | 0.40.26 | 0.40.26 |
| retrieval | sample-rag-retrieval@1 (d7f74a8fc392) | sample-rag-retrieval@5 (60b510d5d290) |

## Arms

| Arm | Answers | Failed | P95 ms | Input tokens | Output tokens | Cost |
|---|---|---|---|---|---|---|
| baseline | 120 | 0 | 941.149 | 108036 | 5437 | 0 USD (estimated; local_no_provider_charge) |
| candidate | 120 | 0 | 1030.99 | 134007 | 5594 | 0 USD (estimated; local_no_provider_charge) |
| repeat | 120 | 0 | 1076.24 | 108036 | 5413 | 0 USD (estimated; local_no_provider_charge) |

## Cases that failed or lost most

- groundedness_lexical: q24, 1 to 0
- groundedness_lexical: q26, 1 to 0
- groundedness_lexical: q22, 1 to 0.5
- groundedness_lexical: q23, 0.333333 to 0
- citation_support: q03, 1 to 0
- citation_support: q13, 1 to 0
- citation_support: q26, 1 to 0
- citation_support: q37, 1 to 0
- citation_support: q23, 0.333333 to 0
- answer_relevance: q24, 1 to 0
