# DriftWatch: Phase 5 Completion Report

- **Format:** roadmap section 5; evidence fields of PHASE_GATES section 1.1. **Date (UTC):** 2026-12-27.
- **Branch:** `phase-5/implementation`, from `8f6a9e5` (`main`, tag `phase-4-complete`). Not merged, not tagged.
- **Machines:** `home` (Windows 11 Home, about 15 GB RAM, 4 GB GPU; [PROGRESS](../../phase-5/PROGRESS.md)) and `ci`. **Kinds:** `stub`, `fixture` and `live-model`, named per item.
- **Author:** Claude (AI), which wrote the code **and the labels**. **This is not an independent validation.**
- **Gates:** none is closed. Closing them is the owner's decision.

## 1. Verdict

**Built, awaiting an independent audit and the owner's closeout, with one requirement open:** the roadmap (Phase 5, D, items 4 and 5; acceptance gate, item 2) and ADR-0006 ask for claims labelled by a **person**. The owner handed the labelling to the builder, so the 160 labels are made by an AI. The judge is therefore **ADVISORY** whatever its figures are, and "human-validated groundedness" has not been reached.

## 2. What was built

- **Error registry v2 and contract 1.1**, the owner's first task: names for the four failures of the query API; estimated token counts and a billed cost. Released files are unchanged.
- **Evaluation engine** (`packages/evaluations`): versioned, hashed datasets; five deterministic evaluators, each above its bar; claims with their evidence; failures stay in the denominators.
- **Optional local judge**, chosen among four installed models, frozen, and measured once on held-out claims.
- **`driftwatch health` and `driftwatch eval run`** with fixed exit codes; results in PostgreSQL and two read-only endpoints.
- **The rows of the register** for this phase, redaction of attributes among them.
- **Tools:** the labelling kit, the held-out guard, `poe proof-evaluation` and `-live`.

No Python dependency, image or model was added. Two images have a newer digest (redis, python).

## 3. Stages

| Stage | Commits | CI run | Result |
|---|---|---|---|
| A Plan | `29ca025` | 52061121523 | green |
| B Contract 1.1, registry v2 | `dfe1b53` | 52063938027 | green |
| C Register rows | `2e2f2c3`, `c0a0c66`, `7b87019`, `df5a0cf` | 52068710109 | green |
| D Chunking freeze | `e7183db` | 52070342128 | green |
| E Core | `63be7fc`, `6566ee5` | 52073911825, then 52075563856 | **red**: an integration test trusted a stale readiness answer; then green |
| F Labelling kit | `d4acaf3`, `b5b4921` | 52078188034, 52079683567 | green |
| G Labels, judge | `6f676b7`, `1f3c417`, `69c23c8`, `6e33e4e`, `1bba7a5` | 52084494069, 52111404531 | green |
| H Proof | `f7ece86`, `0fbe7c0` | 52114925832, 52117127739 | green |
| I, J Self-review, records | `c5da097` | 52119694411 | green |
| K Final check | `64bfc92`, `d4ed74f`, and the commit of this line | 52121854558, 52123779992; the last one is in the owner's final report | green |

## 4. Gate matrix

"Supported" means that evidence exists. **No gate is closed.** The tests of each gate are in the [RTM](../../phase-5/RTM.md); files with their hashes in the [manifest](MANIFEST.md).

| Gate | State | Evidence | Kind |
|---|---|---|---|
| P5-1 dataset versioned, hashed, split | supported | `datasets/rag/dataset.json`; proof, held-out guard | fixture |
| P5-2 reproducible | supported for the stub; **limited for a real model** | two runs with the same two hashes. Live, over three repeats: 2 of 15 cases did not always give the same figure, in each of three evaluators; temperature 0 does not guarantee the same output on a GPU | stub, live-model |
| P5-3 independent evaluators, bars | supported | [evaluation.md](../../phase-5/evaluation.md), [bars](../../phase-5/EVALUATOR-BARS.md). The bars hold on constructed cases | fixture |
| P5-4 claim-level groundedness | supported | tests, evaluation.md | fixture |
| P5-5 repeats | supported | proof, stub and live: 3 repeats | stub, live-model |
| P5-6 minimum pre-registered | supported | commit order: criterion `29ca025`, labels `1f3c417`, freeze `6e33e4e`, result `1bba7a5` | live-model |
| P5-7 judge report | supported **for AI labels** | [results.md](results.md) | live-model |
| P5-8 advisory flag | supported | proof: flag in every judge result, the summary, the API and the output | stub, live-model |
| P5-9 judge unavailable | supported | proof: same deterministic results with the judge on, off and missing | stub |
| P5-10 single annotator stated | supported; **the annotator is an AI** | results.md section 4 | fixture |
| P5-11 judge output validated | supported | proof: 15 injected failures, each counted | stub |
| P5-12 CLI | supported | CLI tests, proof | stub |
| P5-13 guide before labels | supported | guide `d4acaf3`, labels `1f3c417` | fixture |

