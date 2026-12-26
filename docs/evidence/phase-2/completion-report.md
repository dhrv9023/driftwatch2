# DriftWatch: Phase 2 Completion Report

- **Format:** roadmap section 5; evidence fields of PHASE_GATES section 1.1.
- **Date (UTC):** 2026-12-23.
- **Head described:** `23f661b` (Stage E and its CI fix), branch `phase-2/ingestion`. The Stage F commit that adds this report changes documents and saved outputs only. The fresh-clone check ran at `d375659`; `23f661b` changes test files only.
- **Machines:** `home` for every local command ([environment.md](environment.md)); `ci` for run results read from GitHub's public API.
- **Kind:** `fixture` throughout. No `stub` or `live-model` result exists; Phase 2 has no model.
- **Author:** Claude, which also wrote the code. **This is not an independent validation.** An independent audit is the next step.
- **Gates:** none is closed. Closing them is the owner's decision.

## 1. Verdict

**PASS WITH LIMITATIONS (proposed by the author; not a gate closure).** Sixteen gates have supporting evidence; P2-17 is open (it needs the Phase 3 model). The limits are in section 9.

## 2. Scope implemented

`SDK → FastAPI → Redis Streams → worker → PostgreSQL`: an API that answers 202 only after a durable stream write (`appendfsync always`); an at-least-once, idempotent worker (commit, then acknowledge); back-pressure without trimming; dead-lettering with registry codes; reconciliation counts and a `reconcile` command; liveness and readiness (ready 200, degraded 200, not ready 503); Prometheus metrics with fixed label sets; a Python SDK; an Alembic migration; Compose for five services; an integration harness and a Linux CI integration job; the proof scenarios.

## 3. Stages

| Stage | Commit | CI run | Result |
|---|---|---|---|
| A plan, ADR-0018 | `ed59004`, `fb9bb29` | 51112650659, 51115612865 | green; owner approved all decisions |
| B foundation | `30326de`, `38f9600`, `0c217e8` | 51118116517 (Windows unit tests failed, not reproduced, cause unknown), 51125168182 (Linux type check failed), 51126027866 | green at `0c217e8` |
| C worker | `81330b0`, `a49f4dd` | 51126615874 (integration failed: test race), 51346872093 | green at `a49f4dd` |
| D operations, hardening | `f47a302` | 51347775728 | green |
| E proof | `d375659`, `23f661b` | 51355196412 (integration failed: scenario 1 baseline, section 8), then see section 16 | see section 16 |

## 4. Decisions and where they are recorded

D1-D30: [PLAN.md](../../phase-2/PLAN.md), accepted as [ADR-0018](../../ADR/0018-phase-2-ingestion-decisions.md). Measured or found during the build, each recorded as a dated ADR-0018 addendum: D9 result `appendfsync always` (2026-12-22, before dependent results); the `DRIFTWATCH_REDIS_FSYNC_WAIT` setting used to measure policy B (2026-12-22); Redis clients make one immediate retry and no backoff (2026-12-23, found by scenario 05). Classification table: [failure-classification.md](../../phase-2/failure-classification.md). Loss window: [durability.md](../../phase-2/durability.md). API: [api.md](../../phase-2/api.md).

## 5. Commands executed (home unless stated)

| Command | Exit | Output |
|---|---|---|
| `uv run --locked poe check` (at `23f661b`) | 0 | 1,367 passed, 31 deselected |
| `uv run --locked poe test-integration` (all 31 in one session, as in CI; at `23f661b`) | 0 | 31 passed |
| `uv run --locked poe proof` (third run; the first two had failures, section 8) | 0 | 15 passed; [outputs/scenarios.json](outputs/scenarios.json) |
| kill proofs 1-8 | as recorded | [kill-proofs.md](kill-proofs.md) |
| fresh clone at `d375659`: `uv sync`, `poe check`, `poe build`, `poe verify-wheel`, `gitleaks git` | 0 each | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| full five-service `docker compose up --wait` from clean; `CONFIG GET` | 0 | [outputs/compose-up.txt](outputs/compose-up.txt), [outputs/redis-config.txt](outputs/redis-config.txt) |
| D9 measurement (three policies, three repeats) | 0 | [outputs/fsync-measurement.json](outputs/fsync-measurement.json) |

## 6. Test results with counts

| Kind | Count | Where run | Result |
|---|---|---|---|
| Unit | 837 | home; CI Linux and Windows | passed |
| Contract | 530 | home; CI Linux and Windows | passed |
| Integration, stack | 16 | home (by file during stages B-E); CI Linux | passed |
| Integration, proof scenarios | 15 | home (`poe proof`); CI Linux | passed at home; CI in section 16 |

