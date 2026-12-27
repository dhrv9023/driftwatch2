# Offline evaluation

What the evaluation engine measures, how, and what its figures cannot say. Decisions: [ADR-0021](../ADR/0021-phase-5-decisions.md) and [PLAN.md](PLAN.md), D7 to D23. Code: `packages/evaluations`, `apps/cli`, `datasets/rag`.

```text
uv run driftwatch eval run --dataset datasets/rag
```

With the default settings this needs no container and no model: the stub answers, and the run is marked `stub`. Figures of a stub run say that the machinery works, nothing about the quality of a model.

## What each evaluator tests

| Evaluator | Question | Numerator | Denominator |
|---|---|---|---|
| `retrieval_relevance` | Do the retrieved passages come from the expected documents? | passages of an expected document | retrieved passages; 1 if none was retrieved |
| `citation_support` | Does a cited passage hold the claim? | claims that a cited passage supports | all extracted claims |
| `groundedness_lexical` | Do the words of a claim stand in one retrieved passage? | supported claims | all extracted claims |
| `groundedness_judge` | Does a local model find the claim in the passages? | supported claims | all extracted claims, also those without a verdict |
| `answer_relevance` | Is the answer about the question? | 1 if it is | 1 |
| `reference_correctness` | Are the required facts of the reference answer there? | facts found | required facts |

- **Groundedness is not truth.** It compares an answer with the passages that the model was given. A grounded answer is wrong if its passage is wrong, and a true answer is not grounded if no passage says it. No figure here detects hallucinations in general, and none is called so.
- **There is no combined score.** The evaluators answer different questions, and an average would hide which one failed.
- **The lexical evaluators compare words.** They check numbers, paths, names in code form and negation exactly, and other words without their endings. They cannot see that two different words mean the same, and never report `contradicted`: a contradiction is `unsupported` for them.
- `answer_relevance` is the weakest signal. It takes an answer to a neighbouring question for a relevant one. Since version 2 (Phase 6, audit P5-F13) a question of stop words only does not apply; version 1 called every answer to it relevant. No question of `datasets/rag` is of that kind, so its figures are the same in both versions.

Every deterministic evaluator has an accuracy bar, fixed before the code: [EVALUATOR-BARS.md](EVALUATOR-BARS.md). The result on the fixture:

| Evaluator | Right | Accuracy | Bar |
|---|---|---|---|
| `retrieval_relevance` | 20 of 20 | 1.000 | 1.00 |
| `reference_correctness` | 40 of 40 | 1.000 | 0.95 |
| `citation_support` | 44 of 44 | 1.000 | 0.90 |
| `groundedness_lexical` | 64 of 64 | 1.000 | 0.85 |
| `answer_relevance` | 35 of 40 | 0.875 | 0.80 |

The cases are **constructed**, for example a sentence copied from a passage or a number that was changed. Such cases are easier than real answers, so these figures are an upper limit and not an accuracy on real answers. One correction was made after the first scoring: number words above twelve were not read as numbers, which a unit test showed and the fixture did not. The figures before and after are the same.

## Claims

An answer is cut into sentences and list entries by fixed rules, without a model. Questions, headings, code blocks and fragments are not claims; a claim that occurs twice counts once. Each claim gets one of four categories: `supported`, `contradicted`, `unsupported`, `insufficient_context` ([definitions](JUDGE-VALIDATION.md)).

## Which cases count

Each result has a state:

| State | When | In the averages |
|---|---|---|
| `ok` | there is a figure | its value |
| `incomplete` | the application or the judge gave no answer | **0** |
| `extraction_failed` | the answer has no claim, or more than the limit of 20 | **0** |
| `not_applicable` | the case has no expectation, or the answer only says that the passages hold no answer | left out, and counted |

A result that was never written, because the run was killed, counts as **0** as well (`missing`). `score` is the mean of the values over all cases that apply. `score_of_complete` leaves the failures out and only stands beside it. The pooled `numerator` and `denominator` count every extracted claim, since Phase 6 also those of a case for which the judge gave no verdict at all (audit P5-F5). An answer that never came has no claims to count; it lowers the `score` only. An answer that abstains is left out of the claim evaluators, but not of `answer_relevance` and `reference_correctness`, where it counts as 0: abstaining always is not a way to a good score.

## Datasets

`datasets/rag` holds 40 questions about the corpus of the sample application: 15 for development, 25 held out, split by question with a recorded seed. `dataset.json` holds the version, the chunking id and the SHA-256 of every file; its own hash is the hash of the dataset. A changed file, another chunking or an unknown field is refused. 20 questions were drafted by the builder and are marked `draft`; a held-out draft carries no expectation until the owner has reviewed it.

