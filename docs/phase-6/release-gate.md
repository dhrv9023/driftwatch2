# The release gate

`driftwatch release check` compares a candidate with a baseline and says whether the candidate may replace it. It deploys nothing. Decisions and their reasons: [PLAN.md](PLAN.md) section 3 and [ADR-0022](../ADR/0022-phase-6-decisions.md).

## Set up

1. Start PostgreSQL with the migrations. README.md, "Run it", starts the whole system; the gate needs `DRIFTWATCH_DATABASE_PASSWORD` and, if it is not on the usual port, `DRIFTWATCH_DATABASE_PORT` in its own environment.
2. Choose the model provider. `DRIFTWATCH_MODEL_PROVIDER=stub` needs no model and shows that the machinery works. `ollama` needs the two models of [the sample application](../phase-3/sample-rag.md).
3. Register two releases. Each command prints the versions that it made or found:

```text
uv run --locked poe release-register --prompt release/prompts/baseline.json
uv run --locked poe release-register --prompt release/prompts/reworded.json
```

4. Check the second against the first. With the stub use `release/policies/stub-2.json`: it answers in a few milliseconds, so a ratio of its times is noise.

```text
uv run --locked driftwatch release check --baseline sample-rag@1 --candidate sample-rag@2 --dataset datasets/rag --output release-check
```

`--policy` is `release/policies/sample-rag-2.json` unless you say something else. The folder then holds `saved-run.json` (every observation, no text), `decision.json` and `decision.md`.

## Releases and versions

