<!-- driftwatch-decision/2 -->
# Release decision: invalid

Evidence kind: **live-model: answers of a real model**. Exit code 11.

Saved run: made by the runner of this gate.

| Item | Value |
|---|---|
| Decision | 9a3b734b-f60d-5a67-947e-bc7c765cf248 |
| Project | sample-rag |
| Baseline | sample-rag@1 |
| Candidate | sample-rag@4 |
| Policy | sample-rag 2 (c69872818718) |
| Saved run | 24984df5-1a5b-460c-a291-b58cb5c8c289 (445e00f7da2a), completed |
| Started, finished | 2027-01-01T11:49:17.580+00:00, 2027-01-01T11:52:17.385+00:00 |
| Dataset | prometheus-rag 2 (685f7bdf2d6e) |
| Cases | 40, of these 20 are drafts that no person has reviewed |
| Repeats per arm | 3 |
| A/A status | INVALID |

## Reasons

- `insufficient_sample` at quality:citation_support:regression
- `insufficient_sample` at quality:groundedness_lexical:minimum
- `insufficient_sample` at quality:groundedness_lexical:regression
- `quality_regression` at quality:answer_relevance:regression

## Questions that always fail

None.

## Rules

The interval is a percentile bootstrap over the cases at level 0.95, 10000 resamples, seed 20261228. A change is candidate minus baseline.

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | not_evaluated | 0.1 | none | none | none | none | 0 | 40 |
| quality:groundedness_lexical:minimum | not_evaluated | 0.3 | none | none | none | none | 0 | 40 |
| quality:citation_support:regression | not_evaluated | 0.1 | none | none | none | none | 0 | 40 |
| quality:answer_relevance:regression | fail | 0.1 | 0.775 | 0 | -0.775 | -0.9 to -0.65 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 996.779 | 32.7 | 0.0328057 | 0.0205825 to 0.0419902 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 996.779 | 32.7 | 32.7 | 31.8184 to 37.85 | 40 | 0 |

## The baseline against itself (A/A)

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.675 | 0.675 | 0 | 0 to 0 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.675 | 0.675 | 0.5375 to 0.8125 | 40 | 0 |
| quality:citation_support:regression | pass | 0.1 | 0.5375 | 0.5375 | 0 | 0 to 0 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.775 | 0.775 | 0 | 0 to 0 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 996.779 | 996.972 | 1.00019 | 0.970058 to 1.0162 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 996.779 | 996.972 | 996.972 | 810.925 to 1622.25 | 40 | 0 |

## Shown, not judged

| Metric | Baseline | Candidate | Change | Interval | Cases | Advisory |
|---|---|---|---|---|---|---|
| retrieval_relevance | 0.821429 | 0 | -0.821429 | -0.910714 to -0.723214 | 28 | no |
| reference_correctness | 0.755952 | 0 | -0.755952 | -0.892857 to -0.595238 | 28 | no |

Judge: not used, status ADVISORY. Results of a judge without a passing validation by a person never decide.

## Releases

| Part | baseline | candidate |
|---|---|---|
| release | sample-rag@1 (ac758ea46485) | sample-rag@4 (af5ec119c40f) |
| prompt | sample-rag-answer@1 (03cc3c3caf94) | sample-rag-answer@1 (03cc3c3caf94) |
| model | qwen2.5:1.5b@1 (57e351ea31c0) | qwen2.5:1.5b@1 (57e351ea31c0) |
| model digest | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b |
| runtime | 0.40.26 | 0.40.26 |
| retrieval | sample-rag-retrieval@1 (d7f74a8fc392) | sample-rag-retrieval@4 (51f044ee2c08) |

## Arms

| Arm | Answers | Failed | P95 ms | Input tokens | Output tokens | Cost |
|---|---|---|---|---|---|---|
| baseline | 120 | 0 | 996.779 | 108036 | 5511 | 0 USD (estimated; local_no_provider_charge) |
| candidate | 120 | 0 | 32.7 | 0 | 0 | 0 USD (estimated; local_no_provider_charge) |
| repeat | 120 | 0 | 996.972 | 108036 | 5511 | 0 USD (estimated; local_no_provider_charge) |

## Cases that failed or lost most

- answer_relevance: q02, 1 to 0
- answer_relevance: q03, 1 to 0
- answer_relevance: q05, 1 to 0
- answer_relevance: q06, 1 to 0
- answer_relevance: q07, 1 to 0
- answer_relevance: q08, 1 to 0
- answer_relevance: q09, 1 to 0
- answer_relevance: q10, 1 to 0
- answer_relevance: q11, 1 to 0
- answer_relevance: q12, 1 to 0
