# DriftWatch: Phase 6 Completion Report

- **Format:** roadmap section 5; evidence fields of PHASE_GATES section 1.1. **Date (UTC):** 2026-12-28.
- **Branch:** `phase-6/implementation`, from `e73291e` (end of `phase-5/implementation`; Phase 5 was neither merged nor tagged then). Not merged, not tagged.
- **Machines:** `home` (Windows 11 Home, about 15 GB RAM, 4 GB GPU) and `ci`. **Kinds:** `stub`, `fixture` and `live-model`, named per item.
- **Author:** Claude (AI), which wrote the code, the policy, the three prompts and half of the questions. **This is not an independent validation.**
- **Gates:** none has been decided at the time of sections 1 to 14. The owner's decisions of 2026-12-28 are in section 15.

## 1. Verdict

**Built, with one gate not met.** The degraded prompt: inconclusive, where P6-10 asks for a failure. The gate did not let the candidate through, but it did not show a regression with a live model either. Everything else has evidence, with the limits named below. An independent audit and the owner's closeout are next.

## 2. What was built

- **A registry** of prompt, model, retrieval and release versions that neither the code nor SQL can change (migration 0006).
- **A decision engine:** paired cases, bootstrap intervals, three answers for each rule, four outcomes, an A/A comparison in every check. The same inputs give the same bytes.
- **`driftwatch release check`** with exit codes 0, 10, 11 and 12, a saved run, and reports in JSON and Markdown.
- **An append-only decision store** with a hash chain, `poe check-decisions`, and `GET /v1/comparisons/{decision_id}`.
- **The rows of the register** for this phase, a proof (`poe proof-release`) that runs in CI, an example pipeline that is not enabled, and a check of these documents against the raw results.

No dependency, image or model was added. The event contract is unchanged.

## 3. Stages

| Stage | Commits | CI run | Result |
|---|---|---|---|
| A Plan, pre-registration | `262e158`, `4e00a36` | 52148518984 | cancelled by the next push; covered by stage B |
| B Register rows | `52cae2f` to `0932f5c`, `6276f84` | 52149766803 | green |
| B Progress, state of the proof | `16aafcb` | 52157221609 | green |
| C, D Registry, engine, store | `0304f6c`, `7a95595`, `69ff9e3` | 52204102959 | **red**: a test that lists all tables; the whole suite had not been run before the push |
| E Command, API, CI | `4eb1e78` to `c22279c` | 52209006942 | green |
| F, G Proof, self-review | `93f11ec`, `d015841` | 52217308700 | green |
| H, I Measurement, records | the commit of this report and later ones | in the builder's final message | |

## 4. Gate matrix

"Ready": evidence exists. "Limited": evidence exists and a limit matters. The tests of each gate are in the [RTM](../../phase-6/RTM.md), files with their hashes in the [manifest](MANIFEST.md).

| Gate | State when written | Evidence | Kind |
|---|---|---|---|
| P6-1 immutable versions | ready | tests; 8 of 8 kill proofs | fixture, stub |
| P6-2 pairing, metadata | ready | tests, saved runs | fixture, live-model |
| P6-3 rules, missing data | ready | tests | fixture |
| P6-4 fails closed | ready | tests, proof, kill proofs | fixture, stub |
| P6-5 A/A test | **limited** | 0 false fails in 30 trials, upper bound 0.095. The model repeats itself almost exactly, so quality had no noise to resist | live-model |
| P6-6 repeats | ready; **limited in use** | 3 repeats, recorded. They tell little for the same reason | live-model |
| P6-7 uncertainty | ready | intervals and seed in every decision | live-model |
| P6-8 exit codes | ready | a test for each code | stub |
| P6-9 same decision again | ready | 4 of 4 repeated decisions identical | live-model, stub |
| P6-10 degraded fails, in-policy passes | **not met for the first half**; second half ready | [results.md](results.md) section 2. With a stand-in for the model the degraded prompt is a regression | live-model, stub |
| P6-11 artifacts | ready, for the owner to look at | [degraded](release/i2-degraded/decision.md), [reworded](release/i3-within-policy/decision.md) | live-model |
| P6-12 CI says its kind | ready | summary of the integration job; [example](../../../examples/release-gate.yml) | stub |
| P6-13 judge | ready | tests with four kinds of record | fixture |
| P6-14 comparison API | ready | API tests, proof | stub |

