# Phase 6 plan: version registry, paired comparison and release gate

- **Status:** written 2026-12-27 on `phase-6/implementation`, before any code. Decisions were made by the builder under the owner's standing delegation: **accepted under standing delegation, owner review pending**. Also in [ADR-0022](../ADR/0022-phase-6-decisions.md) (Proposed).
- **Authority:** CLAUDE.md, accepted ADRs, docs/PHASE_GATES.md, docs/ROADMAP.md. Where a source is silent, the narrowest reading is taken and recorded here.
- **Evidence kinds:** `stub`, `fixture`, `live-model` (Ollama, home laptop only).
- **Requirements and their tests:** [RTM.md](RTM.md). **Every value fixed before any run:** [PREREGISTRATION.md](PREREGISTRATION.md).

## 1. Scope

| Gate | Demonstrated by |
|---|---|
| P6-1 immutable versions | registry tests, SQL attempts to change a version, kill proofs |
| P6-2 pairing and recorded inputs | saved-run format and pairing tests |
| P6-3 independent rules, missing data | one test per rule, both missing-data policies |
| P6-4 fail closed | one test per condition |
| P6-5 A/A test | measurement I1 |
| P6-6, P6-7 repeats and uncertainty | engine tests, decision artifact |
| P6-8 exit codes | one command test per code |
| P6-9 same decision | the same saved run twice, in two processes and under other hash seeds |
| P6-10 degraded and within policy | measurements I2 and I3; fixture variants in CI |
| P6-11 artifacts | schema and content tests |
| P6-12 evidence kind in CI | CI summary, example pipeline |
| P6-13 judge | fixture records: advisory, passing, mismatch, hand-edited |
| P6-14 comparison API | API tests |

**Not built:** automatic deployment or rollback, live detectors, any screen, a command to compare or export (F-53, v1.2), a benchmark. See "Not in scope" in the RTM.

## 2. Architecture

```text
release/prompts/*.json --> scripts/register_release.py --> registry_versions (PostgreSQL, append only)
                                                                 |
driftwatch release check --baseline R@1 --candidate R@2 ---------+
        |  passes: baseline, candidate, baseline again (turning order)
        v
saved-run.json --> engine.decide(saved run, policy, judge state) --> decision.json, decision.md
        |                       pure function                             |
        +-- --saved-run: decide again without a model                     +--> release_decisions --> GET /v1/comparisons/{id}
```

| Part | Place |
|---|---|
| Policy, statistics, saved run, engine, artifact (no I/O, no database) | `packages/evaluations/src/driftwatch_evaluations/release/` |
| Registry and decision store | `packages/ingest`, migration 0006 |
| Running the arms, registering, the command | `apps/cli`, `scripts/register_release.py` |
| Comparison API | `apps/api` |
| Prompts and policies | `release/` |

## 3. Delegated decisions

Each: choice; rejected alternative and reason; consequence and reversal; RTM rows.