**Open next to the gates:** RTM rows RD4, RD5, RG2 and G7: labels by a person.

## 5. The judge

`qwen2.5:7b`, prompt 1, 98 labelled held-out claims of 25 questions, 3 passes: accuracy 95 of 98 (0.969, lower bound 0.914), specificity 47 of 49 (0.959, 0.863), recall 48 of 49 (0.980, 0.893); no failed call in 300. The minimums are 0.80/0.70, 0.80/0.65 and 0.70. Four categories exactly right: 73 of 98. **These are figures of agreement with an AI's labels.** Both dangerous mistakes were claims with an added negation. Details and limits: [results.md](results.md).

## 6. Tests

| What | Result | Kind |
|---|---|---|
| `poe check`: format, lint, types for two systems, 13 document checks, unit and contract tests | 3,304 passed, 0 failed, 0 skipped | fixture |
| The same tests in three random orders (at `f7ece86`) | 3,298 passed each time | fixture |
| 127 integration tests, each alone in its own process | 127 passed, 0 failed, 0 skipped (at `0fbe7c0`) | stub |
| The 127 together in other orders | at first **2 failed** (seed 7, `c5da097`) and **1 failed** (seed 8, `64bfc92`), through the tests themselves (self-review SR-8). After the fixes 127 passed: seed 7 at `64bfc92`, seed 8 and each file reversed at `d4ed74f` | stub |
| `poe proof-evaluation` (`f7ece86`) | 14 scenarios, all checks passed, 75 s | stub |
| `poe proof-evaluation-live` (`f7ece86`) | passed, 448 s | live-model |
| Proofs of Phases 3 and 4 again | passed, stub and live | stub, live-model |
| Kill proofs of the phase | every fault caught; files `outputs/kill-*.txt` | fixture |

## 7. Privacy

Evaluation stores no text at all: ids, counts, verdicts and a SHA-256 of each claim, also for a project on the capture allowlist. Tests search marker words in six channels; the proof searches the texts of the dataset and the corpus in four, stub and live. Attributes are redacted on intake now. **Not covered:** the claims of the labelling kit are committed text by a small model about public documentation (D22).

## 8. DECISIONS FOR OWNER REVIEW

All 24 delegated decisions, each with the rejected alternative and the cost of reversal, are in [PLAN section 3](../../phase-5/PLAN.md) and [ADR-0021](../../ADR/0021-phase-5-decisions.md), which is **Proposed**. The ones that deserve your attention first:

| Id | Decision | Question for you |
|---|---|---|
| D24 | Labels by an AI; the judge can never be TRUSTED on them | Will a person label? 160 claims are about 4 hours. The recorded verdicts can then be compared without a new run |
| JUDGE-VALIDATION section 5 | Minimums 0.80, 0.80 and 0.70, with lower bounds | Accept them, or set others for the next validation |
| EVALUATOR-BARS | A bar for each deterministic evaluator | Accept |
| D3, D4 | Fields of contract 1.1 | Final once you tag the phase |
| D21 | Attributes are redacted before they are stored | Accept: it changes audited behaviour |
| D11 | 20 harder questions, drafted by an AI, marked `draft` | Review them |
| D16, D17 | Two endpoints and the exit codes | Later phases build on them |
| not in the plan | No tuning of the judge's prompt, although 5 versions were allowed | results.md section 1 |

## 9. Register rows of Phase 5

Assignments E1 to E24 are in PLAN section 6. **Done:** E1 to E8, E10 to E15, E21 to E24. **Accepted:** E9 (Grafana short links), E16 (`all-minilm`). **Watched:** E17, the status 503 did not come back in any run of this phase. **Deferred:** E18 (vulnerability scan) and E19 (days, several processes) to Phase 11A, E20 (Grafana in a browser) to Phase 10A.

**Behaviour of audited code that changed:** events of version 1.1 are accepted; error answers of the query API have a list `errors` beside `error`; a cost can be `measured` and a token count `estimated`; string attributes are redacted on intake; redaction knows more shapes. Limits, defaults, retry rules and the codes of registry v1 are the same.

## 10. Known limits