The [RTM](../../phase-6/RTM.md) has 86 rows. Open ones: G10 (the degraded prompt) and H2 (labels by a person).

## 5. The judge

The judge is ADVISORY: its labels are made by an AI. The gate runs no judge, and it reads the validation record for every decision. A judge metric in a policy makes the decision invalid as long as the record is not passing, not labelled by a person, or not for exactly that judge.

## 6. Tests

| What | Result | Kind |
|---|---|---|
| Unit and contract tests | 3,807 passed, 0 failed, 0 skipped | fixture |
| The whole integration suite, seeds 611 (at `7d56e84`), 612 and 613 (at `93f11ec`) | 165 passed each time | stub |
| Each integration test alone | 165 passed | stub |
| Proofs of Phases 2 to 5 again; `poe proof-release` | passed | stub |
| Kill proofs and own mutations | 13 of 13, 8 of 8, and 48 of 49 (the last one changes nothing) | fixture |
| Live measurements I1 to I4 | [results.md](results.md) | live-model |

## 7. Privacy

Ten channels, capture off and on: no hit ([self-review](self-review.md) section 3). Saved runs and decisions hold ids, counts, times, versions and hashes. Prompt texts are in the registry, on purpose.

## 8. DECISIONS FOR OWNER REVIEW

All of P6-D1 to P6-D25, with the rejected alternative and the way back, are in [PLAN section 3](../../phase-6/PLAN.md); [ADR-0022](../../ADR/0022-phase-6-decisions.md) is **accepted** since 2026-12-28; it was a proposal when this section was written. First:

| Topic | What was decided | Question for you |
|---|---|---|
| **P6-10** | Nothing was changed after the result | Accept it as limited, or ask for a new pre-registered test: more questions, or a prompt that is worse in a way that matters. Choosing a prompt until it fails would prove nothing |
| Values ([PREREGISTRATION](../../phase-6/PREREGISTRATION.md) section 2, `4e00a36`) | 3 repeats; 30 cases; 95 %; 10,000 resamples; tolerance 0.15; minimum 0.30; P95 at most 1.5 times and 5,000 ms; 0.01 USD; 5 % failures; A/A rate 0.10 | Accept them? The tolerance is wide because 40 questions cannot show less |
| A case that always fails | Allowed up to 5 % of the answers; q15 of the reworded prompt is one | Should a case that fails in every repeat stop a release? |
| D13 | A failed A/A test comes before a regression | Accept |
| D17 | An unknown cost of a **failed** answer is counted and does not make the run invalid; costs must be in USD | Accept |
| D16 | Latency is compared only for cases that both arms completed | Accept |
| D14 | The A/A comparison uses the same rules, also the absolute limits | Accept |
| D22 | One decision by id, no list | Phase 10A builds on it |
| `stub-1.json` | A policy of its own for the stub, without a latency ratio: a ratio of a few milliseconds is noise | Accept |
| D25, D9 | No new dependency; all 40 questions, half of them unreviewed drafts | Review q21 to q40 |

## 9. Register rows and changed behaviour

**Done:** F5, F6, F7, F10, F11, F13 and F14 of the audit of Phase 5, each with a test and a kill proof. **Accepted:** the weakness of the judge with negations. **The owner's:** labels by a person.

**Behaviour of audited code that changed:**

- More names of attributes are redacted (F7).
- Every httpx error of the Ollama provider has a kind (F14).
- Answer relevance is version 2: a question without content words does not apply (F13).
- Pooled figures count the claims of a failed case, in the run and in the API (F5).
- `eval run --output` replaces only an earlier run (F6).
- The sample pipeline takes the prompt as a parameter; the default is the old text. Providers report the version of their runtime.

## 10. Known limits