Nothing is skipped. `-m 'not integration'` deselects the 31 integration tests from `poe check`; they run in `poe test-integration` and in the CI integration job.

## 7. Proof scenarios (`outputs/scenarios.json`, third run)

| # | Scenario | Result |
|---|---|---|
| 1 | Happy path, 2,000 events | 2,000 accepted, 2,000 rows, balanced |
| 2 | Duplicate delivery, 26 deliveries | 1 row, 25 counted as duplicates |
| 3 | Worker killed before / after commit, 100 events | 0 / 100 rows at the kill; 100 rows after recovery in both |
| 4 | Redis restart under load, clean / kill, 4,000 events | 4,000 accepted, 4,000 rows, 100 / 50 redelivered duplicates, balanced |
| 4s | AOF tail removed (SIMULATION, 3,000 bytes) | client counted 200 accepted, 150 in the stream: 50 lost and visible only to the client |
| 5 | Redis unavailable | 503 `queue_unavailable` in 2.04 s, readiness 503 `not_ready`, 0 accepted; 202 after recovery |
| 6 | PostgreSQL down 60 s, 1,500 events | all 202; 0 attempt records; 0 dead-lettered; drained in 1.3 s; 1,500 rows |
| 7 | Back-pressure, guard 200, 400 offered | 200 queued, 4 refusals `backpressure`, 200 kept in the stream, nothing trimmed |
| 8 | Poison event (NUL in an attribute) | 49 good rows; dead-lettered `persistence_constraint_violation` after 5 attempts |
| 9 | Invalid inputs | 13 codes, each with its registry status; canary absent from API logs |
| 10 | Privacy canaries, capture off | none in error bodies, logs, metrics or streams; an attribute value is stored in the database by design |
| 11 | Load, 10,000 events, 1 / 2 workers | see below |

Load (one laptop, rate limit raised for this run, not a benchmark): accept 3,748 / 3,356 events/s; batch latency p99 101 / 83 ms; peak queue depth 9,100 / 8,300; drain after the last accept 18.3 / 8.8 s; worker lag p50 9.6 / 4.9 s. All 10,000 rows in both runs.

## 8. Faults the proof found

- Scenario 05 (product defect, fixed): with Redis stopped the API did not answer within 10 s, because redis-py retries each command 10 times by default. Now one retry, no backoff; unit test added; ADR-0018 addendum 2026-12-23.
- Test defects, fixed: the helper passed event text where an ID was expected (scenarios 4, 11); an unclosed 503 response in the harness (4s, 5); scenario 9 left the rate window full for scenario 10; scenario 1 counted an entry left on the shared stack by `test_accept_stack` (seen only when all 31 ran in one session, CI run 51355196412).
- CI annotation defect, fixed: the `::error` title held the node id's unescaped `::`, so GitHub dropped every annotation since Stage C. No earlier failure was hidden by it except run 51355196412, which was diagnosed locally.

## 9. Known gaps, risks and accepted limits

1. Scenario 4 under load: no API request arrived while Redis was down (SDK retries 0), because each client sends one batch per second and the restart window was shorter. The restart is shown by the worker's redeliveries, not by client retries. SDK retry on `queue_unavailable` is shown by unit tests and scenario 5.
2. An attribute value containing NUL passes validation but PostgreSQL `jsonb` refuses it; it is dead-lettered. Refusing it at the API needs a contract change.
3. CONTRACT.md says reserved registry codes are produced by nothing yet; the worker now produces dead-letter codes. Changing that text needs a new registry version.
4. `appendfsync always` under WSL2: whether the host honours fsync through the virtual disk is UNVERIFIED. The AOF tail case is a simulation, not a power-loss test.
5. `poe verify-wheel` checks the core wheel only; the API, ingest, SDK and worker wheels are built but not import-checked.
6. CI run 51118116517 (Windows unit tests) failed once and was not reproduced; cause unknown.
7. Load figures come from one laptop with the rate limit raised; they are not capacity claims.
8. Redis image licence (Redis 8 terms) not reviewed for this use: UNVERIFIED.
9. Deviation from PLAN section 3: the example is run by a unit test with a mock HTTP transport, not by an integration test against the stack. The SDK path to a real stack is covered by `test_one_sdk_call_ends_as_one_row`.

## 10. NOT RUN