- **One annotator, an AI**, which also wrote the judge's prompt and the code. No agreement between people is known.
- One corpus, in English; most claims are easier than real answers (results.md section 4).
- The lexical evaluators compare words. They never say `contradicted`.
- The judge needs about 5.4 GB for the model and, on this computer, splits it between GPU and memory; 4 s per claim.
- The held-out set is used up. A new prompt or model needs new labelled claims.
- The guard of the held-out set stops mistakes, not a person who edits files.

## 11. NOT RUN and not verified

- An independent audit, and any label by a person.
- Agreement between annotators; other domains, languages and hardware.
- Several evaluation runs at the same time; runs over hours; a laptop that sleeps during a run.
- No resource measurement: no gate of this phase asks for one.
- The live proof and the judge in CI: hosted checks never run a model.

## 12. Corrections of the record

- The message of commit `c0a0c66` names a wrong old digest of the redis image; the right one is in PROGRESS.
- Commit `c9501fb` has a `Co-Authored-By` line that the instructions of this phase forbid. History is not rewritten.
- The local image was older than the last code change in the first attempt at the proof; it was rebuilt before every run that counts.

## 13. New rows in the register

In [PHASE_GATES](../../PHASE_GATES.md) section 6: labels by a person; pgvector 1.0.0; negation as the weak spot of the judge; a verdict that is named twice; the class of a refused connection.

## 14. Addendum of 2026-12-27: independent audit, fixes and owner decisions

Sections 1 to 13 describe the state before the audit. Where this addendum differs, it applies.

### 14.1 Fix of F1: the records of the held-out set

A deleted or altered ledger or raw output, a freeze outside the ledger and an edited validation record are now detected by `poe check-held-out`, in CI and by the commands themselves (P5-D25). The committed ledger and the result of the one held-out run are unchanged, and the new check passes on them. Nothing was run on the held-out set for this. Each protection was taken out once, and a test failed each time ([kill proofs](outputs/kill-held-out-f1.txt)). **It detects, it does not prevent:** a rewritten Git history, a run on a copy outside the repository and a direct call of the judge are not seen.

### 14.2 Fix of F2: the check of the documents

`poe check-docs` now compares the documents with one source, [facts.json](facts.json). Its first part is computed from the raw output, the labels and the origins of the claims, and computed again in every check; its second part holds observed test counts, CI runs and the owner's gate decisions, each with its source. RTM row AR-8 now says what is covered and what is not. All 25 altered statements of the mutation test are noticed, the ten of the audit among them ([kill proofs](outputs/kill-document-check-f2.txt)).

**The first run over all documents found no wrong judge figure, test count or CI run id.** It found, and this commit corrects: the four requirements RD4, RD5, RG2 and G7 stood as `built` in the RTM although their labels are open; PROJECT_STATUS described every gate as undecided, which the owner's decisions made out of date; PHASE_GATES had no table of those decisions; and the red run 51778237690 in PROJECT_STATUS stood beside the commit of another run.

### 14.3 Corrections of the records

- **Shared passages (F4), a limit that section 10 does not name.** No question and no claim is in both the development and the held-out set, but 25 passages are, and 72 of 100 held-out items show at least one of them.
- **Mechanical items (F21), another one.** In 96 of 96 mechanically made items the label (`supported` or not) follows from how the claim was made. For these the figures show whether the judge recognises the construction.
- **Order of the integration tests (F11), correction to section 6.** The tests do not pass in every order. At `40df43c` the audit saw 127 passed in default order; 126 passed and 1 failed with seed 101, because one test depends on what ran before it (no event was lost); 127 passed with seeds 102 and 103. It is not fixed, and it is in the register.
- **RTM (F8, F16).** Rows G10 and RL6 say that the annotator is an AI. Six rows said `built` although nothing was built: T3 and T12 are accepted, T7 is watched, T16 and T17 are deferred to Phase 11A, T18 to Phase 10A. AR-11 is open. T14 cites the README run of the auditor.
- **Labelling guide (F3).** It says who wrote `labels-ai.csv` and tells a person not to open it. No label, item or id changed.
- **PROJECT_STATUS (F9, F17):** attributes are redacted before they are stored, with the gap of F7; the state of Phase 5 has a date.
- **The owner's words about the labels (F18),** 2026-12-27, 20:48 IST (UTC+05:30): "i will label anything later , currently everything has to be ai made i will make chages once the whoe project is made".

### 14.4 New rows in the register

[PHASE_GATES](../../PHASE_GATES.md) section 6 has eleven more rows. For Phase 6: F5, F6, F7, F10, F11, F13, F14. For Phase 7: F12, F15. For Phase 11A: F19. The row `P5-HL` is the labelling by the owner. F20 keeps its two earlier rows, and the five rows of section 13 are unchanged.

### 14.5 Result of the audit

