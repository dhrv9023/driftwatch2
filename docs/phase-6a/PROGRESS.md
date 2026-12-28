# Phase 6A progress

## How to resume

Work only on branch `phase-6a/implementation`. Read this file, [PLAN.md](PLAN.md), [RTM.md](RTM.md), [PREREGISTRATION.md](PREREGISTRATION.md) (never edit it) and [ADR-0023](../ADR/0023-phase-6a-decisions.md). Check that the last pushed commit has green CI, then continue with "Next action". Never push `main`, merge, tag or open a pull request. Never run the judge, load `qwen2.5:7b` or change a file of Phase 6 that is under audit.

- **After an interruption:** `git status` first. Remove only containers and volumes whose names begin with `dwtest`.

## State

| Item | Value |
|---|---|
| Base commit | `2f28df1`, the end of `phase-6/implementation` |
| Delegated decisions so far | A6-D1 to A6-D28 (PLAN section 3), owner review pending |
| Next action | Stage B |

## Base decision

Phase 6 is not merged and `phase-6-complete` does not exist, so this branch starts from the head of `phase-6/implementation`. This deviates from the usual rule; the owner authorised it on 2026-12-28. Checked on that day: CI of `2f28df1` is green (run 52336517173), `phase-5-complete` exists on origin, and PROJECT_STATUS holds the owner's decisions on the gates of Phase 6. Merge order: Phase 6, then this branch.

## Stages

| Stage | Result | Commit | CI |
|---|---|---|---|
| 0 Recon | done, see below | with stage A | with stage A |
| A Plan and pre-registration | done | this commit and the next | pending |

## Stage 0

- **Versions:** git 2.56.1, uv 0.13.17, Python 3.14.11, Docker 29.10.2, Compose 5.8.1, Ollama 0.40.26. Models present: `all-minilm`, `nomic-embed-text:v1.5`, `qwen2.5:1.5b`, `phi4-mini`, `granite4:3b`, `qwen2.5:3b`, `qwen2.5:7b`; none loaded.
- **Resources:** 3.7 GB of memory free at the start, 4.7 GB later, 15 GB of disk, mains power. The suites ran one group at a time.
- **Read, at `2f28df1`:** CLAUDE.md; ROADMAP; PHASE_GATES (Phase 6A, sections 1 and 6); ARCHITECTURE; PRODUCT_REQUIREMENTS; RISK_REGISTER; the ADRs that name detectors, alerts, capture, the judge or the machine; the plans, matrices and records of Phases 2 to 6 as far as they touch this phase; CONTRIBUTING; Compose files, tasks, CI workflow and test helpers; the code of storage, query API, roles, evaluators and judge record.
- **Baseline counts at `2f28df1`:** the first run of the integration suite and the proofs is not valid: the application image on this laptop was older than the base (the suites do not build it). It was built from the base and the groups ran again; the counts follow with stage B.