| Item | Reason |
|---|---|
| P2-17 home re-measurement with the model loaded | Needs Ollama and the Phase 3 model; deferred |
| Power-loss or host-crash test | Not possible on this machine; simulated (scenario 4s) |
| CI job logs | Need admin rights; failed tests are read from annotations |
| Linux, other than through CI | No Linux machine |
| Independent audit | Next step; not done by the author |

## 11. New backlog and TBD rows

NUL in `jsonb` (contract change); CONTRACT.md reserved-code text (registry version); one character policy for identifier fields (carried from Phase 1); Windows CI one-off failure; WSL fsync guarantee; Redis licence review; verify-wheel for every wheel; a restart scenario whose clients send during the outage; the example run against the stack; P2-17 (Phase 3).

## 12. Gate matrix

"Supported" means that evidence exists. **No gate is closed.**

| ID | State | Evidence | Still open |
|---|---|---|---|
| P2-1 | supported | `test_one_sdk_call_ends_as_one_row`; scenario 1 | |
| P2-2 | supported | `test_redelivery_is_idempotent`; scenario 2 (26 deliveries) | |
| P2-3 | supported | kill tests, both variants; scenario 3; kill proof 4 | |
| P2-4 | supported | outage test; scenarios 6, 8; classification unit tests | |
| P2-5 | supported | kill tests (reclaim by a second worker) | |
| P2-6 | supported | API registry-mapping tests; kill proofs 3, 6 | |
| P2-7 | supported | scenarios 3, 5, 6, 8, 9; unit tests | |
| P2-8 | supported | `test_compose_starts_all_five_services_from_clean`; outputs/compose-up.txt; CI integration job | |
| P2-9 | supported | outputs/redis-config.txt; durability.md | WSL fsync, item 9.4 |
| P2-10 | supported | scenario 7; kill proof 5 | |
| P2-11 | supported | scenario 4, both variants, balanced | item 9.1 |
| P2-12 | supported | `test_migrations.py` (3) | |
| P2-13 | supported | limit and rate unit tests; scenario 9 | |
| P2-14 | supported | SDK unit tests | |
| P2-15 | supported | CI integration job: no secret, no paid service | |
| P2-16 | supported | `examples/send_one_event.py`, run by a unit test (`test_sdk.py`) against a mock transport | item 9.9 |
| P2-17 | open | none | Phase 3 model |

## 13. Confirmation

No Phase 3 work: no model, Ollama, evaluation, detector, alert model or UI. No service beyond Redis and PostgreSQL. No dependency outside the approved table. Contract files, CLAUDE.md, ROADMAP.md and accepted ADR texts unchanged (dated addenda only). No commit was made to `main`; no merge, tag, force-push or pull request. No commit contains personal data, as far as the pattern scan and gitleaks show.

## 14. Recommended next step (not started)

The independent audit of `phase-2/ingestion`. Then the owner's gate decisions. Phase 3 is not started.

## 15. Evidence paths

This report; [outputs/](outputs/); [kill-proofs.md](kill-proofs.md); [environment.md](environment.md).

## 16. CI for the Stage E head

Run 51358664745 at `23f661bd65aedd9fcbeea96409e7fd807f0105bc`: checks (linux), checks (windows), secret-scan (linux), secret-scan (windows) and integration (linux, all 31 integration tests) concluded **success**, read from GitHub's public API on 2026-12-23. The run for the Stage F commit (documents only) is reported in conversation, not here.

## 17. Dated notes after the independent audit

- **2026-12-23, P2-13 evidence pointer.** The evidence for P2-13 (row above: limit and rate unit tests, scenario 9) showed that sizes are limited, not that the validator's CPU is bounded by them. The closing audit found that a 32 KB hostile body blocked the API's event loop for about 3 s (finding F2); it was fixed on 2026-12-23. Evidence for the fix: [step-F2.md](step-F2.md). The gate text is unchanged and no gate is closed.
- **2026-12-23, P2-17 correction.** Sections 1, 10 and 12 say that P2-17 needs the Phase 3 model. That was imprecise. The gate text needs `qwen2.5:3b` loaded on the home laptop, which means Ollama, and says in so many words that the Phase 3 model choice (P3-11) is not needed. It stays open only because the owner deferred installing Ollama.
- **2026-12-23, D10 memory-cap path.** Section 4 and the documents it cites said that a Redis out-of-memory refusal is a 503 `backpressure`. That was false for the memory-cap path until finding F1 was fixed on 2026-12-23 (ADR-0018 addendum of that date; [step-F2.md](step-F2.md)).
- **2026-12-23, backlog.** The rows of section 11 were not in any register. They are now in the TBD register of docs/PHASE_GATES.md section 6, with the audit's rows.


