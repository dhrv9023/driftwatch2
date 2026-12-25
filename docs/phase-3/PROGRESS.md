# Phase 3 progress

## How to resume

Work only on branch `phase-3/implementation`. Read this file, [PLAN.md](PLAN.md) and [ADR-0019](../ADR/0019-phase-3-decisions.md). Check that the last pushed commit has green CI, then continue with "Next action". Never push `main`, tag, merge or open a pull request. Before Docker or model work, check that no other project is using ports 5432, 6379 or 8000, or holds a model in Ollama.

## State

| Item | Value |
|---|---|
| Stage | H (measurement block) done; all stages done |
| Base commit | `54c7cdf` (`main`) |
| Delegated decisions so far | D1 to D23 (PLAN section 2) |
| Next action | none for the builder. The owner: independent audit, decisions of section 10 of the completion report, gates, merge |

## Stages

| Stage | Status | Commit | CI run |
|---|---|---|---|
| 0 Recon | done | `6356dfb` | 51799377553, green (all five jobs) |
| A Plan | done | `1366fc4` | see the next stage's entry |
| B Foundations | done: settings, redaction, providers (stub, Ollama), Collector and Jaeger profile, capture allowlist through Compose (F7) | `1cca512` | 51800902574, **red**: two timing-dependent tests, see below |
| C Core | done: corpus, chunking, index, sample application, spans, events, API redaction, content retention, sample service in Compose; 9 kill proofs | `ad0cdb9` | 51802776576, green (all five jobs) |
| D Backlog | done: rows 3 to 7, 9 to 12, 14, 15; two Phase 2 defects found and fixed ([backlog.md](../evidence/phase-3/backlog.md)) | `8aa2a92` | 51805659888, green (all five jobs) |
| E Integration proof | done: stub and live proof pass; the live run found that the sample app did not answer `/livez` while a real model built the index, fixed in `1280c77` | `6562424`, `1280c77`, `9b72bea` | 51809802490, green (all five jobs) |
| F Model choice | done, confirmed by the timed filters in Stage H: chat `qwen2.5:1.5b`, embedding `nomic-embed-text:v1.5` ([model-selection.md](../evidence/phase-3/model-selection.md)) | `72cb99f` | with stage G |
| G Records | done: [completion report](../evidence/phase-3/completion-report.md), PROJECT_STATUS, notes in PHASE_GATES | `b002aa2` | 51812048501, green (all five jobs) |
| H Measurement block | done: PASS, 13 runs, one invalid and repeated ([results.md](../evidence/phase-3/p3-12/results.md)) | `7f4bec8` | 51850867204, green (all five jobs); checks of a fresh clone: [fresh-clone.txt](../evidence/phase-3/outputs/fresh-clone.txt) |

## First check (2026-12-25)

`origin/main` contains the P2-17 merge (`54c7cdf`). CI on `main` was **red** (run 51778237690), so work stopped. The owner then approved fixing the failure on this branch and continuing while `main` stays red. `main` stays red until the owner merges the fix.

**Cause, found and fixed (tests only, no product code):**

1. CI never named the failing test, because the `::error` line was written after pytest's progress dots, and GitHub reads it only at the start of a line. Fixed in `0cadac7`. Run 51798361442 then named the test.
2. `test_redis_runs_with_the_planned_durability_settings` read `CONFIG GET *` and paired the lines. Redis lists settings in a new order at each start, 40 of 235 have an empty value, and the helper strips the output, so an empty last value was lost. Reproduced: 9 of 60 starts. Fixed in `6356dfb` by asking for the four settings by name.

Earlier red runs (51610872627, 51776050968, 51778237690, 51779021479) failed in the same step but did not name a test, so that they had the same cause is likely, not proven. They were more frequent than the reproduced rate suggests.

## Stage B CI failure (run 51800902574), fixed in the tests

Both tests existed before Phase 3 and depend on the limit of 500 (or 50) events per wall-clock second. No product code or default was changed.

1. `test_the_rate_limit_returns_429_with_retry_after`: when the two requests fall on either side of a second boundary, the second is rightly accepted. The test now holds the clock still, and also checks that the next second accepts again.
2. `test_s07_backpressure_never_trims`: if the drain ends within the same second, 400 of 500 events are already used, so only 100 more are accepted. Reproduced with the clock held still: `assert 100 >= 200`, the same numbers as in CI. The test, which is about back-pressure, now raises the rate limit for its own API.

## Stage 0 findings (home, 2026-12-25)

| Item | Result |
|---|---|
| Tests before any change | 863 unit, 530 contract, 33 integration: all passed |
| Versions | Git 2.56.1, uv 0.13.17, Docker 29.10.2, Compose 5.8.1, Ollama 0.40.25 |
| Models present | `qwen2.5:3b` (`357c53fb659c`), `qwen2.5:7b` (`845dbda0ea48`); none loaded |
| Memory and disk | 15.2 GB RAM, 3.1 GB free; 130 GB and 42 GB free on the two drives |
| Power | mains |
| Other project | finished: its ports are free and no model is loaded |

## Open issues

None that blocks a stage. The commit that adds this line changes documents only; its CI run is named in the final report to the owner.
