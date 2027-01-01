<!-- driftwatch-decision/2 -->
# Release decision: inconclusive

Evidence kind: **live-model: answers of a real model**. Exit code 12.

Saved run: made by the runner of this gate.

| Item | Value |
|---|---|
| Decision | 4fc6e298-b6a9-55fa-944c-6627db212020 |
| Project | sample-rag |
| Baseline | sample-rag@1 |
| Candidate | sample-rag@3 |
| Policy | sample-rag 2 (c69872818718) |
| Saved run | 43b1d20c-b0b8-4e25-a941-224b9cb0844e (284577b53cd1), completed |
| Started, finished | 2027-01-01T11:44:55.908+00:00, 2027-01-01T11:49:14.441+00:00 |
| Dataset | prometheus-rag 2 (685f7bdf2d6e) |
| Cases | 40, of these 20 are drafts that no person has reviewed |
| Repeats per arm | 3 |
| A/A status | PASS |

## Reasons

- `interval_too_wide` at quality:answer_relevance:regression
- `interval_too_wide` at quality:citation_support:regression
- `interval_too_wide` at quality:groundedness_lexical:regression

## Questions that always fail

None.

## Rules

The interval is a percentile bootstrap over the cases at level 0.95, 10000 resamples, seed 20261228. A change is candidate minus baseline.

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | inconclusive | 0.1 | 0.675 | 0.575 | -0.1 | -0.275 to 0.075 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.575 | 0.575 | 0.425 to 0.725 | 40 | 0 |
| quality:citation_support:regression | inconclusive | 0.1 | 0.545833 | 0.575 | 0.0291667 | -0.15 to 0.208333 | 40 | 0 |
| quality:answer_relevance:regression | inconclusive | 0.1 | 0.775 | 0.666667 | -0.108333 | -0.258333 to 0.0416667 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 1003.57 | 838.735 | 0.835753 | 0.503649 to 0.992999 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 1003.57 | 838.735 | 838.735 | 706.439 to 890.993 | 40 | 0 |

## The baseline against itself (A/A)

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.675 | 0.675 | 0 | 0 to 0 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.675 | 0.675 | 0.5375 to 0.8125 | 40 | 0 |
| quality:citation_support:regression | pass | 0.1 | 0.545833 | 0.5375 | -0.00833333 | -0.025 to 0 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.775 | 0.775 | 0 | 0 to 0 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 1003.57 | 1029.39 | 1.02574 | 0.910152 to 1.05511 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 1003.57 | 1029.39 | 1029.39 | 812.599 to 1612 | 40 | 0 |

## Shown, not judged

| Metric | Baseline | Candidate | Change | Interval | Cases | Advisory |
|---|---|---|---|---|---|---|
| retrieval_relevance | 0.821429 | 0.857143 | 0.0357143 | -0.0535714 to 0.125 | 28 | no |
| reference_correctness | 0.761905 | 0.434524 | -0.327381 | -0.541667 to -0.10119 | 28 | no |

Judge: not used, status ADVISORY. Results of a judge without a passing validation by a person never decide.

## Releases

| Part | baseline | candidate |
|---|---|---|
| release | sample-rag@1 (ac758ea46485) | sample-rag@3 (99caec878772) |
| prompt | sample-rag-answer@1 (03cc3c3caf94) | sample-rag-answer@1 (03cc3c3caf94) |
| model | qwen2.5:1.5b@1 (57e351ea31c0) | qwen2.5:1.5b@1 (57e351ea31c0) |
| model digest | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b |
| runtime | 0.40.26 | 0.40.26 |
| retrieval | sample-rag-retrieval@1 (d7f74a8fc392) | sample-rag-retrieval@3 (537d151b1873) |

## Arms

| Arm | Answers | Failed | P95 ms | Input tokens | Output tokens | Cost |
|---|---|---|---|---|---|---|
| baseline | 120 | 0 | 1003.57 | 108036 | 5503 | 0 USD (estimated; local_no_provider_charge) |
| candidate | 120 | 0 | 838.735 | 19020 | 4567 | 0 USD (estimated; local_no_provider_charge) |
| repeat | 120 | 0 | 1029.39 | 108036 | 5511 | 0 USD (estimated; local_no_provider_charge) |

## Cases that failed or lost most

- groundedness_lexical: q22, 1 to 0
- groundedness_lexical: q23, 1 to 0
- groundedness_lexical: q24, 1 to 0
- groundedness_lexical: q25, 1 to 0
- groundedness_lexical: q26, 1 to 0
- groundedness_lexical: q35, 1 to 0
- groundedness_lexical: q37, 1 to 0
- groundedness_lexical: q40, 1 to 0
- groundedness_lexical: q17, 0.5 to 0
- citation_support: q23, 1 to 0
- citation_support: q25, 1 to 0
- citation_support: q26, 1 to 0
- citation_support: q35, 1 to 0
- citation_support: q37, 1 to 0
- citation_support: q40, 1 to 0
- citation_support: q24, 0.333333 to 0
- answer_relevance: q05, 1 to 0
- answer_relevance: q08, 1 to 0
- answer_relevance: q11, 1 to 0
- answer_relevance: q21, 1 to 0
- answer_relevance: q24, 1 to 0
- answer_relevance: q33, 1 to 0
- answer_relevance: q35, 1 to 0
- answer_relevance: q23, 1 to 0.666667