| Id | Decision | Alternative rejected, and why | Consequence; reversal | RTM |
|---|---|---|---|---|
| P6-D1 | **One append-only table `registry_versions`** for the kinds `prompt`, `model`, `retrieval` and `release`, keyed by project, kind, name and version. Content is canonical JSON text with its SHA-256 | A table per kind: four copies of the same immutability rules, and four places to forget one | The shape of each content is checked in code, not by columns. Reversal: a migration that splits the table | G1, RA1-RA4 |
| P6-D2 | **The registry gives the version number** (1, 2, 3 for each name). Identical content gives the existing version back; other content always gets a new one | The caller names the version: a forgotten bump would have to be refused, and a changed model digest has no natural name | Nobody can change content under an old number, not even by mistake. The prompt's own label stays inside the content | G1 |
| P6-D3 | **Immutability is enforced in the database** by triggers that refuse UPDATE, DELETE and TRUNCATE, and the code has no function for them | Only in code: any SQL client could change a version. Revoked rights: the application owns its tables, so it could grant them again | An owner of the database can still drop a trigger; the content hash then shows a change on the next read. Reversal: drop the triggers | G1, AR-15 |
| P6-D4 | **A release is a registered version too:** the references and hashes of one prompt, one model and one retrieval version. The command takes `name@version` | Three options per arm: easy to mix up, and no single identifier for a baseline | One more kind in the table | G1, RD1 |
| P6-D5 | **Required metadata.** Prompt: id, label, system text, form of the user message. Model: provider, tag, digest, runtime version, sampling parameters. Retrieval: configuration id, chunking id and settings, top-k, minimum similarity, embedding model and digest. A digest or runtime that the provider does not report is stored as `null` | Inventing `unknown-1`, or refusing to register: the first is a lie, the second hides that the model exists | A release with a missing digest can be registered but not pass: `metadata_unverified` | G1, G4, RA2, RA3 |
| P6-D6 | **Registering is a step of its own** (`poe release-register`), not a side effect of the check. It is a script and not a `driftwatch` subcommand, because ADR-0016 fixes the v1 command list | Registering inside `release check`: then no baseline could ever be unknown, and that gate condition would be empty | A user runs two commands. Reversal: call the same function from the command | G4 |
| P6-D7 | **A prompt text goes through the redaction of Phase 4; a prompt that it would change is refused** | Storing the redacted text: the registered prompt would not be the one that runs | A prompt that needs an address or a credential-like example cannot be registered | AR-5, RA1 |
| P6-D8 | **The saved run is one JSON file** with every observation of three arms: baseline, candidate and the baseline again. The decision reads nothing else but the policy and the judge record | Reading evaluation tables: a decision would depend on a database, and CI could not repeat it | About 150 KB for 40 cases and 3 repeats. No text, only ids, counts, times and hashes | G2, G9 |
| P6-D9 | **Dataset: all 40 questions of `datasets/rag`** (both files of cases). The judge's claims are never read by a gate run | A copy in a new folder: a second dataset with the same questions, apart from the judge record that the gate must read | 20 of the 40 questions are AI-drafted drafts; every result says so | C5 |
| P6-D10 | **Pairing by case.** The value of a case in an arm is the mean over its repeats; the difference is taken per case. A failed answer counts as 0 and stays. A case that does not apply (Phase 5 rule) in all repeats of either arm is left out of that metric and counted | Pairing each repeat with one of the other arm: repeats have no natural partner, and 120 pairs would look like more evidence than 40 cases give | An answer that abstains lowers `answer_relevance`, which the example policy gates, so abstaining is no way to pass | G2, RB1 |
| P6-D11 | **Uncertainty: percentile bootstrap over cases**, resampling the paired cases with a recorded seed; one stream per rule | A paired t interval: shares between 0 and 1 with many ties are far from normal at 40 cases, and it has no form for a P95. BCa: better coverage in theory, one more thing to get wrong | With few cases the interval is somewhat too narrow; stated in the results. If every case has the same difference, the interval is a point. Bounded by 200 cases, 10 repeats, 20,000 resamples | G7 |
| P6-D12 | **Three answers for each rule.** Regression rules: *fail* if the measured change is beyond the tolerance and the interval excludes "no change"; *pass* if the whole interval is within the tolerance; otherwise *inconclusive*. Absolute limits: *fail* or *pass* if the whole interval is on one side | Comparing the point only: chance decides near the limit (ADR-0005). Failing only if the whole interval is beyond the tolerance: a drop of 0.25 with a tolerance of 0.15 would usually be called ambiguous | A small true regression inside the tolerance passes by design | G7, G8 |
| P6-D13 | **Order of the outcomes:** invalid, then A/A not passing (inconclusive), then regression, then inconclusive, then pass. All reasons are listed, not only the first | Regression before A/A: a gate that finds a regression between a release and itself has no credit for finding another | A noisy machine never blames a candidate | G4, G5, G8 |
| P6-D14 | **Every check carries its own A/A comparison** (baseline against the baseline again, same rules). PASS: no rule fails. FAIL: one does. NOT_RUN: missing. The rate of false fails is measured apart (I1) | One A/A test per release of DriftWatch: says nothing about the noise of tonight | A third more time per check | G5, G11 |
| P6-D15 | **Passes, not questions, take turns.** One pass is all cases of one arm; the order of the arms turns with each repeat. Each pass begins with one question that is not recorded | Asking the same question to all arms in a row: the runtime reuses the last prompt, so the second arm would look faster. One arm after the other: a machine that warms up would favour one | Drift within a repeat stays; it is what A/A measures | G2 |
| P6-D16 | **P95 latency over all completed answers of an arm.** The rule limits the ratio candidate to baseline, and optionally the absolute value. The time is that of the whole question in process: retrieval, model and parsing | Median over the repeats first: hides the slow answers a P95 is for. Time of the model call only: misses a longer retrieval | A failed answer has no time and is counted; the failure limit guards against "failing fast" | G3, RC4 |
| P6-D17 | **Cost from the Phase 4 catalog**, for the chat and the embedding call together, as decimal text with state and basis. A missing cost is `unknown`. The policy says what then happens: `fail` (default: the run is invalid) or `exclude` (left out, counted, and the minimum sample still holds). Never zero | Taking the mean of what is there without saying so | Local models cost 0 by the catalog (basis `local_no_provider_charge`), so the cost rule shows its effect in fixtures only | G3, RC3 |
| P6-D18 | **Exit codes: 0 pass, 10 policy regression, 11 invalid or incomplete, 12 inconclusive.** 1 to 6 keep their Phase 5 meaning; a refused policy or setting is 4, because no decision exists | Reusing 5 for incomplete: a pipeline could not tell `eval run` from the gate | 0 is shared with Phase 5 on purpose: every shell reads 0 as "go on" | G8 |
| P6-D19 | **The policy is a JSON file with a version**, strict: unknown fields, repeated keys, contradictions and policies without a rule are refused. The same policy id and version with other content is refused once a decision has used it | YAML: a new dependency for the same content | A new threshold needs a new version | RC, AR-6 |
| P6-D20 | **The decision id is a UUID made from the project, the hash of the saved run, of the policy and of the judge state.** The artifact holds no clock time of the decision | A random id: the same saved run would give two decisions that only look different | Deciding again after a crash finds the same decision; storing it twice is no error | G9, AR-12 |
| P6-D21 | **`release_decisions` is append only** (as D3), and each row carries a hash over its artifact and the row before it. `poe check-decisions` checks the chain, and in CI the committed decisions against their saved runs | Signatures: a key has to live somewhere, and the only machine is the owner's | Not detected: removing the newest rows, or rewriting the whole chain with the rights of the database owner | AR-15 |
| P6-D22 | **Comparison API: `GET /v1/comparisons/{decision_id}`**, one decision, from the stored artifact, after its hash is checked. No list | A list or a search: no source asks for it | Phase 10A reaches a comparison by its id | G14 |
| P6-D23 | **Judge metrics.** They are always shown as advisory. A policy may name one; it is gated only if the validation record passes the Phase 5 check (`verified_record`), says TRUSTED, was labelled by a person, and is for exactly the judge in the saved run. Otherwise the decision is invalid, `judge_not_validated`. The record is read again at every decision | Ignoring the rule in silence: the policy would look stricter than it is | Gate runs in this phase have no judge, so such a policy cannot pass now | G13, C1 |
| P6-D24 | **One guard for every output file** (`files.guard_output`): never into a dataset folder, never over a file in an evidence folder, and over an existing file only if it is of the same format | Never overwriting anything: `eval run` twice in one folder would fail, a change without a need | Used by `eval run --output` as well (F6) | AR-18 |
| P6-D25 | **No new dependency, no new image, no new error code, no change of the event contract** | | Registry v2 has `not_found`, `invalid_value` and the codes of the query API; that is enough | C2 |