- The model is nearly deterministic, so repeats and A/A say little about noise in quality.
- With 40 cases the intervals of the quality rules are about 0.13 to 0.15 wide on each side when a prompt really changes answers. Smaller losses stay inconclusive.
- The metrics compare words. A prompt can be tuned to them, and a loss that they do not see passes.
- P95 of 40 questions rests on a few long answers of one evening on one laptop.
- The hash chain does not show that the newest decisions were removed, nor a history that the owner of the database wrote anew.

## 11. NOT RUN and not verified

- An independent audit.
- The gate with a metered provider, with the judge on, with another corpus, or on a runner of its own; the example pipeline has never run.
- Two checks at the same time on one computer.
- Why q15 fails with the reworded prompt.
- Released files against the tag `phase-5-complete`: it did not exist; they are compared with `e73291e`.

## 12. Corrections and disclosures

- Phase 6 began before Phase 5 was merged and tagged, at the owner's word ([PROGRESS](../../phase-6/PROGRESS.md)).
- Work stopped for 6 h 43 min because the working drive had less than 10 GB free. The game launcher was allowed to be closed and was left open: it used 135 MB.
- Free memory was often below 4 GB, so one stack ran at a time; the measurement began with 6.1 GB.
- The prompt wanted the measurement last, after these records. It ran before them, because they need its figures; no code of the gate changed after it.
- The baseline run of the integration suite at `e73291e` ran while files were edited and proves nothing.

## 13. Proposed rows for the register

| Row | Target |
|---|---|
| P6-10 with a live model: a pre-registered test with more questions or a prompt that does more harm | owner |
| A case that fails in every repeat can pass | owner |
| A/A test with a source of noise in the answers (temperature above 0, or another runtime) | Phase 7 |
| Intervals too wide for changes below about 0.15: more reviewed questions | Phase 7 |

## 14. Fix-close, 2026-12-28

Work after the independent audit of `1df3e98` (READY WITH LIMITATIONS: one S1, two S2, four S3, five S4; [triage](../../phase-6/audit-triage.md)). Sections 1 to 13 describe the state before it. **The fixes were made and checked by the builder. Nobody has audited them.**

### 14.1 The findings

| Finding | What was done | Commit | Tests | Proof that they notice |
|---|---|---|---|---|
| F1 (S1) the application could rewrite a released version | The application has a database role of its own without the rights to do it; it refuses to run with a powerful one; the triggers always fire; `poe check-registry` compares the registry with a listing | `e38cfa6` | RTM FC1 to FC9 | 16 of 16 changes of the roles, the registry and its check are caught ([outputs](outputs/kill-fix-close.txt)). `test_before_the_fix_a_version_and_its_hash_could_be_rewritten` makes the attack on the old state |
| F2 (S2) the hash of a saved run covered only its answers | Format 2 covers the whole run; releases, dataset, evaluators and evidence kind are verified before a decision; an unknown file counts as a fixture | `77b1975` | RTM FC10 to FC16 | 17 changes: 16 caught, one changes nothing. The attack of the audit gave exit code 0 on `5d9f2d9` and gives 11 now |
| F3 (S2) the document check missed most false statements | Sentences made from the sources, known forms, tables ([PLAN](../../phase-6/PLAN.md), P6-D38) | `2ca3e14` | RTM FC25 | 82 of 82 false statements are noticed, 14 of 82 without the new part |
| F5 (S3) M21, M23, M24, M28, M31 | A test for each; stricter code for the first three | `77b1975` | RTM FC17 to FC21 | each of the five is caught, by the test named in the RTM |
| F6 (S3) wrong commit in the manifest | Entry corrected; every entry is compared with what its file says | `2ca3e14` | RTM FC26 | in the list of false statements |
| F7 (S3) PROJECT_STATUS out of date | Corrected and checked | `2ca3e14` | RTM FC27 | in the list of false statements |
| F8 (S3, S4) not itemised in the fix prompt | Register row `P6-F8`; the text of these findings is not in the repository | | FC28, open | |

### 14.2 The owner's decisions, 2026-12-28

