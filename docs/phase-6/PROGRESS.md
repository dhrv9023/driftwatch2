# Phase 6 progress

## How to resume

Work only on branch `phase-6/implementation`. Read this file, [PLAN.md](PLAN.md), [RTM.md](RTM.md), [PREREGISTRATION.md](PREREGISTRATION.md) (never edit it) and [ADR-0022](../ADR/0022-phase-6-decisions.md). Check that the last pushed commit has green CI, then continue with "Next action". Never push `main`, merge, tag or open a pull request. Never run the judge.

- **After an interruption:** `git status` first. Remove only containers and volumes whose names begin with `dwtest`.

## State

| Item | Value |
|---|---|
| Base commit | `e73291e` (end of `phase-5/implementation`) |
| Delegated decisions so far | P6-D1 to P6-D25 (PLAN section 3), owner review pending |
| Next action | Final check of a fresh clone and green CI, then stop. The owner: audit, decisions on the gates |

**The first check of the prompt was not met, and the owner changed it.** Phase 5 was not merged and not tagged when this phase began. The owner's words, 2026-12-27: "we will merge phase 5 and tag it in moerning , u can sart with phase 6 as soon as the phase 5 session is compelted". So this branch starts from the last commit of Phase 5 and not from `main`, and contract 1.1 and registry v2 are compared with that commit as long as the tag does not exist. The owner also asked to continue at stop conditions by the builder's own decision; each such case is recorded here.

## Stages