## 4. The four outcomes

| Outcome | When |
|---|---|
| `invalid` | any of: `run_incomplete`, `pairing_broken`, `run_corrupt`, `insufficient_sample`, `insufficient_repeats`, `failure_rate_exceeded`, `unknown_baseline`, `unknown_candidate`, `metadata_unverified`, `metadata_mismatch`, `metric_missing`, `cost_unknown`, `latency_unknown`, `judge_not_validated` |
| `inconclusive` | not invalid, and the A/A status is not PASS (`aa_failed`, `aa_not_run`), or no rule fails and at least one is inconclusive (`interval_too_wide`) |
| `regression` | not invalid, A/A is PASS, at least one rule fails (`quality_regression`, `quality_below_minimum`, `cost_above_limit`, `latency_regression`, `latency_above_limit`) |
| `pass` | none of the above (`within_policy`) |

A file that is not a saved run at all ends with exit code 11 and no artifact.

## 5. What happens when a step is killed (AR-12)

| Killed | State afterwards | What to do |
|---|---|---|
| during the passes | `saved-run.json` says `running`, with the passes that were complete | deciding on it gives `invalid`, `run_incomplete`; start again |
| after the last pass, before the decision is stored | the complete saved run is on the disk | `--saved-run`: the same decision, stored once |
| after it was stored, before the artifact is written | the decision is in PostgreSQL and in the API | `--saved-run`: the same bytes are written |

