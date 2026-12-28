<!-- driftwatch-decision/1 -->
# Release decision: inconclusive

Evidence kind: **live-model: answers of a real model**. Exit code 12.

| Item | Value |
|---|---|
| Decision | edeb76cf-c590-5e05-ba81-edceecd361ea |
| Project | sample-rag |
| Baseline | sample-rag@1 |
| Candidate | sample-rag@2 |
| Policy | sample-rag 1 (619ec77c63e7) |
| Saved run | 43869630-71fc-400c-aba8-687682ed0ea8 (597173624668), completed |
| Started, finished | 2026-12-28T05:01:50.629+00:00, 2026-12-28T05:06:27.445+00:00 |
| Dataset | prometheus-rag 2 (685f7bdf2d6e) |
| Cases | 40, of these 20 are drafts that no person has reviewed |
| Repeats per arm | 3 |
| A/A status | PASS |

## Reasons

- `interval_too_wide` at latency:p95_ratio
- `interval_too_wide` at quality:citation_support:regression
- `interval_too_wide` at quality:groundedness_lexical:regression

## Rules

The interval is a percentile bootstrap over the cases at level 0.95, 10000 resamples, seed 20261228. A change is candidate minus baseline.

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | inconclusive | 0.15 | 0.675 | 0.645972 | -0.0290278 | -0.158194 to 0.0931944 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.645972 | 0.645972 | 0.504167 to 0.776667 | 40 | 0 |
| quality:citation_support:regression | inconclusive | 0.15 | 0.5625 | 0.487639 | -0.0748611 | -0.222083 to 0.0686354 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.15 | 0.75 | 0.816667 | 0.0666667 | 0 to 0.15 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | inconclusive | 1.5 | 947.528 | 1306.43 | 1.37878 | 0.809878 to 2.27181 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 947.528 | 1306.43 | 1306.43 | 1022.34 to 2095.68 | 40 | 0 |

## The baseline against itself (A/A)

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.15 | 0.675 | 0.675 | 0 | 0 to 0 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.675 | 0.675 | 0.5375 to 0.8125 | 40 | 0 |
| quality:citation_support:regression | pass | 0.15 | 0.5625 | 0.5625 | 0 | 0 to 0 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.15 | 0.75 | 0.75 | 0 | 0 to 0 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 947.528 | 951.236 | 1.00391 | 0.990642 to 1.01548 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 947.528 | 951.236 | 951.236 | 886.118 to 1742.5 | 40 | 0 |

## Shown, not judged

| Metric | Baseline | Candidate | Change | Interval | Cases | Advisory |
|---|---|---|---|---|---|---|
| retrieval_relevance | 0.821429 | 0.821429 | 0 | 0 to 0 | 28 | no |
| reference_correctness | 0.77381 | 0.797619 | 0.0238095 | -0.077381 to 0.14881 | 28 | no |

Judge: not used, status ADVISORY. Results of a judge without a passing validation by a person never decide.

## Releases

| Part | baseline | candidate |
|---|---|---|
| release | sample-rag@1 (ac758ea46485) | sample-rag@2 (efa372fa0dd6) |
| prompt | sample-rag-answer@1 (03cc3c3caf94) | sample-rag-answer@2 (eabf29363c0a) |
| model | qwen2.5:1.5b@1 (57e351ea31c0) | qwen2.5:1.5b@1 (57e351ea31c0) |
| model digest | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b |
| runtime | 0.40.26 | 0.40.26 |
| retrieval | sample-rag-retrieval@1 (d7f74a8fc392) | sample-rag-retrieval@1 (d7f74a8fc392) |

## Arms

| Arm | Answers | Failed | P95 ms | Input tokens | Output tokens | Cost |
|---|---|---|---|---|---|---|
| baseline | 120 | 0 | 947.528 | 108036 | 5409 | 0 USD (estimated; local_no_provider_charge) |
| candidate | 120 | 0 | 1306.43 | 102876 | 6009 | 0 USD (estimated; local_no_provider_charge) |
| repeat | 120 | 0 | 951.236 | 108036 | 5409 | 0 USD (estimated; local_no_provider_charge) |

## Cases that failed or lost most

- groundedness_lexical: q18, 1 to 0
- groundedness_lexical: q23, 1 to 0
- groundedness_lexical: q26, 1 to 0
- groundedness_lexical: q30, 1 to 0.222222
- groundedness_lexical: q22, 1 to 0.5
- groundedness_lexical: q38, 1 to 0.666667
- citation_support: q03, 1 to 0
- citation_support: q18, 1 to 0
- citation_support: q23, 1 to 0
- citation_support: q24, 1 to 0
- citation_support: q26, 1 to 0
- citation_support: q30, 1 to 0.222222
- citation_support: q37, 1 to 0.333333
- citation_support: q38, 1 to 0.666667