| Id | Decision | State |
|---|---|---|
| O1 | P6-10: "Run a second test" | pre-registered in [version 2](../../phase-6/PREREGISTRATION-v2.md) and run once: inconclusive, exit code 12; expected was a regression ([results-v2.md](results-v2.md)) |
| O2 | A question that fails in every repeat of the candidate and never in the baseline must block | built: reason `question_always_fails`, exit code 10 |
| O3 | Quality tolerance 0.10 instead of 0.15, as a new pre-registration; the old policy and results keep 0.15 | built: [sample-rag-2.json](../../../release/policies/sample-rag-2.json) is the default |
| O4 | P6-D1 to P6-D25, ADR-0022 and the other values are accepted | recorded in the ADR |

### 14.3 Gate matrix after the fixes

**When this table was written, no gate was closed.** Only the owner closes one. The present states are in section 15.2.

| Gate | State | Evidence and what is missing | Kind |
|---|---|---|---|
| P6-1 immutable versions | limited | F1 is fixed and tested; no independent confirmation yet. The owner role of the database can still rewrite, which is only found by comparison | stub, fixture |
| P6-2 pairing, metadata | ready | tests; what was in use is recorded and compared | fixture, live-model |
| P6-3 rules, missing data | ready | tests | fixture |
| P6-4 fails closed | ready | tests, proof, kill proofs | fixture, stub |
| P6-5 A/A test | limited | test 1: 0 false fails in 30 trials, upper bound 0.095, with almost no noise in quality; version 2: PASS with the same figures, one trial inconclusive by latency, and again no noise in quality ([results-v2.md](results-v2.md)) | live-model |
| P6-6 repeats | limited | 3 repeats, recorded; they tell little, because the model repeats itself | live-model |
| P6-7 uncertainty | ready | intervals and seed in every decision | live-model |
| P6-8 exit codes | limited | F2 is fixed and tested; no independent confirmation yet | stub |
| P6-9 same decision again | ready | 4 of 4 repeated decisions of test 1, and 4 of 4 of version 2 | live-model, stub |
| P6-10 degraded fails, in-policy passes | not met | both degraded prompts were inconclusive (exit code 12), not a regression. The reworded candidate (pre-registered as benign; it was not harmless (it breaks q15 in every repeat)) passed in test 1 and is a regression under version 2 ([results-v2.md](results-v2.md)) | live-model |
| P6-11 artifacts | ready | decisions of format 2 name what was verified | live-model |
| P6-12 CI says its kind | ready | as before; the example pipeline has never run | stub |
| P6-13 judge | ready | tests with four kinds of record; no judge ran | fixture |
| P6-14 comparison API | ready | API tests, proof | stub |

### 14.4 Tests

| What | Result | Kind |
|---|---|---|
| Unit and contract tests | 4,000 passed, 0 failed, 1 skipped (a test of paths that Windows does not have) | fixture |
| The whole integration suite, seeds 621, 622 and 623 | 621: 1 failed, 261 passed (a fault of the test, corrected); 622 and 623: 262 passed each | stub |
| Each integration test alone | 262 passed, in two parts: 38 at `1caffce` and 224 at `53258e0` | stub |
| Proofs of Phases 2 to 6 with the role of the application | passed | stub |
| Changes put in on purpose | 60 of 61 changes caught; one changes nothing ([outputs](outputs/kill-fix-close.txt)) | fixture, stub |

The [self-review of the fixes](self-review-fix-close.md) has the probes and what they found.

### 14.5 DECISIONS FOR OWNER REVIEW

P6-D26 to P6-D38 with reason, rejected alternative and way back: [PLAN](../../phase-6/PLAN.md), section 9.2. First:

| Id | What was decided | Question for you |
|---|---|---|
| D26, D28 | Two database roles; the application refuses a powerful one | Accept a second password for Compose? An existing volume needs one step |
| D30 | The digest of the registry is kept in Git | Who compares it, and how often? |
| D32 | Every decision needs PostgreSQL; an unknown file is a fixture | Accept: somebody with the password of the application can still insert a made-up run |
| D34 | A/A status `INVALID` beside an invalid decision | Accept |
| D36 | Policy format 2; the command uses version 2 by default | Accept |
| D38 | Three kinds of document check; a free false sentence is still not noticed | Accept |
| PREREGISTRATION-v2 | "Never in the baseline" means both arms of the baseline; at least 1.0 GB of free memory; the words of the second degraded prompt | Accept |