## 6. Register rows

| Id | Row | Assignment |
|---|---|---|
| H1 | A/A tolerance and repeats; N; uncertainty method and level; minimum sample; thresholds; exit codes | do now, A: PREREGISTRATION |
| H2 | Labels of the judge validation are made by an AI | defer: the owner. The gate does not rely on the judge (D23) |
| H3 | The judge accepts added negations; a better prompt needs new labelled claims | accept: no judge is used in this phase |
| H4 | P5-F5 pooled figures | do now, B |
| H5 | P5-F6 output overwrites | do now, B |
| H6 | P5-F7 attribute names | do now, B |
| H7 | P5-F10 lexical threshold | do now, B |
| H8 | P5-F11 order of the integration suite | do now, B |
| H9 | P5-F13 question of stop words | do now, B |
| H10 | P5-F14 unmapped httpx errors | do now, B: gate runs use the Ollama provider, which uses httpx |

## 7. Tests

Unit tests for every rule and boundary of the engine; contract tests for the artifact schema and released files; integration tests for migration 0006, immutability by SQL, project scoping, store and API; a proof script (`poe proof-release`) for the whole path with outages and kills; kill proofs and own mutations in the self-review.

## 8. Threat model

Assets: registered versions, saved runs, policies, decisions, the judge record, the owner's files, prompts. Actors: a developer in a hurry, a caller with a token of another project, a person with access to the files, a person with the rights of the database owner.

| Abuse | Answer | What it does not stop |
|---|---|---|
| Changing a released version | triggers, no code path, hash checked on every read | the database owner who drops the trigger and also rewrites the hash |
| Editing a stored decision or its order | hash chain, checked by the API (own hash) and by `poe check-decisions` | rewriting the whole chain; removing the newest rows |
| Editing a saved run | its own hash over the observations | a person who also computes the new hash; committed runs are compared with Git by the manifest |
| Weakening a policy under the same version | refused after its first decision; the hash is in the artifact | a new, weaker version: visible in the artifact, not refused |
| Editing the judge record | Phase 5 check of the record against labels and raw output | as documented in Phase 5 |
| A candidate that games one metric (abstains, answers nothing, fails fast) | failures count as 0, `answer_relevance` counts an abstention as 0, failure limit, minimum sample | a prompt tuned to the lexical metrics: they measure words, not truth |
| Reading another project's comparison | the project comes from the token; unknown and foreign ids give the same 404 | |
| Oversized run, policy or resampling | limits on bytes, cases, repeats, resamples; a time-bounded test at the maximum | |
| A credential in a prompt | refused by the redaction rule | shapes that the redaction does not know |
| An output option that points at a dataset or evidence | the output guard | |
| A decision that depends on chance | seeds recorded, no clock, no hash order | |
