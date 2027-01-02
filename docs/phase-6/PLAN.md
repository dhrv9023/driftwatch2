# Phase 6 plan: version registry, paired comparison and release gate

- **Status:** written 2026-12-27 on `phase-6/implementation`, before any code. Decisions were made by the builder under the owner's standing delegation: **accepted under standing delegation, owner review pending**. Also in [ADR-0022](../ADR/0022-phase-6-decisions.md), a proposal then, accepted by the owner on 2026-12-28.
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

## 9. Fix-close, 2026-12-28

After the independent audit of `1df3e98` ([triage](audit-triage.md)) and the owner's decisions of the same day. Where this section and an earlier one differ, this one holds.

### 9.1 The owner's decisions, 2026-12-28

| Id | Decision |
|---|---|
| O1 | P6-10: "Run a second test". A second, stronger, planned degradation is pre-registered before it runs. The first result (inconclusive, exit code 12) stays in the report as test 1, with the values it used. Whatever the second test returns is reported exactly |
| O2 | A question that fails in every repeat of the candidate but never in the baseline must block a release: a policy regression with its own reason code. A question that also fails in every repeat of the baseline does not block and is listed as "pre-existing always-failing". The rule needs at least 2 repeats |
| O3 | The quality tolerance changes from 0.15 to 0.10, as a new pre-registration (version 2). The old policy version and the old results keep their 0.15. The A/A test and the test of the benign candidate are run again |
| O4 | Accepted: P6-D1 to P6-D25, ADR-0022, and the other pre-registered values: 3 repeats; at least 30 cases; 95 % interval from 10,000 resamples; P95 at most 1.5 times the baseline and 5,000 ms; at most 0.01 USD per question; at most 5 % failed answers; groundedness at least 0.30 |

### 9.2 Delegated decisions, owner review pending

| Id | Decision | Alternative rejected, and why | Consequence; reversal | RTM |
|---|---|---|---|---|
| P6-D26 | **Two database roles.** The application connects as `driftwatch_app`: no superuser, owns nothing, may not make roles or databases, no BYPASSRLS. Migrations use the owner role through settings of their own (`DRIFTWATCH_DATABASE_OWNER_USER`, `DRIFTWATCH_DATABASE_OWNER_PASSWORD`). `DRIFTWATCH_DATABASE_USER` and `DRIFTWATCH_DATABASE_PASSWORD` now mean the application role | New names for the application role and the old ones for the owner: every service would keep the powerful password until somebody changes it | An existing installation needs one new password (release-gate.md, "Two database roles"). Reversal: point the user name at the owner; the start then refuses it (D28) | FC1, FC2, FC4 |
| P6-D27 | **The roles are set up by `migrations/env.py` after every migration**, in the same transaction: the role is made or corrected, all its rights are taken away, and the list in `driftwatch_ingest/roles.py` is granted. The password reaches the server only as a SCRAM verifier | A script in the container's init folder: it runs only for an empty volume, so an existing database would never get the role. A migration file: a password would have to be read inside a frozen file | `alembic upgrade head` stays the only step, twice is the same as once, and a table that is made again gets its rights again | FC1, FC3 |
| P6-D28 | **A privileged role is refused at run time.** Every new connection of the application asks once whether its role is a superuser, may make roles, bypasses row security or owns a gate table; if so the connection fails like a database that is not there | A warning in the log: fails open | One short query for each new connection. The API then answers 503 and the worker waits, as in an outage | FC5 |
| P6-D29 | **Migration 0007.** A table `release_runs`, append only like the other two, and all three triggers become `ENABLE ALWAYS`, so that `session_replication_role = replica` no longer switches them off, not even for a superuser | Editing migration 0006: it has been applied. Rights alone: one layer only | The owner role can still disable or drop a trigger. Reversal: migration down; stored runs are lost | FC6, FC14 |
| P6-D30 | **A task `check-registry`** reads all versions, runs and decisions, computes every hash again, follows every reference, checks the chain of decisions, and prints one digest over the registry. `--expect FILE` compares it with a committed listing. The listing in the evidence is checked in CI without a database | A hash chain in the registry itself: the owner role could write it anew, so it would need the committed digest all the same | A rewrite by the owner role of the database is found only by comparing with the digest in Git; a rewrite of both is not found | FC7, FC8 |
| P6-D31 | **Saved-run format 2:** `run_sha256` covers the whole run except itself. Format 1 is still read and decided by the same rules, and says "format 1: hash covers answers only" in every new artifact. Decisions made now have format 2 as well; the committed ones of test 1 are reproduced in their own format | Changing format 1: the committed evidence would no longer be readable | Two formats to read. Evidence in format 1: everything under `docs/evidence/phase-6/release/` | FC10, FC15 |
| P6-D32 | **The store decides what a run is.** The runner puts its run into `release_runs` before the decision. `--saved-run FILE` looks for exactly this run (by its hash) in the store of its project: if it is there, it is the runner's run; if not, it is **imported**, its evidence kind is forced to `fixture`, and every output says so | Reading runs from the store only: the way back after a crash needs the file, and a fixture could not be decided. Trusting the label in the file: the finding | **Every decision now needs PostgreSQL**, also without `--store`. Somebody with the application's password can still insert a forged run | FC14, FC16 |
| P6-D33 | **What is verified before a decision**, each with its own reason and outcome invalid: the releases are registered in this project with exactly the content that the run names (`release_not_registered`, `release_content_mismatch`); the dataset is the one given (`dataset_mismatch`); the evaluators are the present versions (`evaluator_mismatch`); the evidence kind follows from the registered model and the recorded provider (`evidence_kind_mismatch`); the hash is right (`run_corrupt`). The findings are written into the artifact, so CI can decide again without a database | Checking inside the pure function: it would need a database | The engine stays a function of its inputs: run, policy, judge record, verification | FC11 to FC13 |
| P6-D34 | **A/A status.** PASS needs data and a decision that is not invalid. Without data it is `NOT_RUN`; if the decision is invalid for another reason it is `INVALID` | Keeping PASS beside an invalid decision: a reader sees a PASS that proves nothing | Shown in new decisions only | FC17 |
| P6-D35 | **What was in use is recorded:** the runner writes the hashes of the model, the retrieval configuration and the form of the user message that it really used, and the decision compares them with the registered versions (`metadata_mismatch`) | Trusting the check before the run: a saved run would not show it | Format 2 only | FC18, FC19 |
| P6-D36 | **Policy format 2** adds one required field, `block_always_failing`. A policy of format 1 cannot say it, and its hash is unchanged. `--policy` defaults to `release/policies/sample-rag-2.json` | A new optional field in format 1: every hash of a version 1 policy would change | The API has no policy of its own: it shows the one of the stored decision | FC22 to FC24 |
| P6-D37 | **The reason codes stay in the engine** (`decision.REASONS`), where all others are; new ones are added there | A third file of error codes: those registries hold codes of the API and of event validation, not reasons of a decision | No released file changes | FC22 |

