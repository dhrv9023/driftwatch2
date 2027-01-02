# Phase 6A progress

## How to resume

Work only on branch `phase-6a/implementation`. Read this file, [PLAN.md](PLAN.md), [RTM.md](RTM.md), [PREREGISTRATION.md](PREREGISTRATION.md) (never edit it) and [ADR-0023](../ADR/0023-phase-6a-decisions.md). Check that the last pushed commit has green CI, then continue with "Next action". Never push `main`, merge, tag or open a pull request. Never run the judge, load `qwen2.5:7b` or change a file of Phase 6 that is under audit.

- **After an interruption:** `git status` first. Remove only containers and volumes whose names begin with `dwtest`.

## State

| Item | Value |
|---|---|
| Base commit | `2f28df1`, the end of `phase-6/implementation` |
| Delegated decisions so far | A6-D1 to A6-D28 (PLAN section 3), owner review pending |
| Next action | Independent audit in a new session, then the owner. Phase 7 is not part of this branch |

## Base decision

Phase 6 is not merged and `phase-6-complete` does not exist, so this branch starts from the head of `phase-6/implementation`. This deviates from the usual rule; the owner authorised it on 2026-12-28. Checked on that day: CI of `2f28df1` is green (run 52336517173), `phase-5-complete` exists on origin, and PROJECT_STATUS holds the owner's decisions on the gates of Phase 6. Merge order: Phase 6, then this branch.

## Stages

| Stage | Result | Commit | CI |
|---|---|---|---|
| 0 Recon | done, see below | with stage A | with stage A |
| A Plan and pre-registration | done | `0725e66`, `5943b45` | 52355203674 green |
| B Register rows, facts, document check | done: J1, J2 (rule) and J4; J3 is deferred | `8245be6` | 52365791648 green |
| C Schema, store, APIs | done | `dfeafe1`, `cc0ef2d` | 52365791648 green |
| D Detectors, sweep | done; the criterion was met by all four; run once | `e59ed8b`, `fd867a8` | 52365791648 green |
| E Runner, Compose, CI | done | `27ada25` | 52365791648 green |
| F Proof | done: 36 of 36 checks | `dc542f5` | 52365791648 green |
| G, H Self-review, records | done: 80 mutations, probes, three random orders, fresh clone | `c9b9483` | 52392603872 green |
| I Measurements | done: I1, I2 and I3 met their criteria; before that one start that was not a run, one repeated run of I1 and one stopped attempt of I2; then each integration test alone and the suite in the default order | `ec7b719` and the commit of this line | with it |

Order of work: detectors and the sweep came before the schema, because the schema stores what they give. Stages B to F were not pushed one by one but together, after the whole suites had run: a deviation from "push at every stage".

## Stage 0

- **Versions:** git 2.56.1, uv 0.13.17, Python 3.14.11, Docker 29.10.2, Compose 5.8.1, Ollama 0.40.26. Models present: `all-minilm`, `nomic-embed-text:v1.5`, `qwen2.5:1.5b`, `phi4-mini`, `granite4:3b`, `qwen2.5:3b`, `qwen2.5:7b`; none loaded.
- **Resources:** 3.7 GB of memory free at the start, 4.7 GB later, 15 GB of disk, mains power. The suites ran one group at a time.
- **Read, at `2f28df1`:** CLAUDE.md; ROADMAP; PHASE_GATES (Phase 6A, sections 1 and 6); ARCHITECTURE; PRODUCT_REQUIREMENTS; RISK_REGISTER; the ADRs that name detectors, alerts, capture, the judge or the machine; the plans, matrices and records of Phases 2 to 6 as far as they touch this phase; CONTRIBUTING; Compose files, tasks, CI workflow and test helpers; the code of storage, query API, roles, evaluators and judge record.
- **Baseline counts at `2f28df1`:** 3,026 unit tests passed and 1 skipped (a path case that Windows does not have), 976 contract tests, 262 integration tests in 898 s; the proofs of the retrieval, observability, evaluation and release phases passed; the ledger and the decision store have no mistakes.
- **A first run was not valid.** The application image on this laptop was older than the base, and the suites do not build it: 1 failed, 258 errors, four proofs failed. It was built from the base and all of it ran again; the counts above are of the second run. Since then the image is built from the tested tree before every run.
- In the clone of the base the document check found 3 mistakes after the proofs had run there, and none before: a proof writes its recorded output anew.

## Stage I, second start (2026-12-29, evening)

The attempt of the night before is **"not started: start rule unmet"**. It was not a run, and it does not use up the one repeat. The owner has ended the browser processes and asked for the measurements.

- **First check:** head `35cab60`, CI run 52411938678 green; the pre-registration has no commit after `5943b45`; the configurations equal its values (test); runner and Compose service as built.
- **Resources before the start:** 4.5 GB of memory and 16 GB of disk free, mains power, Docker 29.10.2 and Ollama answer, no model loaded, no container.
- **Start rule** (pre-registration section 8, which refers to P4-11 section 4): mains power, no browser, no other container, no loaded model, no Windows Update worker, no keyboard or mouse input for 120 s. The script checks it before every run.

| Run | Command | Files | Invalid when |
|---|---|---|---|
| I1 Compose profile: A A A D M A M D D M A, the first not judged | `python scripts/measure_p6a.py i1` | `outputs/i1/sequence.json`, two CSV files of memory samples for each run | P4-11 section 4: sampler stopped, input, Windows Update worker, mains lost, another model, script failure |
| I2 quiet on real traffic, 30 minutes of baseline and 2 hours of watch | `python scripts/measure_p6a.py i2` | `outputs/i2/run-1.json`: every question with its time, every detection with its window statistics, every alert | pre-registration section 8: sleep or a gap over 120 s, mains lost, Ollama stopped or another model, early end |
| I3 staleness, on the same stack after I2 | the same command | in the same file, every look | the same |

An invalid run is repeated once. Everything else counts as it comes out.

## Owner decisions, 2027-01-02

Recorded from the owner's prompt "P-CLOSE-RECORDS-6A-7": ten gates closed, 6A-4 closed as limited, `6A-R1` a known limit, A6-D29 accepted ([completion report](../evidence/phase-6a/completion-report.md), section 16). Documents, the facts source and its tests only; no detector, threshold or measurement. Next: the owner merges Phase 6, then this branch.
