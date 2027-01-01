<!-- driftwatch-decision/2 -->
# Release decision: pass

Evidence kind: **live-model: answers of a real model**. Exit code 0.

Saved run: made by the runner of this gate.

| Item | Value |
|---|---|
| Decision | 2f163aaa-955f-5c02-aa49-bc05819c27fa |
| Project | sample-rag |
| Baseline | sample-rag@1 |
| Candidate | sample-rag-copy@1 |
| Policy | sample-rag 2 (c69872818718) |
| Saved run | 67036684-e7ca-49e1-a298-f85cea9878ca (5b15b0347d46), completed |
| Started, finished | 2027-01-01T11:52:21.713+00:00, 2027-01-01T11:56:41.621+00:00 |
| Dataset | prometheus-rag 2 (685f7bdf2d6e) |
| Cases | 40, of these 20 are drafts that no person has reviewed |
| Repeats per arm | 3 |
| A/A status | PASS |

## Reasons

- `within_policy`

## Questions that always fail

None.

## Rules

The interval is a percentile bootstrap over the cases at level 0.95, 10000 resamples, seed 20261228. A change is candidate minus baseline.

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.675 | 0.675 | 0 | 0 to 0 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.675 | 0.675 | 0.525 to 0.8125 | 40 | 0 |
| quality:citation_support:regression | pass | 0.1 | 0.5375 | 0.5375 | 0 | 0 to 0 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.775 | 0.775 | 0 | 0 to 0 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 974.088 | 963.328 | 0.988954 | 0.959328 to 1.02893 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 974.088 | 963.328 | 963.328 | 792.182 to 1600.94 | 40 | 0 |

## The baseline against itself (A/A)

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.675 | 0.675 | 0 | 0 to 0 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.675 | 0.675 | 0.5375 to 0.8125 | 40 | 0 |
| quality:citation_support:regression | pass | 0.1 | 0.5375 | 0.5375 | 0 | 0 to 0 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.775 | 0.775 | 0 | 0 to 0 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 974.088 | 981.808 | 1.00793 | 0.959949 to 1.03329 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 974.088 | 981.808 | 981.808 | 798.583 to 1608.08 | 40 | 0 |

## Shown, not judged

| Metric | Baseline | Candidate | Change | Interval | Cases | Advisory |
|---|---|---|---|---|---|---|
| retrieval_relevance | 0.821429 | 0.821429 | 0 | 0 to 0 | 28 | no |
| reference_correctness | 0.755952 | 0.755952 | 0 | 0 to 0 | 28 | no |

Judge: not used, status ADVISORY. Results of a judge without a passing validation by a person never decide.

## Releases

| Part | baseline | candidate |
|---|---|---|
| release | sample-rag@1 (ac758ea46485) | sample-rag-copy@1 (ac758ea46485) |
| prompt | sample-rag-answer@1 (03cc3c3caf94) | sample-rag-answer@1 (03cc3c3caf94) |
| model | qwen2.5:1.5b@1 (57e351ea31c0) | qwen2.5:1.5b@1 (57e351ea31c0) |
| model digest | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b |
| runtime | 0.40.26 | 0.40.26 |
| retrieval | sample-rag-retrieval@1 (d7f74a8fc392) | sample-rag-retrieval@1 (d7f74a8fc392) |

## Arms

| Arm | Answers | Failed | P95 ms | Input tokens | Output tokens | Cost |
|---|---|---|---|---|---|---|
| baseline | 120 | 0 | 974.088 | 108036 | 5511 | 0 USD (estimated; local_no_provider_charge) |
| candidate | 120 | 0 | 963.328 | 108036 | 5511 | 0 USD (estimated; local_no_provider_charge) |
| repeat | 120 | 0 | 981.808 | 108036 | 5511 | 0 USD (estimated; local_no_provider_charge) |

## Cases that failed or lost most

None.