Added in stage E:

| Id | Decision | Alternative rejected, and why | Consequence; reversal | RTM |
|---|---|---|---|---|
| P6-D38 | **The document check compares in three ways** (`scripts/phase6_statements.py`): sentences with figures are made from the raw results, the policies and the code and must be in the document word for word; known forms (gate states, exit codes, counts, CI runs, commits, judge, ADR status) are compared wherever they are written; tables are compared row by row. What no source can give is recorded in `facts.json` and quoted | More patterns only: that is what missed 24 of the auditor's 28 statements. All documents generated: nobody would read or correct them. A model that reads the documents: not repeatable, and it would judge its own maker | A rewording of a listed sentence needs a change in the source as well. **A wrong sentence of another form is still not noticed.** Reversal: remove the module | FC25 to FC27 |
| P6-D39 | **The document check is measured with two sets of false statements** (`scripts/doc_mutations.py`), committed before the check was changed (`f53e808`): T may be used while it is improved, H is held back and run once. Numbers are chosen by a hash of their line, sentences are written by hand | Only the list of tests: each of those statements is there because the check knows it, so the list cannot show what is missed. One set: the improvement would be measured on what it was fitted to | The author of both sets and of the check is the same, so H is held back from tuning and not written by somebody else. Reversal: remove the program | FC34 |
| P6-D40 | **The owner's record is the only source for the state of a gate.** The second map `gates` in `facts.json`, which still said "open" for all 14 gates, is removed, and every check reads `owner_gate_decisions` | Both maps with a test that they agree: two places to change at every decision, and nothing reads the second one. The map made from the record by `--write`: the same copy again | Sentences that tell of an earlier day are recorded as quotations and must stay word for word. Reversal: put the map back | FC35 |
| P6-D41 | **One check for all phases from 6 on reads every sentence** (`scripts/statements.py`): states of gates, forbidden phrases, a register of headline figures, the kind beside a number of runs, and references. A forbidden phrase is allowed in a denial only, which the module defines | A hash of every document: it would notice every change and say nothing about truth, and the next writer would renew the hash. A model as reader: not repeatable, and it would judge its own maker. More patterns for each phase: a third copy of the same rules | A true sentence can be refused and then needs other words or an entry with a reason. **A false sentence of another form is still not noticed**; the measured misses are in [mutation-results.md](../evidence/fix-close-audit-2027-01/mutation-results.md). Reversal: remove it from `CHECKS` | FC36 |
| P6-D42 | **The exception of the secret scan for two public hashes (P7-D23) is copied to this branch**, byte for byte from `phase-7/implementation`. CI scans the history of all branches, so since the results of Phase 7 exist a push to this branch is red without it, and `main` would be red after the merge of Phase 6 | Scanning only the history of the pushed branch: less would be scanned. Leaving it: every push here and the merge into `main` would be red for a reason that is not theirs | The test that compares the two values with the configurations is on the Phase 7 branch, because the configurations do not exist here. Nothing else is let through. Reversal: remove the file | FC37 |

### 9.3 Stages

A plan and pre-registration; B two roles; C saved runs; D the five mutants, the owner's rule and policy; E documents; F repeated and hostile tests; G records; H measurement, last.

## 10. Owner decisions 2027-01-01

Given after the independent audit of Phases 6A and 7. They close no gate.

| Id | Decision |
|---|---|
| O1 | P6-10 stays OPEN. The gate was safe in the live tests: no worse candidate was let through. It was also underpowered: with 40 questions it called none of them a regression. A larger question set comes later, target v1.1 or Phase 11A, not scheduled |
| O4 | The document check is made stronger, reads the states of gates from the facts, and the second map of gates is repaired (P6-D39 to P6-D41) |

O2 (failed requests) and O3 (small prompt changes) belong to the live detectors and are recorded with Phases 6A and 7.

P6-D39 to P6-D42 were proposals of the builder on that day. The owner accepted them on 2027-01-02, section 11.

## 11. Owner decisions 2027-01-02

Given after the report of the fixes of 2027-01-01. They change the state of no gate of this phase.

| Id | Decision |
|---|---|
| P6-D39 to P6-D41 | ACCEPTED by the owner on 2027-01-02: the measurement of the document check with two sets, one source for the state of a gate, and one check for all phases from 6 on |
| P6-D42 | ACCEPTED by the owner on 2027-01-02, with the narrow exception of the secret scan for two public hashes |

P6-D26 to P6-D38 are not decided by this; their review stays pending.