## 18. Closeout note, 2026-12-23

- **Owner decisions.** The owner closed gates P2-1 to P2-16 on 2026-12-23 and left P2-17 open (it needs `qwen2.5:3b` loaded on the home laptop, so Ollama; it must be closed, or ADR-0011 revisited, before Phase 3 starts). Verdict: **PASS WITH LIMITATIONS**. The decisions and evidence pointers are in the owner-decisions table for Phase 2 in docs/PHASE_GATES.md. The "No gate is closed" line of section 12 and the "not a gate closure" wording of section 1 describe the report as first written; they are superseded by that table.
- **Audit.** The independent closing audit was of `3db8155`: no S1, two S2 findings (F1, F2), verdict READY AFTER FURTHER REMEDIATION. Its report is not in the repository.
- **Fixes.** F1 and F2 were fixed in `e69b5b0` and `eb1b57a`; evidence in [step-F2.md](step-F2.md) and [outputs/f2-live.json](outputs/f2-live.json). The fixes were checked by kill proofs, a live measurement and CI, and were **not re-audited independently**; the owner accepted this.
- **State at the time of the decisions.** Head `e737c4f`: 863 unit, 530 contract and 33 integration tests; CI run 51379619367 green on both systems and the Linux integration job. The commit that carries this note and the status documents has a later hash; the final hash is in the branch history.
- **Open items.** P2-17, and the rows in the TBD register (docs/PHASE_GATES.md section 6).

## 19. Dated note, 2026-12-25: P2-17 measured

- **What was done.** Gate P2-17 was measured on the home laptop on 2026-12-24 and 2026-12-25 under [docs/phase-2/P2-17-PROCEDURE.md](../../phase-2/P2-17-PROCEDURE.md). Its pass criterion was approved by the owner on 2026-12-24 before any run, amended once (A1, item C5) before the first measurement run, and not edited afterwards.
- **Result, as the criterion produces it: INCONCLUSIVE.** No item is FAIL. C8 for B (throughput) is INCONCLUSIVE because the noise of the A runs exceeds its tolerance. C6 and the VM out-of-memory part of C3 are UNMEASURED in most runs because the measurement script's VM sampler failed (cause unknown; backlog row in the TBD register, target Phase 3 planning). All other items are PASS. `qwen2.5:7b` was measured as information only. Details: [p2-17/results.md](p2-17/results.md).
- **Gate state.** P2-17 stays **open**; the owner decides what follows. Sections 10 and 12 above ("not measured", "open") describe the state when the report was written; this note adds the measurement, not a decision.

## 20. Dated note, 2026-12-25: owner decision on P2-17

- **Decision.** The owner closed P2-17 on 2026-12-25 **by risk acceptance**. The measurement verdict was **INCONCLUSIVE** (not PASS, not FAIL); results: [p2-17/results.md](p2-17/results.md). The decision, the owner's reasons and the evidence pointers are in the Phase 2 owner-decisions table of docs/PHASE_GATES.md; the outcome is also in the ADR-0011 addendum of 2026-12-25. The gate's "if it fails, ADR-0011 is revisited" did not trigger, because the criterion did not fail.
- **Condition.** The Phase 3 plan must include a VM-memory re-measurement with a fixed sampler and the chosen model, as an explicit gate or plan item, before the Phase 3 evaluation engine is declared complete (TBD register row).
- **Effect on this report.** With P2-17 closed, all 17 Phase 2 gates are closed. Note 19 ("P2-17 stays open") and section 18 ("Open items: P2-17") describe the state before this decision.

## 21. Dated note, 2026-12-26: a Phase 2 defect found and fixed in Phase 3

- **Defect.** If the dead-letter key in DriftWatch's private Redis held a value of another type, the worker's transaction failed to write the dead-letter copy but still acknowledged and deleted the entry, because a Redis transaction does not roll back. The Phase 3 closing audit reproduced it with the worker of `phase-2-complete`: an accepted event was deleted without a copy, while the counters still balanced.
- **Precondition.** DriftWatch never creates such a key. It needs somebody with the Redis password to write it.
- **Fix, in Phase 3 (`adf221f`).** The worker checks the key's type first and keeps the entry pending. The audit confirmed that the event is moved to the dead letters once the foreign key is gone. Test: `test_a_refused_dead_letter_write_stops_nothing`.
- **Classification.** A Phase 2 defect fixed in Phase 3, not an open S1 (owner, 2026-12-26). Evidence: [backlog.md](../phase-3/backlog.md), defect 2; the audit report is not in the repository.