A release is a prompt, a model with its digest, runtime and parameters, and a retrieval configuration. The registry gives the numbers: the same content keeps its number, other content gets the next one. No code changes or removes a version, and the database role of the application has no right to; what the owner of the database can still do is under [the two database roles](#the-two-database-roles). A model that is pulled again under the same tag has another digest and so another version; the old release then ends as `metadata_mismatch` until it is registered again. What the runtime does not report is stored as unknown, and such a release cannot pass.

A prompt that holds something like a credential or an address is refused.

## The two database roles

| Role | Settings | Who has its password | What it may do |
|---|---|---|---|
| Application, `driftwatch_app` | `DRIFTWATCH_DATABASE_USER`, `DRIFTWATCH_DATABASE_PASSWORD` | API, worker, sample application, every command | read and add rows; change captured content (retention) and the end of an evaluation run; nothing else. It is no superuser and owns nothing |
| Owner, `driftwatch` | `DRIFTWATCH_DATABASE_OWNER_USER`, `DRIFTWATCH_DATABASE_OWNER_PASSWORD` | PostgreSQL itself and the migration | everything |

Every migration makes the application role, or corrects it, and gives it exactly the listed rights; doing it again changes nothing. A service that is given a role with more power refuses to connect. It then behaves as if PostgreSQL were away: the API still accepts events, the worker waits, and nothing is lost.

Coming from a version before these roles: the password that the database already has belongs to the owner now. Set `DRIFTWATCH_DATABASE_OWNER_PASSWORD` to it, choose a new `DRIFTWATCH_DATABASE_PASSWORD`, and start with `docker compose up --build --wait`; the migration makes the role and all rows stay.

What this gives and what it does not:

- The application cannot change or remove a version, a stored run or a decision, whatever a bug or a stolen application password makes it try. The attempts are in `tests/integration/test_database_roles.py`.
- Whoever has the password of the owner can do everything, also write a version and its hash anew. Triggers stop only a mistake there. This cannot be prevented inside the database, only noticed from outside.
- `uv run --locked poe check-registry` computes every hash again, checks the chain of the decisions and the releases that they name, and prints the digest of the registry. With `--write FILE` it keeps a listing for Git, and with `--expect FILE` it compares: a version that was written anew then shows. Somebody who changes the database and the listing in Git together is not found by it; the history of Git is then the only witness.

## Exit codes

| Code | Outcome | Meaning |
|---|---|---|
| 0 | `pass` | every rule passed, and the baseline could not be told from itself |
| 10 | `regression` | at least one rule failed, or a question always fails that never failed before |
| 11 | `invalid` | the run or its data do not allow a decision: incomplete, too few cases or repeats, too many failed answers, unknown release, unknown digest, missing cost or time, a judge without validation, a saved run that is not what it says |
| 12 | `inconclusive` | the figures allow both answers, or the gate also finds a difference between the baseline and itself |
| 1 to 4 | none | unexpected error, wrong usage, a service is missing, a file or setting is refused |

Treat every code except 0 as "do not release". All reasons are listed, not only the first.

## The policy

A JSON file, for example [release/policies/sample-rag-2.json](../../release/policies/sample-rag-2.json), the default. Version 1 has a tolerance of 0.15 and decided test 1; version 2 has 0.10 and the rule for questions that always fail (owner decisions O3 and O2). Every decision holds the whole policy with its version, and a decision under version 1 can still be made again. Unknown fields, repeated keys, contradictions and a policy without a rule are refused. Once a decision has used a version, the same version with other content is refused.

| Field | Range | Meaning |
|---|---|---|
| `min_repeats` | 1 to 10 | answers per case and arm |
| `min_cases` | 2 to 200 | cases that each rule needs |
| `max_failure_rate` | 0 to 0.5 | share of failed answers of an arm |
| `interval_level`, `resamples`, `seed` | 0.8 to 0.99; 1,000 to 20,000 | the bootstrap |
| `quality[]` | thresholds 0 to 1 | `max_regression` against the baseline, `min_value` for the candidate |
| `cost` | US dollars as text | `max_per_request`; `max_per_batch` for one answer to every case |
| `latency` | ratio 1 to 100 | `max_p95_ratio` against the baseline, `max_p95_ms` for the candidate |
| `missing_cost` | `fail` or `exclude` | an unknown cost makes the run invalid, or the answer is left out; a case without any known cost is counted as excluded. Never zero |
| `block_always_failing` | `true` or `false` | whether a question blocks that every repeat of the candidate failed and no answer of the baseline. Policy format 2 must say it; format 1 cannot |

## How it decides

- Three arms answer every case: the baseline, the candidate, and the baseline again. Whole passes take turns, so that a machine that warms up favours nobody.
- The value of a case is the mean over its repeats. A failed answer counts as 0. The interval comes from resampling the cases, not the repeats.
- A regression rule fails if the change is beyond the tolerance and the interval excludes "no change"; it passes if the whole interval is within the tolerance; otherwise it is inconclusive. A limit fails or passes if the whole interval is on one side.
- The third arm is the A/A comparison. If the gate finds a difference between the baseline and itself, it blames no candidate.
- A judge's results are shown as advisory. They can decide only after a person has validated exactly that judge, and that record is read again for every decision. Today there is no such validation, and the gate runs no judge.

- A question that fails in every repeat of the candidate and never in the baseline blocks: reason `question_always_fails` with its id. "The baseline" is both of its arms. A question that always failed before too is listed as pre-existing and does not block; one that also failed sometimes is listed as well. With one repeat the rule does not apply. An invalid run stays invalid: three such questions among 40 are more failed answers than the policy allows.

## What a saved run must be

A saved run can come from anywhere, so nothing in it is believed. Before every decision, with its own reason and outcome `invalid`:

| Checked | Reason |
|---|---|
| its hash over the whole run (format 2) | `run_corrupt` |
| both releases are registered in the project of the run | `release_not_registered` |
| they have exactly the content that the run names, and are the ones asked for | `release_content_mismatch` |
| the prompt, the model and the retrieval that really ran, before and after, are the registered ones | `metadata_mismatch`, `metadata_unverified` |
| the dataset is the one given with `--dataset`, with the same questions and drafts | `dataset_mismatch` |
| the evaluators are the present ones in their present versions | `evaluator_mismatch` |
| the evidence kind follows from the provider that ran and the registered model | `evidence_kind_mismatch` |

The runner puts its complete run into the table `release_runs` before it decides. A file is recognised by its hash there. A file that is not there is **imported**: it counts as evidence kind `fixture`, whatever it says, and one that says something else is invalid. So a decision can say `live-model` only for a run that the runner itself made and stored. Honest limits: somebody with the password of the application can add a made-up run to the table, and if storing a run fails, its file cannot be used for a live decision later; run the check again.

Runs of format 1, from before 2026-12-28, are still read. Their hash covers the answers only, and every output says "format 1: hash covers answers only". They were never in the store, so they count as fixtures. The committed evidence in format 1 is everything under `docs/evidence/phase-6/release/`.

## Deciding again

```text
uv run --locked driftwatch release check --saved-run release-check/saved-run.json --dataset datasets/rag --store
```

Needs no model, but PostgreSQL: it knows the run and the releases. `--store` also keeps the decision. The same saved run, policy and judge record give the same decision, byte for byte. This is also the way back after a crash:

| Stopped | Then |
|---|---|
| during the run, or before the run was stored | the file can only become `invalid`. Start again |
| after the run was stored, before or after the decision was stored | decide again as above; nothing is stored twice |

## Reading a decision

`GET /v1/comparisons/{decision_id}` with a token of the project (`sample-rag`, unless `--project` said something else) gives the stored decision under `comparison`. An unknown id and one of another project give the same 404. There is no list. Codes and limits are those of the [query API](../phase-4/query-api.md).

`uv run --locked poe check-decisions --database` checks that no stored decision was changed, removed from the middle or added later. It cannot see that the newest ones were removed, or a history that the owner of the database wrote anew.

## In a pipeline

[examples/release-gate.yml](../../examples/release-gate.yml) shows the gate on a runner of your own with Ollama. It is not enabled here. The hosted CI of this repository has no model: its gate runs say `stub` in the output, in the decision and in the summary of the job.

## What it cannot say

- The metrics compare words, not truth. A prompt can be tuned to them.
- 20 of the 40 questions were drafted by an AI and reviewed by nobody. Every decision says so.
- With 40 cases the interval around a change of a metric reached about 0.05 to 0.15 to each side in test 1, so a change near the tolerance of 0.10 ends as `inconclusive`.
- P95 latency belongs to the machine and the hour of the run.
- Local models cost nothing in the catalog, so the cost rule matters only for metered providers.
