# Phase 7 progress

Working notes, enough to resume from. **Nothing here closes a gate: only the owner does.**

- **Branch:** `phase-7/implementation`, made on 2027-01-01 from `origin/phase-6a/implementation` at `2fc2016`.
- **Base decision:** Phases 6 and 6A are not merged and the tags `phase-6-complete` and `phase-6a-complete` do not exist. The branch therefore starts from the head of Phase 6A. This deviates from the rule that a dependency is merged and tagged first; the owner authorised it on 2026-12-31. **Merge order: Phase 6, then Phase 6A, then Phase 7.**
- **How to resume:** read this file, then `git log` of the branch, then the first stage below that is not done.

## First check

| Check | Result |
|---|---|
| CI on the base head `2fc2016` | run 53033096738, success |
| Tag `phase-5-complete` on origin | present |
| Phase 6, as the owner decided on 2026-12-28 | P6-2, 3, 4, 7, 9, 11, 12, 13, 14 closed; P6-5 and P6-6 closed as limited; P6-1 and P6-8 open until the re-check is reported; P6-10 open, its next step is in this phase |
| Another session on this computer | it finished Phase 6A and reported no container, volume or model left; Phase 7 started after that |

**Live results of Phase 6A that exist:** I1 (Compose profile, PASS), I2 (quiet on real traffic, second attempt, no alert) and I3 (staleness, PASS), in [results.md](../evidence/phase-6a/results.md). The first attempt of I2 is invalid. **What does not exist:** any live run in which a detector of Phase 6A caught a fault, and an independent audit of Phase 6A.

## Stages

| Stage | Status | Commit | CI |
|---|---|---|---|
| 0 Recon, A Documents | done | `928efc8`, `f563443` | 53044349685 green |
| B Housekeeping, C Schema, D Runner, E Scenarios | done | `916130a` to `755c787` | 53052308698 red (type check), 53056622916 green |
| F Calibration and freeze | done | `1c16d46`, `8339f6e`, `755903f` | 53064676570 cancelled by the next push, 53065079561 green |
| G Held-out | done | `a626bc5`, `bd6f1f1`, `4ff1ed9`, `64ffaf5`, `35ec1e9` | 53077358460 red (secret scan), 53079832831 green |
| H Integration proof, I Self-review, J Completion | done, except what only the live runs can fill in | `f95c327`, `97296b2` | 53095981082 green |
| K Live | done: calibration, freeze, held-out session, five candidates, the same run reported twice | `406ea8e`, `697d33f`, `bd8fbce` | 53110674352 green for the freeze |
| Last check in a fresh clone | done at `bd8fbce`, everything passed ([final-check.txt](../evidence/phase-7/outputs/final-check.txt)) | this commit | the last run of the branch |
| Phase 7 | **finished; waiting for the owner** | | |

**Order of files for resuming:** `scripts/benchmark_files.py` compares the scenario files with the pre-registration; `scripts/benchmark_freeze.py` freezes; `poe benchmark-fixture`, `poe benchmark-synthetic` run; `scripts/benchmark_live.py` runs the live part; `scripts/phase7_facts.py --write` makes every table and new rows of the manifest.

## Decisions while building

- P5-F15 (row K4) is deferred to Phase 11A, after the merge of Phase 6: the clean repair is in a protected file.
- Tests of Phases 5 and 6 fix the command's list of exit codes and of options with a path. The benchmark therefore has a module of its own for both, with its own tests (P7-D20).
- The live results of the held-out split are stored as `outputs/held-out-live-1`, so that `poe check-benchmark` watches them like the others.

## Before the push of stages B to E

Run on the laptop: unit 3,574 passed and 5 skipped (four guards of links and read-only folders, and one path case, that Windows cannot run; CI on Linux runs them), contract 1,046 passed, integration 320 passed, `poe proof-benchmark` passed, secret scan of the new commits without a finding.

**A defect of the proof, found on its first run and repaired:** `docker compose up --wait` does not wait for the end of the one-off migration when no other service depends on it. The first query found no table. The proof and the live script now run the migration as a command of its own.

**First push of stages B to E, `9273608`, CI run 53052308698: red.** Integration, proofs and secret scan passed on Linux; the type check failed on both systems. `scripts/benchmark_freeze.py` had a branch for Windows that the check for Linux calls unreachable. It had been run before that branch was written, and not again: the builder's mistake. Repaired in the next push, first repair of this problem.

**Mutation check of the harness, before any calibration run:** 74 of 85 mutations caught at first, 85 of 85 mutations after tests were added. No defect of the code was found; the missing tests were.

**Push of stage F, `86dc448`: the secret scan is red, and it contains no secret.** It counted 376 findings in the results, all of them two public values: the SHA-256 of the configurations of `tokens-input` and `tokens-output`, which the rule for API keys takes for a token. The builder's mistake was to start the push without waiting for the result of the scan. Repaired by letting exactly these two values through (P7-D23); any other value in the same place is still found. The history was not rewritten.