An independent session audited a fresh clone of `40df43c`, read-only, with the verdict **READY WITH LIMITATIONS**: S1 0, S2 2, S3 9, S4 10. It computed the judge figures again (95 of 98, lower bound 0.914) and found no privacy leak, no cross-project read, no lost event and no contract break. The two S2 findings are fixed (14.1, 14.2), the others corrected in the records (14.3), registered (14.4) or disclosed. Every finding, and what the audit could not verify: [audit-triage.md](audit-triage.md). **The fixes were not audited again.**

### 14.6 Decisions of the owner, 2026-12-27

| Id | Decision |
|---|---|
| O1 | The minimums of the judge and the pass marks of the evaluators are accepted as set |
| O2 | Redaction of text attributes before storage (D21) is accepted. The gap F7 is registered for Phase 6 and not fixed now |
| O3 | The 20 harder questions q21 to q40 stay AI-drafted drafts |
| O4 | ADR-0021 and D1 to D24 are accepted, the labels made by an AI among them |
| O5 | P5-1, P5-3 to P5-6, P5-8, P5-9 and P5-11 to P5-13 are closed. P5-2 is closed as limited: it holds for the simulated model; with real models 2 of 15 cases varied in three evaluators. P5-7 and P5-10 stay open because the annotator is an AI. RD4, RD5, RG2 and G7 stay open until a person has labelled |
| O6 | The owner labels the 160 claims later. Verbatim, 2026-12-27, 20:48 IST (UTC+05:30): "i will label anything later , currently everything has to be ai made i will make chages once the whoe project is made". Register row `P5-HL` |
| O7 | The commits `c9501fb` and `c0a0c66` stay as they are; no history is rewritten. Registered for Phase 11A |

**The judge stays ADVISORY.** The statements of sections 1, 4 and 8 that no gate is decided and that ADR-0021 waits for the owner describe the state before these decisions.

| Decision | Review |
|---|---|
| D1 registry v2 | owner-reviewed 2026-12-27 |
| D2 answers of the query API | owner-reviewed 2026-12-27 |
| D3 contract 1.1, token counts | owner-reviewed 2026-12-27 |
| D4 contract 1.1, billed cost | owner-reviewed 2026-12-27 |
| D5 accepted versions | owner-reviewed 2026-12-27 |
| D6 proof that released files are unchanged | owner-reviewed 2026-12-27 |
| D7 chunking | owner-reviewed 2026-12-27 |
| D8 dataset format | owner-reviewed 2026-12-27 |
| D9 categories | owner-reviewed 2026-12-27 |
| D10 size and split | owner-reviewed 2026-12-27 |
| D11 harder questions | owner-reviewed 2026-12-27 |
| D12 groundedness | owner-reviewed 2026-12-27 |
| D13 result contract | owner-reviewed 2026-12-27 |
| D14 text in results | owner-reviewed 2026-12-27 |
| D15 where results go | owner-reviewed 2026-12-27 |
| D16 read API | owner-reviewed 2026-12-27 |
| D17 CLI | owner-reviewed 2026-12-27 |
| D18 judge | owner-reviewed 2026-12-27 |
| D19 held-out guard | owner-reviewed 2026-12-27 |
| D20 label storage | owner-reviewed 2026-12-27 |
| D21 attributes (F3) | owner-reviewed 2026-12-27 |
| D22 claims in Git | owner-reviewed 2026-12-27 |
| D23 intervals | owner-reviewed 2026-12-27 |
| D24 labels by an AI | owner-reviewed 2026-12-27 |
| P5-D25 guard of the held-out records after the audit | **pending owner review** |

### 14.7 Behaviour that the fixes changed

- `driftwatch eval run` stops with exit code 4 if the validation record of the judge does not agree with the raw output, also when no judge is used. With the committed files nothing changes. This touches the closed gates P5-8, P5-9 and P5-12 only when a record was altered.
- The commands that freeze, tune or measure the judge refuse to start if the held-out records differ from their Git history, and a freeze after the held-out run needs a reason. This makes P5-6 stricter.
- `poe check` has one more step, `check-held-out`. It needs the whole Git history.
- `poe check-docs` compares more. No service, API, database or contract changed.

### 14.8 Commits and CI runs after the audit

| Item | Commit | CI run | Result |
|---|---|---|---|
| F1 | `2fba44c` | 52137667983 | green |
| F2 | `a915b7b` | 52139748364 | green |
| Record corrections | `0ef2445` | 52141816902 | green |
| Register | `cb58177` | 52143940725 | green |
| Status and this report | the commit of this line, the head of the branch | in the final report to the owner | |

After these commits the whole state is checked once more in a fresh clone; the result is in the final report to the owner.