Changed behaviour of audited code (AR-10): [PROGRESS](../../phase-6/PROGRESS.md), section "Behaviour of audited code that changed".

### 14.6 Limits, and what was not verified

- The fixes were not audited independently.
- Whoever has the owner password of the database can rewrite everything there. Nobody runs the comparison on a schedule.
- The password of the application is enough to add a made-up run or release. It cannot change an old one.
- The document check knows its forms and quotations only.
- Not run: a gate with a paid provider, a gate with the judge on, two gate checks at once, the example pipeline.
- The judge is ADVISORY; 160 labels are made by an AI; q21 to q40 are drafted by an AI and reviewed by nobody.
- **Deviation:** stages B, C, D and E share one push. The whole suites ran on the combined tree.
- **Disclosure:** while the builder looked up the auditor's list of false statements in its own session record, other text of the audit report was shown to it. It was not used; `P6-F8` waits for the owner.

### 14.7 The second live measurements

[results-v2.md](results-v2.md), commit `bb56f99`, all runs valid, none repeated. M1: PASS. M2: inconclusive, exit code 12, expected 10. M3: regression, exit code 10, expected 0. M4: the same bytes. **P6-10 is not met.** The second degraded prompt did not lower groundedness: +0.035 (-0.090 to 0.160). Nothing was changed after the result.

Registry digest `7b70b810ef63cdab4fe9178e607531ef3b6af0e8774c39423067c9276c6fd6f8` (P6-D30), of the registry of these runs.

Questions for you: does P6-10 stay not met, and should one question that always fails block a candidate (O2)? The reworded prompt was pre-registered as benign; it was not harmless (it breaks q15 in every repeat). Both are answered in section 15.

New register rows: `P6-F8` and `P6-R1` to `P6-R8` in [PHASE_GATES](../../PHASE_GATES.md), section 6.

## 15. Owner decisions of 2026-12-28 (second card)

These are the owner's decisions, recorded by the builder in the owner's words. The builder closed no gate.

### 15.1 The decisions, verbatim

- **D-A** GATES CLOSED BY THE OWNER: P6-2, P6-3, P6-4, P6-7, P6-9, P6-11, P6-12, P6-13, P6-14 are CLOSED. P6-5 and P6-6 are CLOSED AS LIMITED (the model hardly varies, so the A/A test and the repeats say little about quality). P6-1 and P6-8 stay OPEN until the independent re-check of the F1 and F2 fixes has been reported and triaged. P6-10 stays OPEN ("not met"): no live run has shown the gate catching a worse prompt (test 1
  inconclusive, exit 12; test 2
  inconclusive, exit 12, groundedness did not fall: mean change +0.035, 95% interval -0.090 to 0.160) or passing a harmless one (the reworded prompt, pre-registered as benign, was in fact NOT harmless: it broke question q15 in all 3 repeats and was blocked by the always-failing-question rule, exit 10).
- **D-B** INDEPENDENT RE-CHECK: the owner asked for a short independent re-check of the F1 and F2 fixes before P6-1 and P6-8 can be decided; it is running in a separate session; its result is not known when you write.
- **D-C** P6-10 NEXT STEP: a new test in Phase 7 (the failure-injection benchmark): retrieval-level degradation (wrong or empty retrieved context) and a truly harmless candidate, both pre-registered there, run there. No further live degradation test is run in Phase 6.
- **D-D** The always-failing-question rule (owner decision O2 of the earlier card) is KEPT.
- **D-E** The delegated decisions P6-D1 to P6-D25 and ADR-0022 were accepted earlier today by the owner; P6-D26 to P6-D38 (docs/phase-6/PLAN.md section 9.2) stay "owner review pending": do NOT mark them accepted.
- **D-F** The owner has not yet supplied the audit's remaining S3 and S4 findings (F8).
- **D-G** The independent audit and re-check are the only independent checks; the fix-close was the builder's own review.

