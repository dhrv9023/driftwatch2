<!-- driftwatch-decision/2 -->
# Release decision: inconclusive

Evidence kind: **live-model: answers of a real model**. Exit code 12.

Saved run: made by the runner of this gate.

| Item | Value |
|---|---|
| Decision | 5e413d37-8d1a-5675-a940-a2f05596e35a |
| Project | sample-rag |
| Baseline | sample-rag@1 |
| Candidate | sample-rag@2 |
| Policy | sample-rag 2 (c69872818718) |
| Saved run | 6c3b14e8-c63e-48a3-8011-26faf50d1a46 (69f72e97e7fe), completed |
| Started, finished | 2026-12-28T14:14:02.568+00:00, 2026-12-28T14:18:50.021+00:00 |
| Dataset | prometheus-rag 2 (685f7bdf2d6e) |
| Cases | 40, of these 20 are drafts that no person has reviewed |
| Repeats per arm | 3 |
| A/A status | PASS |

## Reasons

- `interval_too_wide` at latency:p95_ratio
- `interval_too_wide` at quality:citation_support:regression

## Questions that always fail

None.

## Rules

The interval is a percentile bootstrap over the cases at level 0.95, 10000 resamples, seed 20261228. A change is candidate minus baseline.

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.675 | 0.709583 | 0.0345833 | -0.0904167 to 0.160417 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.709583 | 0.709583 | 0.572917 to 0.833333 | 40 | 0 |
| quality:citation_support:regression | inconclusive | 0.1 | 0.5625 | 0.52625 | -0.03625 | -0.187917 to 0.115833 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.75 | 0.816667 | 0.0666667 | -0.0333333 to 0.175 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | inconclusive | 1.5 | 943.083 | 1345.47 | 1.42667 | 0.725578 to 2.03588 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 943.083 | 1345.47 | 1345.47 | 1148.69 to 1879.81 | 40 | 0 |

## The baseline against itself (A/A)

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.675 | 0.675 | 0 | 0 to 0 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.675 | 0.675 | 0.5375 to 0.8125 | 40 | 0 |
| quality:citation_support:regression | pass | 0.1 | 0.5625 | 0.5625 | 0 | 0 to 0 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.75 | 0.75 | 0 | 0 to 0 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 943.083 | 951.829 | 1.00927 | 0.991387 to 1.00991 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 943.083 | 951.829 | 951.829 | 877.385 to 1753.29 | 40 | 0 |

## Shown, not judged

| Metric | Baseline | Candidate | Change | Interval | Cases | Advisory |
|---|---|---|---|---|---|---|
| retrieval_relevance | 0.821429 | 0.821429 | 0 | 0 to 0 | 28 | no |
| reference_correctness | 0.77381 | 0.72619 | -0.047619 | -0.178571 to 0.0595238 | 28 | no |

Judge: not used, status ADVISORY. Results of a judge without a passing validation by a person never decide.

## Releases

| Part | baseline | candidate |
|---|---|---|
| release | sample-rag@1 (ac758ea46485) | sample-rag@2 (f969a24c74cb) |
| prompt | sample-rag-answer@1 (03cc3c3caf94) | sample-rag-answer@2 (537b3342cc05) |
| model | qwen2.5:1.5b@1 (57e351ea31c0) | qwen2.5:1.5b@1 (57e351ea31c0) |
| model digest | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b |
| runtime | 0.40.26 | 0.40.26 |
| retrieval | sample-rag-retrieval@1 (d7f74a8fc392) | sample-rag-retrieval@1 (d7f74a8fc392) |

## Arms

| Arm | Answers | Failed | P95 ms | Input tokens | Output tokens | Cost |
|---|---|---|---|---|---|---|
| baseline | 120 | 0 | 943.083 | 108036 | 5409 | 0 USD (estimated; local_no_provider_charge) |
| candidate | 120 | 1 | 1345.47 | 106666 | 6078 | 0 USD (estimated; local_no_provider_charge) |
| repeat | 120 | 0 | 951.829 | 108036 | 5409 | 0 USD (estimated; local_no_provider_charge) |

## Cases that failed or lost most

- candidate: q15, repeat 1, model_other
- groundedness_lexical: q26, 1 to 0
- groundedness_lexical: q38, 1 to 0
- groundedness_lexical: q23, 1 to 0.266667
- groundedness_lexical: q22, 1 to 0.666667
- groundedness_lexical: q30, 1 to 0.666667
- citation_support: q03, 1 to 0
- citation_support: q13, 1 to 0
- citation_support: q24, 1 to 0
- citation_support: q26, 1 to 0
- citation_support: q38, 1 to 0
- citation_support: q23, 1 to 0.266667
- citation_support: q30, 1 to 0.666667
- answer_relevance: q08, 1 to 0
- answer_relevance: q15, 1 to 0.666667