`uv run poe dataset-build` makes the files again, byte for byte.

## A run

- Before the first question everything that can be refused is refused: dataset, settings, output file.
- The record is one JSON file. It is never written into the folder of a dataset, never over a file of the evidence (a folder with a `MANIFEST.md`), and over any other file only if that is an earlier run record (Phase 6, audit P5-F6). It names the dataset hash, model and digest, prompt and its hash, retrieval configuration, seed, sampling parameters, and name and version of every evaluator.
- `configuration_sha256` covers all of that; `results_sha256` covers every verdict and count. Two stub runs of one configuration have the same two hashes. **With Ollama the second can differ:** temperature is 0 and the seed is fixed, but identical output on a GPU is not guaranteed. `--repeats` (1 to 20) shows how much it varies.
- `--store` also writes the run to PostgreSQL, each result as soon as it exists. A killed run stays visible as `running`.
- **No text is stored**, neither in the file nor in the database, also not for a project on the capture allowlist: results hold ids, counts, verdicts and the SHA-256 of each claim. A hash can be guessed by someone who already has a candidate text.

## The command

| Exit code | Meaning |
|---|---|
| 0 | good |
| 1 | unexpected error |
| 2 | wrong usage |
| 3 | a needed service is not ready |
| 4 | the dataset, a setting, the output file or the validation record of the judge is refused |
| 5 | the run finished with incomplete cases |
| 6 | degraded (`health` only) |

`driftwatch health` asks the readiness endpoint of the API. Results go to the standard output, logs and errors to the standard error.

## Reading runs from the API

| Endpoint | Answers |
|---|---|
| `GET /v1/evaluations` | the runs of the project, newest first, at most 100 |
| `GET /v1/evaluations/{run_id}` | one run with at most 1,000 results |

Token, limits, time-outs and errors are those of the [query API](../phase-4/query-api.md). `truncated` says that there is more; the summary always covers every stored result. The run of another project gives the same 404 as one that does not exist. There is no endpoint that starts a run.

## The judge

Off by default (`DRIFTWATCH_JUDGE_MODEL=none`). It is one more evaluator, and the others do not change when it is on, off or broken. Its output must match a schema; a malformed answer, a time-out or a missing model is counted with its reason and never asked again. After 3 failed calls in a row that say that the model is unavailable, the rest of the run is not asked.

**It is advisory until it is validated.** The flag `advisory` is in every one of its results, in the summary, in the API and in the output of the command. Only a validation record for exactly the same model digest, prompt, evaluator version, parameters and held-out labels removes it, and only with the status TRUSTED. The rule was fixed first: [JUDGE-VALIDATION.md](JUDGE-VALIDATION.md).

**The status is not taken from the record.** Who labelled comes from `dataset.json`, and labels that are not human can never give TRUSTED. Where the record claims TRUSTED, the verdicts in the raw output are scored again. If `judge-validation.json` says something else, `eval run` refuses to start, also without a judge, with exit code 4 and the name of the field.

**Result of the validation (2026-12-27): `qwen2.5:7b` is ADVISORY.** On 98 held-out claims it agreed with the labels on `supported` or not in 95 cases (specificity 47 of 49, recall 48 of 49). That is above every minimum, but the labels were made by an AI and not by a person, so the rule does not allow TRUSTED. It named the right one of the four categories in 73 of 98 cases only: use it for `supported` or not, not for the kind of failure. Its two dangerous mistakes were claims with an added negation. Every figure, the disagreements and the limits: [results.md](../evidence/phase-5/results.md).

The passages and the claim are marked as data. A small model can still be misled by a text that gives it orders; that is a reason for the validation, not something the marks exclude.

## Limits

- One corpus (the Prometheus documentation), English only.
- One annotator made the labels, an AI and not a person, so nothing can be said about agreement between annotators.
- An evaluation reads the sample application's own pipeline in process, not the traffic of a running service.
- **The guard of the held-out set detects changes, it does not prevent them.** `uv run poe check-held-out`, also a step in CI, fails if the ledger or a raw output was deleted or altered since it was committed, if a freeze or a run is not in the ledger, or if the validation record does not follow from the raw output. The commands for tuning, freezing and the held-out run refuse to go on in the same cases. **It does not see** a Git history that was itself rewritten, a run on a copy of the files outside the repository, or a script that calls the judge directly.
