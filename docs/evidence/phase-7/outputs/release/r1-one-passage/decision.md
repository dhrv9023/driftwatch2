<!-- driftwatch-decision/2 -->
# Release decision: inconclusive

Evidence kind: **live-model: answers of a real model**. Exit code 12.

Saved run: made by the runner of this gate.

| Item | Value |
|---|---|
| Decision | a9bfed88-ad85-5a93-aeef-6afeec1bedb9 |
| Project | sample-rag |
| Baseline | sample-rag@1 |
| Candidate | sample-rag@2 |
| Policy | sample-rag 2 (c69872818718) |
| Saved run | c2cab925-061b-4daf-917f-60a4a56bc4af (eb59f76e9dce), completed |
| Started, finished | 2027-01-01T11:40:20.900+00:00, 2027-01-01T11:44:52.299+00:00 |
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
| quality:groundedness_lexical:regression | inconclusive | 0.1 | 0.675 | 0.6 | -0.075 | -0.2375 to 0.0875 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.6 | 0.6 | 0.45 to 0.75 | 40 | 0 |
| quality:citation_support:regression | inconclusive | 0.1 | 0.545833 | 0.6 | 0.0541667 | -0.1125 to 0.225 | 40 | 0 |
| quality:answer_relevance:regression | inconclusive | 0.1 | 0.766667 | 0.65 | -0.116667 | -0.25 to 0.00833333 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 1120.75 | 996.85 | 0.889451 | 0.554892 to 1.07164 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 1120.75 | 996.85 | 996.85 | 812.89 to 1244.15 | 40 | 0 |

## The baseline against itself (A/A)

| Rule | Verdict | Threshold | Baseline | Candidate | Value | Interval | Cases | Left out |
|---|---|---|---|---|---|---|---|---|
| quality:groundedness_lexical:regression | pass | 0.1 | 0.675 | 0.679167 | 0.00416667 | 0 to 0.0125 | 40 | 0 |
| quality:groundedness_lexical:minimum | pass | 0.3 | 0.675 | 0.679167 | 0.679167 | 0.5375 to 0.816667 | 40 | 0 |
| quality:citation_support:regression | pass | 0.1 | 0.545833 | 0.558333 | 0.0125 | 0 to 0.0333333 | 40 | 0 |
| quality:answer_relevance:regression | pass | 0.1 | 0.766667 | 0.766667 | 0 | 0 to 0 | 40 | 0 |
| cost:per_request | pass | 0.01 | 0 | 0 | 0 | 0 to 0 | 40 | 0 |
| latency:p95_ratio | pass | 1.5 | 1120.75 | 1000.82 | 0.89299 | 0.860074 to 1.00368 | 40 | 0 |
| latency:p95_ms | pass | 5000 | 1120.75 | 1000.82 | 1000.82 | 894.734 to 1618.83 | 40 | 0 |

## Shown, not judged

| Metric | Baseline | Candidate | Change | Interval | Cases | Advisory |
|---|---|---|---|---|---|---|
| retrieval_relevance | 0.821429 | 0.928571 | 0.107143 | 0.0267857 to 0.196429 | 28 | no |
| reference_correctness | 0.761905 | 0.672619 | -0.0892857 | -0.238095 to 0.047619 | 28 | no |

Judge: not used, status ADVISORY. Results of a judge without a passing validation by a person never decide.

## Releases

| Part | baseline | candidate |
|---|---|---|
| release | sample-rag@1 (ac758ea46485) | sample-rag@2 (37f22a36224e) |
| prompt | sample-rag-answer@1 (03cc3c3caf94) | sample-rag-answer@1 (03cc3c3caf94) |
| model | qwen2.5:1.5b@1 (57e351ea31c0) | qwen2.5:1.5b@1 (57e351ea31c0) |
| model digest | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b | 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b |
| runtime | 0.40.26 | 0.40.26 |
| retrieval | sample-rag-retrieval@1 (d7f74a8fc392) | sample-rag-retrieval@2 (033f38af6015) |

## Arms

| Arm | Answers | Failed | P95 ms | Input tokens | Output tokens | Cost |
|---|---|---|---|---|---|---|
| baseline | 120 | 0 | 1120.75 | 108036 | 5483 | 0 USD (estimated; local_no_provider_charge) |
| candidate | 120 | 0 | 996.85 | 37284 | 5126 | 0 USD (estimated; local_no_provider_charge) |
| repeat | 120 | 0 | 1000.82 | 108036 | 5476 | 0 USD (estimated; local_no_provider_charge) |

## Cases that failed or lost most

- groundedness_lexical: q07, 1 to 0
- groundedness_lexical: q08, 1 to 0
- groundedness_lexical: q18, 1 to 0
- groundedness_lexical: q23, 1 to 0
- groundedness_lexical: q24, 1 to 0
- groundedness_lexical: q38, 1 to 0
- groundedness_lexical: q16, 0.5 to 0
- groundedness_lexical: q22, 1 to 0.5
- groundedness_lexical: q37, 1 to 0.5
- citation_support: q08, 1 to 0
- citation_support: q18, 1 to 0
- citation_support: q23, 1 to 0
- citation_support: q38, 1 to 0
- citation_support: q16, 0.5 to 0
- citation_support: q37, 1 to 0.5
- citation_support: q24, 0.333333 to 0
- answer_relevance: q08, 1 to 0
- answer_relevance: q11, 1 to 0
- answer_relevance: q17, 1 to 0
- answer_relevance: q22, 1 to 0
- answer_relevance: q24, 1 to 0
- answer_relevance: q27, 1 to 0