**Stage G, the held-out split (times in UTC, from the ledger).** 01:43 synthetic set: 280 of 280 runs valid. 01:59 fixture set: **the command ended after 156 s with a `TypeError` of the harness**, without a result and without any figure shown. Cause: one recorded answer to the prompt `degraded-2` is a failed call, for which Phase 6 stored no duration. It belongs to a held-out question, so the calibration could not meet it. Second weakness: one broken run ended the whole set. Both are repaired, with tests that failed before. The ledger keeps its lines, and `benchmarks/held-out-unfinished.json` explains the run. What follows was decided as P7-D24.

**Push `64ffaf5`, CI run 53077358460: red in the scan of the working tree only**; checks, integration and the scan of the history passed. The scan had read one of the two public hashes cut off after 39 digits, because it reads files in pieces. Second repair of this problem: the beginning of the two hashes is let through. Since then both scans of CI are run in a clone without `.venv` before every push.

**The repeat of the fixture set (03:55 to 04:37 UTC, at `da5aa74`):** 640 of 640 runs valid, exit code 0. Both degraded prompts were missed in all 40 runs, as the pre-registration expected.

**A row of PROJECT_STATUS about P6-10 stays word for word**, because the document check of Phase 6 asks for it.

**Stage K, live (times in UTC).** 06:04 to 08:02 calibration, 08:05 to 11:32 held-out session, 11:39 to 12:01 five release candidates. Before each part: load at most 4 %, at least 4.3 GB of memory free, mains power, no container, no model. Every part was valid at the first attempt. Afterwards no model was loaded and no container or volume was left.

**After the audit, 2027-01-01:** a merge commit brought the branch of Phase 6A into this one, and the findings B-1 to B-5 were worked off ([PLAN](PLAN.md) section 16). No run was repeated. Next: the owner reviews the gates and merges Phase 6, then Phase 6A, then Phase 7.

## Stage 0

- **Versions:** Git 2.56.1, uv 0.13.17, Python 3.14.11, Docker 29.10.2, Compose 5.8.1, Ollama 0.40.26.
- **Resources at the start:** 4.2 GB of memory and 16 GB of disk free, mains power, no browser process, no container, no loaded model.
- **Models:** the sample application uses `qwen2.5:1.5b` and `nomic-embed-text:v1.5`. The other chat models installed (`qwen2.5:3b`, `granite4:3b`, `phi4-mini`, `qwen2.5:7b`) are larger. **No weaker chat model is installed**, so the live variant of scenario 3 is not run.
- **Clock probe (recon, not a benchmark result):** the alert store takes `created_at` from `clock_timestamp()` of PostgreSQL. In a throwaway database, functions of the same name in a schema that comes first on the search path of the benchmark's own connections give it a virtual clock. The runner and the store of Phase 6A ran unchanged on it.

### Baseline on the base commit

Run on the laptop in a clone of `2fc2016`, one Docker group at a time.

| Suite | Result |
|---|---|
| Unit and contract | 4,341 passed, 1 skipped (a path case for Windows) |
| Integration | 310 passed |
| `poe proof` (Phase 2) | **first run: 1 failed, 9 errors, 5 passed; second full run: 15 passed** |
| `poe proof-rag`, `proof-observability`, `proof-evaluation`, `proof-release`, `proof-detection` (stub) | passed |
| `poe check-held-out`, `poe check-decisions` | no mistake |

**The failure:** `test_s04_redis_restart_under_load[kill]`. After `kill` and `start` of the Redis container, Redis was not running and the API did not become ready within 60 s. The nine errors are of later tests on the same stack. The same test passed in the integration run, alone, and in the second full run. **The cause is not established**; a race between the two Docker commands with little free memory is a guess. It is an existing test of Phase 2 and was not changed. It is listed as intermittent.

**Memory:** 3.0 to 3.3 GB were free after the baseline, below the floor of 4 GB of the task. Docker groups therefore run one at a time.

Two more readings within ten minutes gave 4.7 and 6.5 GB, so the live probe could run.

### Throughput probe (live-model; recon, not a benchmark result)

Sample stack with `qwen2.5:1.5b`, the 40 questions back to back for four minutes:

| Figure | Value |
|---|---|
| Answered | 337 of 337, 84 a minute |
| Time of a question: 10 %, median, 90 %, longest | 0.44 s, 0.69 s, 0.94 s, 1.80 s |
| Input tokens: 10 %, median, 90 % | 658, 894, 1,145 |
| Output tokens: 10 %, median, 90 % | 24, 41.5, 59 |

At 30 questions a minute a window of 5 minutes has 150 (least count 40) and a sampled quality window of 10 minutes about 225 (least count 60), so live runs can be evaluated. One virtual run of about two hours takes about 10 s.

## Owner decisions, 2027-01-02

Recorded from the owner's prompt "P-CLOSE-RECORDS-6A-7": nine gates closed, P7-2, P7-6 and P7-7 closed as limited, `P7-R7` a known limit, P7-D25 to P7-D29 accepted ([completion report](../evidence/phase-7/completion-report.md), section 17; [what was recorded where](../evidence/close-records-2027-01/SUMMARY.md)). No run, no detector, no pinned file. Next: the owner merges Phase 6, then Phase 6A, then Phase 7.