The words are unchanged; two line breaks were added in D-A. "You" in D-B is the builder, and "today" in D-E is 2026-12-28.

### 15.2 Gate matrix, the owner's states

This matrix replaces those of sections 4 and 14.3, which show what the builder reported before. The evidence is the one named there.

| Gate | State | What is still needed |
|---|---|---|
| P6-1 immutable versions | **open, pending independent re-check** | the re-check of the F1 fix is reported and triaged |
| P6-2 pairing, metadata | **closed by the owner on 2026-12-28** | nothing |
| P6-3 rules, missing data | **closed by the owner on 2026-12-28** | nothing |
| P6-4 fails closed | **closed by the owner on 2026-12-28** | nothing |
| P6-5 A/A test | **closed as limited** | an A/A test with variance in the answers: `P6-R1` |
| P6-6 repeats | **closed as limited** | the same: `P6-R1` |
| P6-7 uncertainty | **closed by the owner on 2026-12-28** | nothing |
| P6-8 exit codes | **open, pending independent re-check** | the re-check of the F2 fix is reported and triaged |
| P6-9 same decision again | **closed by the owner on 2026-12-28** | nothing |
| P6-10 degraded fails, in-policy passes | **open, not met** | the new test in Phase 7: `P6-R9` |
| P6-11 artifacts | **closed by the owner on 2026-12-28** | nothing |
| P6-12 CI says its kind | **closed by the owner on 2026-12-28** | nothing |
| P6-13 judge | **closed by the owner on 2026-12-28** | nothing |
| P6-14 comparison API | **closed by the owner on 2026-12-28** | nothing |

### 15.3 What follows

- The reworded prompt was pre-registered as benign; it was not harmless (it breaks q15 in every repeat). So P6-10 has neither half shown with a live model under version 2.
- Checks by somebody other than the builder: the audit of `1df3e98`, and the re-check that is still running. **The fix-close was the builder's own review.** This record starts from `3830bd5` (run 52318598588, green).
- P6-D26 to P6-D38 are still to be reviewed by the owner. `P6-F8` is open.
- New register rows in [PHASE_GATES](../../PHASE_GATES.md), section 6: `P6-R9` (next step for P6-10, Phase 7) and `P6-R10` (the rule of O2 is kept).
- The branch is not merged and `phase-6-complete` is not set; both are the owner's. Phase 6A and Phase 7 have not begun.
- **Limit of the document check.** These states are compared word for word where they are recorded: section 15 and the tables and status lines of PHASE_GATES, PROJECT_STATUS and the RTM. A free sentence elsewhere is still compared with the states before the decisions (`gates` in `facts.json`), because the check and its tests were not to be changed: with the new states the check would reject the true sentence of ADR-0022 that its own decisions close no gate. 36 of 36 altered statements about the decisions were noticed, and the true text passes: [outputs](outputs/doc-check-owner-decisions.txt).

## 16. Addendum, 2027-01-01

- **P6-10 stays open** (owner, O1). In the live tests the gate was safe, because it let no worse candidate through, and underpowered: with 40 questions none was called a regression. The audit of Phases 6A and 7 computed why more questions help only in part: at a true loss of exactly 0.10, which is the tolerance, the gate calls a regression about half the time however many questions are asked; at 0.15 an 80 % chance needs about 80 to 120 questions, at 0.20 about 40 to 80. More repeats hardly help, because the spread lies between questions. Those figures are the audit's, from a simulation, and were not computed again here.
- **The limit of the document check named in section 15.3 is removed:** free sentences are now compared with the owner's states (P6-D40). What the check still misses: [mutation-results.md](../fix-close-audit-2027-01/mutation-results.md).
- No gate changed its state, nothing was measured with a model, and no policy, threshold or result changed.

## 17. Addendum, 2027-01-02

- **The owner accepted P6-D39 to P6-D42**, the last one with the narrow exception of the secret scan for two public hashes. P6-D26 to P6-D38 are not decided by this.
- No gate of Phase 6 changed its state: P6-1, P6-8 and P6-10 stay open.
- Documents and the facts source only; nothing was measured.
