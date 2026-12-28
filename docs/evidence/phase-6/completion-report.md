# DriftWatch: Phase 6 Completion Report

- **Format:** roadmap section 5; evidence fields of PHASE_GATES section 1.1. **Date (UTC):** 2026-12-28.
- **Branch:** `phase-6/implementation`, from `e73291e` (end of `phase-5/implementation`; Phase 5 was neither merged nor tagged then). Not merged, not tagged.
- **Machines:** `home` (Windows 11 Home, about 15 GB RAM, 4 GB GPU) and `ci`. **Kinds:** `stub`, `fixture` and `live-model`, named per item.
- **Author:** Claude (AI), which wrote the code, the policy, the three prompts and half of the questions. **This is not an independent validation.**
- **Gates:** none has been decided. That is the owner's part.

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

| Gate | State | Evidence | Kind |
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