| Stage | Result | Commit | CI |
|---|---|---|---|
| 0 Recon | done, see below | with stage A | with stage A |
| A Plan and pre-registration | done | `4e00a36` | run 52148518984 was cancelled by the next push; its content is covered by the run of stage B |
| B Register fixes | done; the whole integration suite passed in three random orders (127 each, `outputs/integration-stage-b.txt`) | `0932f5c`, proof on `16aafcb` | run 52149766803 on `6276f84` and run 52157221609 on `16aafcb`, green |
| C Version registry | done: database tests pass, 8 of 8 kill proofs caught (with stage D's store) | `0304f6c` | with stage D |
| D Decision engine | done with the decision store and `poe check-decisions` | `7a95595`, `69ff9e3` | run 52204102959 on `69ff9e3` was **red**, see below |
| E Command, API, CI step | done | `4eb1e78`, `982a6be`, `7d56e84`, `c22279c` | run 52209006942, green, with the fix below |
| F Integration proof | done: 165 tests in three random orders and each alone, the proofs of Phases 2 to 5 again, privacy search without a hit | `93f11ec`, `d015841` | run 52217308700, green |
| G Self-review | done: 48 of 49 changes caught, one changes nothing | `c22279c`, `93f11ec` | with F |
| I Measurement | done before the reports, because they need its figures: A/A passes, the degraded prompt is inconclusive (expected: regression), the reworded one passes | on `d015841` | |
| H Records | done | the commit of this line | with the next push |

**Red CI on `69ff9e3`:** one of the integration tests, `test_the_migration_created_the_tables`, lists every table and did not know the two new ones. The product was right and the list was old. It was pushed because only the new integration files had been run on the computer, not the whole suite. Since then the whole suite runs from a clean clone before a push.

## Stage 0

- **Tools:** Git 2.56.1, uv 0.13.17, Python 3.14.11, Docker 29.10.2, Compose 5.8.1, Ollama 0.40.26. Installed models include the two of the sample application.
- **Resources at the start:** 5.1 GB of memory and 19 GB on the working drive free, mains power, no container running. The owner's game download was running.
- **Suites at `e73291e`:** 3,364 unit and contract tests passed; 127 integration tests passed. Source and test files of stage B were edited while the integration suite ran, so it is no proof of either state; the whole suite runs again on the finished stage B.
- **Read:** CLAUDE.md, ROADMAP (Phases 6, 7), PHASE_GATES (protocol, Phase 6, register), ADR-0005, 0006, 0016, 0021, the Phase 5 plan, results, audit triage, evaluation.md and facts source, PRODUCT_REQUIREMENTS and RISK_REGISTER rows for this phase, at `e73291e`. Not read in full again: the plans of Phases 2 to 4 and ADR-0001 to 0004, 0007 to 0015, 0017 to 0020; looked up where needed.

## Pause for disk space, 2026-12-27 23:40

Free space on the working drive fell from 19 GB to 8.9 GB, below the limit of 10 GB at which the prompt says to stop. The cause is the owner's game download, which was still writing; Docker keeps its data on another drive and this repository takes 0.17 GB. The owner allowed closing the game launcher only from about 00:35, so it was left running. No new Docker, Ollama or test stage starts until at least 10 GB are free. The integration run that had already begun was left to finish.

Not committed: the first modules of the release package (`packages/evaluations/src/driftwatch_evaluations/release/`), written but neither checked nor tested.

**00:36, 2026-12-28:** still paused. The download had stopped writing and free space stayed at 7.44 GB from 00:11 on. The launcher was not closed: that would free nothing, and memory was sufficient (6.3 GB). No file of the owner was removed to make room. Work goes on when at least 10 GB are free.

**06:23, 2026-12-28:** 13 GB free again, work goes on. The whole integration suite runs in three random orders from a separate clone of `16aafcb`. Free memory was 2.7 to 3.3 GB meanwhile, below the 4 GB for starting more containers, so the database tests of stage C wait for it, and stage D, which needs no container, was written first.

**07:10, 2026-12-28:** with nothing of the builder's running, 3.2 GB were free, because Docker's virtual machine keeps 2.9 GB. The rule for less than 4 GB (start fewer things) was applied: one small test stack at a time. The game launcher used 135 MB, so it was not closed.

## Fix-close, 2026-12-28

Work after the independent audit, by the owner's prompt "P6-FIX-CLOSE". Read [audit-triage.md](audit-triage.md), [PLAN.md](PLAN.md) section 9 and [PREREGISTRATION-v2.md](PREREGISTRATION-v2.md) (never edit it). The rules above still hold: only this branch, no merge, no tag, no gate closed, no judge.

| Item | Value |
|---|---|
| Audited head, start of this work | `1df3e98` |
| `main` | `efc34fa`, green (run 52240222003), tagged `phase-5-complete` |
| Delegated decisions | P6-D26 to P6-D38, owner review pending |
| Next action | fresh clone, green CI, then stop. The owner: review, then the gates |

| Stage | Result | Commit | CI |
|---|---|---|---|
| 0 Recon | first check passed: branch at the audited head, tag there, `main` green. 3,807 unit and contract tests passed. Start: 4.6 GB of memory and 12.9 GB of disk free, mains power, no container, no model loaded | none | |
| A Plan, pre-registration version 2 | done | the commits of this line | with the next push |
| B Two database roles (F1) | done: the application connects as `driftwatch_app`, which owns nothing and can change no version, run or decision; migration 0007; `poe check-registry` | `e38cfa6` | with stage D |
| C Saved runs (F2) | done: format 2, `release_runs`, the run is verified against the registry and the store before a decision | `77b1975` | with stage D |
| D Five mutants, O2, O3 | done: each of the five changes is noticed by a test; the rule for questions that always fail; policy version 2 is the default | `77b1975` | with the next push |
| E Documents (F3, F6, F7, F8) | done: 82 of 82 false statements in 12 categories are noticed (without the new part of the check 14 of 82); manifest and status corrected | `43395a0` | run 52266588771 green, stages B to E |
| F Hostile and repeated tests | done: three random orders, 60 of 61 changes caught and one that changes nothing, 19 probes. Each of the 262 integration tests also ran alone, without a failure | `26bd21d`; the single tests: the commit of this line | run 52285932426 green |
| G Records | done | `26bd21d` | run 52285932426 green |
| H Measurement | done, all runs valid: A/A test passed; degraded prompt: exit code 12, expected 10; reworded prompt: exit code 10, expected 0; decided again: the same bytes. P6-10 is not met ([results](../evidence/phase-6/results-v2.md)) | measured at `bb56f99` | run 52294872862 green |

**16:18 (IST), 2026-12-28:** less than 1 GB of memory was free, because the laptop is in use. The builder stopped its own test run and removed its containers. No program of the owner was touched. At 16:44 there was enough memory again, and the work went on.

**Deviation:** stages B, C and D were developed one after the other but share one push, because they change the same functions and the same tests. The whole suites ran on the combined tree and not after each stage.

**The attack of the audit was made again first.** On `5d9f2d9`, `test_a_made_up_run_that_calls_itself_live_cannot_pass` fails: the made-up run ends with exit code 0. `test_before_the_fix_a_version_and_its_hash_could_be_rewritten` shows on migration 0006, with the old role, that a version and its hash could be written anew.

### Behaviour of audited code that changed (AR-10)

- API, worker, example service, sample pipeline and command connect as `driftwatch_app`. A role with too much power is refused at each new connection. That looks like a database that is not there: the ingest API still accepts events, the worker waits, queries answer 503.
- Compose needs one more password, `DRIFTWATCH_DATABASE_OWNER_PASSWORD`; `DRIFTWATCH_DATABASE_PASSWORD` now belongs to the application. The way from an old volume is in [release-gate.md](release-gate.md).
- Every decision needs PostgreSQL, also with `--saved-run` and without `--store`.
- The run is stored before the decision. A run that could not be stored cannot be used for a live decision later.
- A saved run that the store does not know counts as imported, and its evidence kind is `fixture`.
- New saved runs, decisions and policies have format 2. Formats 1 stay readable; the decisions of test 1 are still reproduced byte for byte.
- `--policy` may be left out; the default is `release/policies/sample-rag-2.json`.
- A question that fails in every repeat of the candidate and never in the baseline blocks (O2).
- The A/A status is `INVALID` beside an invalid decision and `NOT_RUN` without data; before, both could say `PASS`.
- `scripts/measure_fsync.py --output` no longer replaces a file that is not its own.

## Owner decisions, 2026-12-28 (second card)

Recorded from the owner's prompt "P6-CLOSE-RECORDS"; documents and the facts source only, no code, test, model or container. The owner's words and the present gate states: [completion report](../evidence/phase-6/completion-report.md), section 15. Next: the independent re-check of the fixes of F1 and F2 (a separate session), then the owner decides P6-1 and P6-8. The builder starts nothing more.
