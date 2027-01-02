# DriftWatch: Phase Gates

- **Status:** Baseline v1.0, approved by the project owner on 2026-12-18 (Phase 0; PROJECT_STATUS.md section 7)
- **Date:** 2026-12-18 (first written 2026-12-14)
- **Authority:** this file restates the gates of docs/ROADMAP.md with the amendments of accepted ADRs 0001-0008 applied, and the decisions of accepted ADRs 0009-0016 (accepted by the project owner 2026-12-18). It does not override the roadmap on its own authority; only an accepted ADR does (CLAUDE.md).
- **Numeric parameters:** none are invented. Every undecided value is `TBD (Phase N)` and is listed in section 6.

## 1. Gate protocol

1. **Only the approved phase is implemented.** The next phase never starts without explicit approval (CLAUDE.md).
2. **Prompt sequence per phase** (roadmap §6): A reconnaissance and plan → B implementation → C independent validation (no code changes in the first pass) → D remediation with regression tests → E closeout report.
3. **Verdicts:** PASS, PASS WITH LIMITATIONS, FAIL. A criterion that was skipped or not run is reported as `NOT RUN`, never as passed.
4. **Every criterion has an ID** (`P2-3`) and is verified by a command, a test, or an inspected artifact.
5. **TBD rule.** Every `TBD` is fixed and recorded (in the owner-approved phase plan from Prompt A, or in an ADR) before the implementation that depends on it starts, and before any result that depends on it is seen. A value that an accepted ADR says is chosen by measurement (for example the Redis fsync policy, ADR-0004, and likewise the local models, P3-11 and ADR-0010), is fixed by a recorded measurement step: its procedure and selection criterion are written before the measurement runs, and the chosen value is recorded before dependent implementation. Changing a recorded value later needs a new recorded decision, and earlier results are labelled as obtained under the old value. This exception is recorded in ADR-0016 item 7.
6. **ADR status.** ADR-0001 to ADR-0018 are Accepted; none is Proposed. A gate that cites an ADR relies on it as accepted. A later ADR that supersedes one changes the gates that cite it in the same change.

### 1.1 Evidence format

Each phase stores evidence under `docs/evidence/phase-<id>/` (created by that phase). Phase 0's only evidence artifact is its completion report, `docs/evidence/phase-0/completion-report.md`. Each evidence item records:

| Field | Meaning |
|---|---|
| Criterion ID | e.g. `P2-3` |
| Command | exact command executed |
| Exit code and output file | path to captured output; real output only |
| Result counts | passed / failed / skipped / not run |
| Kind | `stub`, `fixture` or `live-model` |
| Machine | `office`, `home` or `ci` (with hardware/OS fingerprint for `home`) (ADR-0011) |
| Revision | Git commit hash |
| Date | UTC |

Required per-phase artifacts: `completion-report.md` (roadmap §5 format), command log, test report, environment fingerprint, and a list of `NOT RUN` items with reasons. Screenshots or recordings are captured by a human or by tooling and are never fabricated; they are labelled with who captured them.

### 1.2 Release map

| Release | Phases in order |
|---|---|
| **v1** | 0 → 1 → 2 → 3 → 4 → 5 → 6 → **6A** → 7 → **10A** → **11A** |
| **v1.1** | 8 → **11B** |
| **v1.2** | 9 → **10B** → **11C** |

**Proposed on 2027-01-01 (owner decision O2), not yet a part of the map:** Phase 7B, an error-rate detector, between Phase 7 and Phase 10A. It gets its gates when the owner starts it.

Dependencies that replace roadmap §7: 6A depends on 2, 3, 4, 5, 6. Phase 7 depends on 5, 6, 6A. Phase 10A depends on 4, 6, 6A (it consumes the APIs of F-45, F-46 and F-30 and builds none). Phase 11A depends on all v1 phases. Phase 8 depends on 2, 6A (alert model) and the Phase 7 scenario framework. Phase 9 depends on 6A and 7 (and 8 for ML alerts). Phase 10B depends on 8, 9 and 10A. Phase 11B depends on 8 and 11A. Phase 11C depends on 9, 10B and 11B.

## 2. Gates

Common to every gate: unit tests for new logic, documentation updated in the same phase, no future-phase work, no secrets committed or printed, Compose stack (from Phase 2) starts from clean and passes health checks.

### Phase 0: Repository audit, feasibility and architecture freeze (v1)

**Objective:** an accurate baseline and an approved design. Documentation only, apart from the two repository-hygiene files of ADR-0012 (`.gitattributes`, `.gitignore`).

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P0-1 | Existing repository, branches, commits and working changes are accounted for | docs/BASELINE_REPORT.md: the audit-time record in section 1 (two files, not yet a repository, as recorded then); the repository on branch `main` with commits `50eae5e` and `ca6046a` in section 8; the state after the ADR-0012 actions in section 8.4 |
| P0-2 | Required tools are confirmed installed or listed as setup blockers, for each machine | docs/DEVELOPMENT_ENVIRONMENT.md; home machine marked UNVERIFIED until audited |
| P0-3 | No existing file was altered | SHA-256 of `CLAUDE.md` (was `claude.md`) and `docs/ROADMAP.md` (was `docs/roadmap.md`) before and after, in BASELINE_REPORT.md sections 1, 7 and 8.4; the 2026-12-18 renames left the committed content identical |
| P0-4 | Stack and service topology are documented with rejected alternatives | ARCHITECTURE.md, ADR-0009 (Accepted 2026-12-18) |
| P0-5 | Every feature maps to exactly one primary phase | section 4 of this file |
| P0-6 | Amendments A1-A8 are recorded as ADRs with reason, impact, migration path and affected gates | ADR-0001 to 0008 |
| P0-7 | No code, schema or application configuration was created; only the two repository-hygiene files of ADR-0012 | file listing in docs/evidence/phase-0/completion-report.md: documentation (`.md`) plus `.gitattributes` and `.gitignore` |
| P0-8 | Project owner approval is recorded | PROJECT_STATUS.md section 7: **the owner approved the Phase 0 documents as baseline v1.0 on 2026-12-18; ADRs 0001-0016 are Accepted** |

**Status:** documents written; P0-8: the owner approved them as baseline v1.0 on 2026-12-18; ADRs 0001-0016 Accepted. **Do not build:** endpoints, schemas, UI, model integrations, dashboards.

### Phase 1: Repository foundation, engineering standards and shared contracts (v1)

Prerequisite actions (ADR-0012, Accepted 2026-12-18): `git init` (done by the owner), case-only renames to `CLAUDE.md` and `docs/ROADMAP.md`, `.gitattributes` and `.gitignore` (done 2026-12-18, uncommitted; BASELINE_REPORT.md section 8.4). Still the owner's: the GitHub repository and remote, and Git identity on the office laptop.

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P1-1 | Clean install works from the documented instructions on the home machine and in CI | command log from a fresh checkout |
| P1-2 | Backend builds; lint and type checks pass. The frontend build is deferred to Phase 10A (ADR-0013, Accepted 2026-12-18, which replaces the roadmap's Phase 1 frontend build and CI check 7) | lint/type output, exit codes |
| P1-3 | Unit tests pass, with counts reported | test report |
| P1-4 | CI fails when a deliberately broken unit test is introduced, and when a lint violation is introduced | links or logs of the two failing runs on a throwaway branch |
| P1-5 | Invalid event payloads are rejected by schema tests (missing required field, wrong type, unknown schema version, oversized attributes, content fields without capture setting) | contract test report |
| P1-6 | The contract format is language-neutral and versioned (`schema_version`). **The documented, versioned error-code list is part of the API contract and is finalised in this phase. A "stable error code" is an entry in that list; a code is not renamed or reused within a contract version, and dead-letter reasons use these codes. This is the only definition of the term** | schema files, error-code list and contract tests |
| P1-7 | Typed settings validate on startup; **content capture defaults to off** | test for default; test for rejection of invalid settings |
| P1-8 | Structured logging carries correlation IDs and redacts secrets | test that a secret-like value never appears in logs |
| P1-9 | Secrets are not committed or printed by tests | secret-scan result; `.env.example` contains no real values |
| P1-10 | Python version, package manager and lockfile are chosen and pinned | ADR and lockfile |
| P1-11 | Health/readiness conventions are documented in an engineering guide (`CONTRIBUTING.md` or equivalent). **Readiness has three states: *ready* (every dependency works); *degraded* (the service still performs its accept function, but a dependency that the accept path does not need is down, for example PostgreSQL for the ingestion API, ADR-0009 item 4); *not ready* (the service cannot perform its accept function, for example Redis unavailable). The HTTP status mapping of the three states is `TBD (Phase 1)`. This is the only definition of "degraded"** | engineering guide |
| P1-12 | Migration discipline and local environment conventions are documented | engineering guide |

**Do not build:** ingestion, queue consumers, RAG, evaluation, drift detection, any frontend.

#### Owner decisions on the Phase 1 gates

Decided and closed by the project owner on 2026-12-21, not by the builder or the auditor. Phase verdict: **PASS WITH LIMITATIONS**. The limitations are in section 9 of the completion report, its dated corrections, and section 6 of this file. The gate wording above is unchanged.

| Gate | Decision | Date | Evidence |
|---|---|---|---|
| P1-1 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-1; CI run 50836070156 (`083f904`) |
| P1-2 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-2; CI run 50836070156 (`083f904`) |
| P1-3 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-3; [step-F.md](evidence/phase-1/step-F.md) (993 passed); CI run 50836070156 (`083f904`) |
| P1-4 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-4; failing CI runs 50634698000 and 50634698309 |
| P1-5 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-5 |
| P1-6 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-6. The list of 17 error codes rests on owner attestation (ADR-0017, seventh addendum) |
| P1-7 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-7; [step-F.md](evidence/phase-1/step-F.md) (M1) |
| P1-8 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-8; [step-F.md](evidence/phase-1/step-F.md) (M2, M5) |
| P1-9 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-9; secret-scan jobs of CI run 50836070156 (`083f904`) |
| P1-10 | CLOSED | 2026-12-21 | [completion report](evidence/phase-1/completion-report.md) section 14, P1-10 |
| P1-11 | CLOSED | 2026-12-21 | CONTRIBUTING.md, "Health and readiness"; ADR-0017 D12 |
| P1-12 | CLOSED | 2026-12-21 | CONTRIBUTING.md, "Database migrations" and "Local environment" |

**Note added 2026-12-21, on P1-11 and P1-12:** their closure was first recorded from an unfilled template. The owner confirmed both closures explicitly on 2026-12-21, after reading CONTRIBUTING.md "Health and readiness", "Database migrations" and "Local environment", and ADR-0017 D9 and D12. The gate wording is unchanged.

### Phase 2: Database foundation and event-ingestion pipeline (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P2-1 | One SDK call submits an event end-to-end and it appears exactly once in the logical PostgreSQL record set | integration test |
| P2-2 | Re-delivery is idempotent (same `event_id` delivered repeatedly yields one row) | integration test with repeat count recorded |
| P2-3 | The commit precedes the acknowledgement; kills after receive-before-commit and after commit-before-ack are both recovered | two fault-injection tests |
| P2-4 | Failed events are retried per the documented policy, then dead-lettered with a reason. **A PostgreSQL outage does not consume the retry budget or dead-letter healthy messages** ([ADR-0015](ADR/0015-postgresql-outage-does-not-consume-retry-budget.md), Accepted 2026-12-18). Tests: **(a)** PostgreSQL is stopped while the worker holds pending events, for longer than the retry budget would have allowed, then restarted: every accepted event is persisted exactly once, zero are dead-lettered, attempt counters are unchanged; **(b)** after recovery the backlog drains to zero pending and the reconciliation counts (accepted, persisted, dead-lettered, pending) balance; **(c)** a message that is invalid for a non-transient reason, sent before and during the outage, is dead-lettered with a recorded stable error code and is not counted as an outage casualty; **(d)** unit tests over the failure-classification table using the real driver exceptions (connection refused, timeout, constraint violation, schema failure) | tests (a) to (d); classification table; policy document |
| P2-5 | Pending-entry recovery is tested | test |
| P2-6 | API semantics distinguish accepted from processed; response codes are stable (stable error code: see P1-6) | contract tests |
| P2-7 | All roadmap Phase 2 failure tests exist, each asserting its expected outcome. **Redis unavailable:** the API returns a retryable error and never reports "accepted"; readiness fails. **PostgreSQL unavailable:** the API still accepts events into Redis and readiness reports *degraded* (P1-11); nothing more is asserted here (the retry-budget, drain and reconciliation behaviour is P2-4 (a) to (c); the 503 of query endpoints is tested in Phase 4, P4-7, because Phase 2 has no query endpoint). **Worker killed before commit:** the entry is reclaimed and persisted once. **Killed after commit before ack:** redelivery is absorbed, one row. **Duplicate delivery:** one row. **Malformed event:** rejected at the API with a stable error code (P1-6); one reaching the worker is dead-lettered as a poison message. **Oversized batch:** rejected with a stable error code. **Exhausted retries:** dead-lettered with a reason. *Definitions.* A **poison message** is as defined in ADR-0015 (it fails for a non-transient reason, cannot succeed on retry, and goes to the dead-letter stream with a recorded reason); a **stable error code** is as defined in P1-6. The retry count and backoff are `TBD (Phase 2)` | test list with results |
| P2-8 | Compose starts Redis, PostgreSQL (pgvector-capable image), API and worker from clean, with health checks and applied migrations (ADR-0008) | `docker compose up` log on home machine and CI service-container run |
| P2-9 | **Redis AOF is enabled on a named volume; the fsync policy and loss window are documented** (value TBD, Phase 2) | `CONFIG GET` output captured; documentation |
| P2-10 | **Unprocessed entries are never trimmed**: with consumers stopped and the size guard exceeded, no unacknowledged entry is removed and the API pushes back | test |
| P2-11 | **Redis restart under load** (clean and kill variants): every event accepted before the documented loss window is present exactly once in PostgreSQL; reconciliation counts balance. Load level TBD (Phase 2) | test report with reconciliation table |
| P2-12 | Migrations apply up and down on a clean database; unique `event_id`; indexes for time, project, request, trace, model, prompt queries | migration test |
| P2-13 | Size, batch and rate limits are enforced (values TBD, Phase 2); `received_at` is server-assigned; UTC throughout | tests |
| P2-14 | SDK exposes delivery failures and counters; never drops silently; buffer (if any) shuts down safely; **a back-pressure response (ADR-0004) is treated as retryable and surfaced, not dropped** | SDK tests |
| P2-15 | Integration tests need no paid service | CI run |
| P2-16 | A runnable API/SDK usage example exists and is exercised by a test | example file, test |
| P2-17 | **Home-machine re-measurement of the core profile** (ADR-0011 amendment): Redis, PostgreSQL, API and worker, with and without `qwen2.5:3b` loaded (the model installed on the home laptop, VERIFIED 2026-12-18; the Phase 3 model choice of P3-11 is not needed for this gate), using the procedure of BASELINE_REPORT.md section 8.3 written before the run. The pass criterion is `TBD (Phase 2)` and is recorded before the measurement. If it fails, ADR-0011 is revisited before Phase 3 starts | new BASELINE_REPORT.md section, labelled `home`, with commands and real output |

#### Owner decisions on the Phase 2 gates

Decided by the project owner on 2026-12-23, not by the builder or the auditor. Phase verdict: **PASS WITH LIMITATIONS**, with **P2-17 open**. The limitations are in section 9 and the dated notes (sections 17 and 18) of the [completion report](evidence/phase-2/completion-report.md), and in section 6 of this file. The gate wording above is unchanged. Evidence: the build and the closing audit were at `3db8155`; the two S2 audit findings were fixed in `e69b5b0` and `eb1b57a` (kill proofs, a live measurement, CI) and **not re-audited independently**, which the owner accepted under the rule "one independent audit per phase; afterwards only S1 and S2 are fixed". CI run 51379619367 (`e737c4f`) was green on both systems and the Linux integration job (863 unit, 530 contract, 33 integration tests).

| Gate | Decision | Date | Evidence |
|---|---|---|---|
| **P2-1** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-1: `test_one_sdk_call_ends_as_one_row`; scenario 1 |
| **P2-2** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-2: `test_redelivery_is_idempotent`; scenario 2 (26 deliveries) |
| **P2-3** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-3: kill tests, both variants; scenario 3; [kill-proofs.md](evidence/phase-2/kill-proofs.md), proof 4 |
| **P2-4** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-4: outage test; scenarios 6 and 8; classification unit tests |
| **P2-5** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-5: kill tests (reclaim by a second worker) |
| **P2-6** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-6: API registry-mapping tests; kill proofs 3 and 6 |
| **P2-7** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-7: scenarios 3, 5, 6, 8, 9; unit tests; [step-F2.md](evidence/phase-2/step-F2.md) (F1 refusal path, 503 `backpressure`) |
| **P2-8** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-8: `test_compose_starts_all_five_services_from_clean`; [compose-up.txt](evidence/phase-2/outputs/compose-up.txt); CI integration job |
| **P2-9** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-9: [redis-config.txt](evidence/phase-2/outputs/redis-config.txt); [durability.md](phase-2/durability.md). WSL `fsync` is a backlog row, not verified |
| **P2-10** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-10: scenario 7; kill proof 5; [step-F2.md](evidence/phase-2/step-F2.md) and [f2-live.json](evidence/phase-2/outputs/f2-live.json) (memory cap: 5 refusals, 0 responses with status 500, nothing trimmed); the owner's review of [durability.md](phase-2/durability.md), ADR-0018 D10 and its addendum |
| **P2-11** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-11: scenario 4, both variants, balanced; [scenarios.json](evidence/phase-2/outputs/scenarios.json) |
| **P2-12** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-12: `test_migrations.py` (3 tests) |
| **P2-13** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-13: limit and rate unit tests; scenario 9; [step-F2.md](evidence/phase-2/step-F2.md) and [f2-live.json](evidence/phase-2/outputs/f2-live.json) (hostile 262,144-byte body refused in 0.026 s, `/livez` at most 0.049 s); the owner's review of [api.md](phase-2/api.md) and the F2 addendum of ADR-0018 |
| **P2-14** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-14: SDK unit tests |
| **P2-15** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-15: CI integration job: no secret, no paid service |
| **P2-16** | CLOSED | 2026-12-23 | [completion report](evidence/phase-2/completion-report.md) section 12, P2-16: `examples/send_one_event.py`, run by a unit test against a mock transport (the example is not run against the stack: backlog row) |
| **P2-17** | **OPEN** | 2026-12-23 | Not measured: it needs `qwen2.5:3b` loaded on the home laptop, which means Ollama, whose installation is deferred. Its own text says that if it fails, ADR-0011 is revisited before Phase 3 starts. **P2-17 must be closed, or ADR-0011 revisited, before Phase 3 starts.** The procedure and pass criterion are to be written before the run (TBD register) |
| **P2-17** | **CLOSED BY OWNER RISK ACCEPTANCE (measurement verdict INCONCLUSIVE)** | 2026-12-25 | Closed by the owner after reading the results; **not a PASS**. Procedure and criterion: [P2-17-PROCEDURE.md](phase-2/P2-17-PROCEDURE.md) (approved 2026-12-24 before any run; amendment A1 before the first measurement run). Results: [results.md](evidence/phase-2/p2-17/results.md); raw outputs: [evidence/phase-2/p2-17/outputs/](evidence/phase-2/p2-17/outputs/). CI for the results commit `bdfb6b1`: run 51776050968, checks (linux, windows) and secret-scan (linux, windows) success, integration (linux) **failure**, cause not verified (job log needs login; the commit changed only documents and evidence). Verdict INCONCLUSIVE: no item FAIL; C8 for B INCONCLUSIVE (A noise 0.1263 > 0.10); C6 and the VM out-of-memory part of C3 UNMEASURED in most runs (sampler defect). The owner accepts these, for reasons recorded as the owner's: no event lost and reconciliation balanced in every condition; no 5xx or 429; readiness always ready; zero container restarts and zero out-of-memory kills; host memory headroom held; condition C within tolerance on throughput, p95 latency and drain; the VM's memory peak measured from Windows about 2.4 GB of 4 GB. **Condition:** the Phase 3 plan must include a VM-memory re-measurement with a fixed sampler and the chosen model, as an explicit gate or plan item, before the Phase 3 evaluation engine is declared complete. The informational `qwen2.5:7b` observation (about three times worse throughput and latency) is an input to P3-11, not a result of this gate |

**Dated note, 2026-12-25 (builder; not a decision, the gate stays OPEN).** P2-17 was measured on the home laptop under [P2-17-PROCEDURE.md](phase-2/P2-17-PROCEDURE.md), whose pass criterion the owner approved on 2026-12-24 before any run (one amendment, A1 for item C5, before the first measurement run; not edited afterwards). Result, as the criterion produces it: **INCONCLUSIVE**. No item is FAIL. C8 for B (throughput) is INCONCLUSIVE because the noise of the A runs (0.1263) exceeds its tolerance (0.10). C6 and the VM out-of-memory part of C3 are UNMEASURED in most runs because the script's VM sampler failed (cause unknown; backlog row in section 6). All other items are PASS for A, B and C. `qwen2.5:7b` (condition D) was measured as information only. Evidence: [results.md](evidence/phase-2/p2-17/results.md), raw outputs in [evidence/phase-2/p2-17/outputs/](evidence/phase-2/p2-17/outputs/). The result is not FAIL, so the gate's "if it fails, ADR-0011 is revisited" is not triggered by it; under the criterion the owner decides whether to re-measure under a newly pre-registered procedure or to treat the result as FAIL. The gate wording above is unchanged.

**Dated note, 2026-12-25 (owner decision recorded).** The owner closed P2-17 by risk acceptance (row above). The measurement verdict is **INCONCLUSIVE**, not PASS and not FAIL. The gate's condition "if it fails, ADR-0011 is revisited before Phase 3 starts" **did not trigger**, because the criterion did not fail. The outcome is recorded in a dated addendum to ADR-0011; its decisions are unchanged. The note above ("the gate stays OPEN") described the state before this decision. The gate wording is unchanged.

**Do not build:** LLM judge, release gate, UI, classical ML.

### Phase 3: Local model gateway, sample RAG application and OpenTelemetry traces (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P3-1 | A real local RAG request completes using Ollama (`live-model`, home) | command log, response, model identity |
| P3-2 | The request produces correlated spans for retrieval and generation, visible in the trace backend | trace export/screenshot (human-captured) |
| P3-3 | The DriftWatch event carries the same request and trace identifiers | contract test |
| P3-4 | Provider failure, timeout and model-not-installed produce normalised, useful errors and an error event | stub tests, plus one live check for model-not-installed |
| P3-5 | Stub-based tests run with no model download (CI) | CI run |
| P3-6 | **Content capture is off by default and on only for the sample app** (ADR-0001); redaction runs before persistence, logging and export; retention is configured (value TBD, Phase 3) | tests for default-off, enabled path and redaction |
| P3-7 | Retrieval uses pgvector with explicit top-k and similarity configuration and versioned chunking | integration test |
| P3-8 | Corpus, licence, stable source IDs, seeded questions with expected documents and reference answers are recorded (ADR-0014, Accepted 2026-12-18: openly licensed technical documentation) | dataset files and licence record |
| P3-9 | OTel SDK/exporter and GenAI convention versions are pinned; mapping is covered by contract tests | lockfile; tests |
| P3-10 | Compose adds the sample app, collector and trace backend; the Ollama connectivity path from containers to the host is documented and verified on a clean home-machine setup | connectivity check output |
| P3-11 | Model(s) chosen by measurement (memory, speed, structured-output ability) and recorded | measurement log |
| P3-12 | VM memory of the core profile, and of the core and sample profiles together, re-measured with a sampler that proves it kept sampling and with the chosen model. Criterion: [VM-REMEASUREMENT.md](phase-3/VM-REMEASUREMENT.md) section 5 | measurement record |

#### Owner decisions on the Phase 3 gates

Decided by the project owner on 2026-12-26, not by the builder or the auditor. Phase verdict: **PASS WITH LIMITATIONS**, with **P3-2 open**. The limitations are in section 9 and the closeout note (section 14) of the [completion report](evidence/phase-3/completion-report.md), and in section 6 of this file. The gate wording above is unchanged; P3-12 was added by the owner on this date. Evidence: an independent closing audit of `309c483` found no S1 and no S2 (its report is not in the repository). CI run 51851801195 (`309c483`) was green on both systems and the Linux integration job. The commit that carries this table is later; its hash is in the branch history.

| Gate | Decision | Date | Evidence |
|---|---|---|---|
| **P3-1** | CLOSED | 2026-12-26 | [completion report](evidence/phase-3/completion-report.md) section 4, P3-1: [proof-live-model.json](evidence/phase-3/outputs/proof-live-model.json), 20 questions, with model and digest |
| **P3-2** | **OPEN** | 2026-12-26 | Reason: awaiting the owner's Jaeger screenshot, which the gate asks a person to capture. The trace export exists: [trace-live-model.json](evidence/phase-3/outputs/trace-live-model.json) |
| **P3-2** (dated note 2026-12-26) | CLOSED by owner attestation | 2026-12-26 | The row above is history. The owner took and checked the Jaeger screenshot and keeps it outside the repository, because it may show browser details. The builder has not seen it. Supporting: [trace-live-model.json](evidence/phase-3/outputs/trace-live-model.json) |
| **P3-3** | CLOSED | 2026-12-26 | [completion report](evidence/phase-3/completion-report.md) section 4, P3-3: `test_genai_mapping.py`, `test_sample_stack.py`; [kill-proofs.md](evidence/phase-3/kill-proofs.md), K9 |
| **P3-4** | CLOSED | 2026-12-26 | [completion report](evidence/phase-3/completion-report.md) section 4, P3-4: `test_providers.py`, `test_sample_app.py`; live cases in [proof-live-model.json](evidence/phase-3/outputs/proof-live-model.json). Backlog: audit F2 (lone surrogate) |
| **P3-5** | CLOSED | 2026-12-26 | [completion report](evidence/phase-3/completion-report.md) section 4, P3-5: CI run 51851801195 (`309c483`); the runners have no Ollama |
| **P3-6** | CLOSED, with a condition | 2026-12-26 | [completion report](evidence/phase-3/completion-report.md) section 4, P3-6: [kill-proofs.md](evidence/phase-3/kill-proofs.md), K1 to K7; `test_retention.py`; `test_sample_stack.py`. Retention is 30 days (ADR-0019 D17). **Condition:** the redaction pattern gaps (audit F1) are fixed in Phase 4. **Hard rule until the redaction gaps (audit F1) are fixed: no non-public text may be captured. The capture allowlist may contain only the public-corpus sample project (`sample-rag`).** **Dated note, 2026-12-26:** the condition is met and the owner lifted the hard rule, with a caveat (owner decisions of Phase 4, below the table) |
| **P3-7** | CLOSED | 2026-12-26 | [completion report](evidence/phase-3/completion-report.md) section 4, P3-7: `test_sample_stack.py` |
| **P3-8** | CLOSED | 2026-12-26 | [completion report](evidence/phase-3/completion-report.md) section 4, P3-8: `corpus.json`, `questions.json`, `test_sample_corpus.py`. The owner reviewed the 20 reference answers and approved them as written (owner attestation) |
| **P3-9** | CLOSED | 2026-12-26 | [completion report](evidence/phase-3/completion-report.md) section 4, P3-9: `uv.lock`; `test_genai_mapping.py` |
| **P3-10** | CLOSED, with a recorded limit | 2026-12-26 | [completion report](evidence/phase-3/completion-report.md) section 4, P3-10: [proof-live-model.json](evidence/phase-3/outputs/proof-live-model.json) (HTTP 200 from inside the container). **Limit:** verified from clean containers and volumes; not tried on a freshly installed machine |
| **P3-11** | CLOSED | 2026-12-26 | [model-selection.md](evidence/phase-3/model-selection.md); [results.md](evidence/phase-3/p3-12/results.md) (filters F4 to F7). Chat model `qwen2.5:1.5b`, embedding model `nomic-embed-text:v1.5` |
| **P3-12** | ADDED and CLOSED | 2026-12-26 | [results.md](evidence/phase-3/p3-12/results.md), verdict PASS; criterion: [VM-REMEASUREMENT.md](phase-3/VM-REMEASUREMENT.md) section 5. Proposed by the builder (ADR-0019 D16). It answers the owner's P2-17 condition |

**Do not build:** multiple cloud providers, agents, tools, complex orchestration.

**Dated note, 2026-12-25 (builder; not a decision, every Phase 3 gate stays OPEN).** Evidence for P3-1 to P3-11: [completion report](evidence/phase-3/completion-report.md) section 4. Retention (P3-6) is 30 days. **Proposed gate P3-12:** VM memory of the core profile, and of the core and sample profiles together, re-measured with a sampler that proves it kept sampling and with the chosen model ([VM-REMEASUREMENT.md](phase-3/VM-REMEASUREMENT.md)). The owner decides whether the row is added.

**Dated note, 2026-12-26 (builder; not a decision, every Phase 3 gate stays OPEN).** The measurement for the proposed P3-12 gave PASS against its delegated criterion, and the chat model passed its remaining filters (P3-11): [results.md](evidence/phase-3/p3-12/results.md). The owner decides whether this meets the condition attached to P2-17.

**Dated note, 2026-12-26 (builder, under standing delegation; owner review pending). The hard rule of P3-6 is lifted for code from branch `phase-4/implementation` onwards.** The redaction gaps of audit F1 are fixed: every shape the audit named is removed, with a test per shape, seven kill proofs and a privacy matrix (50 shapes, ten output channels, no secret found; [redaction.md](phase-4/redaction.md), [kill-proofs.md](evidence/phase-4/kill-proofs.md)). Code from before that branch, `main` included until the merge, stays under the rule. Redaction is still best effort: redaction.md lists what it does not find. Gate P3-6 itself is unchanged. **Correction, 2026-12-26 (Phase 4 stage E):** "no secret found" was true for texts with one secret each. In one text with all 50 shapes, one secret stayed, because an unclosed quote took the opening quote of its neighbour. Fixed in `b080b3d`; now every ordered pair of shapes is tested with eight separators, and the matrix covers 16 channels with 0 secrets ([counts](evidence/phase-4/outputs/privacy-matrix.json)).

### Phase 4: Operational observability: latency, usage, cost and Grafana (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P4-1 | A sample workload visibly changes Grafana metrics | human-captured screenshot plus the query used |
| P4-2 | P50/P95/P99 are derived from histogram data, not averages labelled as percentiles | query review |
| P4-3 | Token usage is never fabricated: missing provider usage is `unknown`; values are `measured`, `estimated` or `unknown` | tests |
| P4-4 | Cost is reproducible from the saved pricing-catalog version; local Ollama provider spend reports zero while local compute is shown separately | tests |
| P4-5 | Label-cardinality review passes: no request IDs, trace IDs, prompt text, user IDs or arbitrary exception text as labels | review checklist and test |
| P4-6 | Stream length, consumer lag (backlog), oldest pending age and dead-letter count are visible (ADR-0004); operational alert rules exist for unavailability, queue growth, repeated worker failures and error spikes (thresholds TBD, Phase 4) | rule files; alert fire/clear test |
| P4-7 | Request summary and time-series APIs exist with bounded query windows; with PostgreSQL unavailable they return a clear 503 and do not report empty data as healthy (this is where the query-endpoint 503 is tested; P2-7 does not assert it) | API tests |
| P4-8 | Compose adds Prometheus, Grafana and any needed exporters (list TBD, Phase 4) | clean-start log |
| P4-9 | **Request-detail API (F-45):** returns, for one request, usage and cost each labelled `measured`, `estimated` or `unknown`; latency; model, prompt and retrieval version labels as carried by the event contract (plain labels from the event contract, **not registry entries**; the immutable registry arrives in Phase 6 and is not required here); the trace link (or "unavailable"); and captured content only when capture was on, already redacted. Unknown id returns 404; bounded and versioned | API tests including capture-off and unknown-value cases |
| P4-10 | Metric meanings and limitations are documented | documentation review |
| P4-11 | **Home-machine re-measurement with the observability profile** (ADR-0011 amendment): the core profile plus Prometheus, Grafana and the trace backend, with and without a local model loaded, same procedure as P2-17. The pass criterion is `TBD (Phase 4)` and is recorded before the measurement. If it fails, ADR-0011 is revisited before Phase 5 starts | new BASELINE_REPORT.md section, labelled `home`, with commands and real output |

#### Owner decisions on the Phase 4 gates

Decided by the project owner on 2026-12-26, not by the builder or the auditor. Phase verdict: **PASS WITH LIMITATIONS**. The limitations are in sections 10, 11 and 13 of the [completion report](evidence/phase-4/completion-report.md) and in section 6 of this file. The gate wording above is unchanged. An independent closing audit of `b1e4a74` found no S1 and one S2, a test that did not notice a missing statement timeout (F1); its report is not in the repository. F1 and the partial figures of F2 were fixed in `d4516fe`, with green CI (run 51975125687); the fixes were not audited again.

| Gate | Decision | Date | Evidence |
|---|---|---|---|
| **P4-1** | CLOSED by owner attestation | 2026-12-26 | The owner took and checked the Grafana screenshot and keeps it outside the repository, because it may show browser details. The builder has not seen it. Supporting: [proof-observability-live-model.json](evidence/phase-4/outputs/proof-observability-live-model.json) and the query in the [completion report](evidence/phase-4/completion-report.md) section 4 |
| **P4-2** | CLOSED | 2026-12-26 | `test_percentiles_come_from_histograms`; query review in [metrics.md](phase-4/metrics.md) |
| **P4-3** | CLOSED | 2026-12-26 | `test_a_count_is_measured_or_unknown_and_never_invented`; both proofs |
| **P4-4** | CLOSED | 2026-12-26 | `test_a_priced_call_is_exact_and_reproducible`, `test_released_catalogs_are_unchanged`; [local compute time after F2](evidence/phase-4/outputs/closeout-f2-figures.txt) |
| **P4-5** | CLOSED | 2026-12-26 | checklist in [metrics.md](phase-4/metrics.md); `test_only_the_expected_label_names_exist`, `test_no_submitted_value_reaches_a_metric` |
| **P4-6** | CLOSED, with a recorded limit | 2026-12-26 | `test_real_alerts_fire_and_clear`, `test_a_real_backlog_is_visible`. **Limit:** alerts are shown, not sent (ADR-0020 D22) |
| **P4-7** | CLOSED | 2026-12-26 | `test_without_postgres_the_answer_is_503_and_never_empty`; `test_a_locked_table_ends_in_a_time_out` with its [kill proof](evidence/phase-4/outputs/closeout-f1-kill-proof.txt) |
| **P4-8** | CLOSED | 2026-12-26 | [clean-start.txt](evidence/phase-4/outputs/clean-start.txt) |
| **P4-9** | CLOSED | 2026-12-26 | `test_a_project_never_sees_another`, `test_content_is_shown_only_while_the_project_may_capture`, `test_122_events_of_one_request_have_no_partial_totals` |
| **P4-10** | CLOSED | 2026-12-26 | [metrics.md](phase-4/metrics.md), [query-api.md](phase-4/query-api.md) |
| **P4-11** | CLOSED; the delegated criterion is ACCEPTED | 2026-12-26 | [results.md](evidence/phase-4/results.md), PASS; [criterion](phase-4/OBSERVABILITY-MEASUREMENT.md) section 5, committed before the first run; the closing audit recomputed the results. Tolerances: throughput at least 0.85 of the core profile with all services and 0.75 with the model as well; p95 at most 1.30 and 1.60 times. Results: 0.973 and 0.918; 1.041 and 1.109. The owner's message named 15 percent for throughput and 25 percent for latency; the results are inside those figures too. **Limit:** seconds of load on an idle laptop; it says nothing about hours of use |

**Owner decision, 2026-12-26: the hard rule of P3-6 is LIFTED** ("no non-public text may be captured"). It applies to code that has the redaction fix: this branch, and `main` after the merge. **Caveat:** unusual forms of secrets can still be stored ([redaction.md](phase-4/redaction.md), closing audit F5), so capture should be limited to text that the owner could afford to expose.

**Do not build:** comparison dashboard, quality claims, live detectors.

### Phase 5: Evaluation engine and human-validated groundedness (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P5-1 | Dataset format is versioned and hashed; development/calibration data is separated from held-out data | schema, hashes |
| P5-2 | Results are reproducible from dataset hash, model reference, prompt version and evaluator version | rerun comparison |
| P5-3 | Evaluators are independent components with a common contract; metrics and denominators are documented; failures and incomplete cases stay in denominators. **Each deterministic evaluator meets an accuracy bar on a labelled fixture; metric and bar TBD (Phase 5)** | tests, documentation |
| P5-4 | Claim-level groundedness preserves evidence, reports claim-extraction failures, and uses terminology limited to context support (no "hallucination score") | tests, documentation |
| P5-5 | **Repeat runs are supported** and recorded with seeds and sampling parameters (required by ADR-0005) | tests |
| P5-6 | **The judge's minimum accuracy is pre-registered and committed before the held-out set is scored**; the held-out file hash is in the record. Metric(s) and values TBD (Phase 5) | commit history and pre-registration file |
| P5-7 | Judge validation report: confusion matrix, precision, recall, F1, specificity, intervals where sample size allows, disagreement examples, limitations, actual sample size and class balance | report |
| P5-8 | **If the minimum is not met, the judge is flagged advisory**: the flag is present in the evaluation result contract and shown in Phase 5 reports (consumers in Phases 6 and 6A are tested by P6-13 and 6A-4) | tests |
| P5-9 | The judge being unavailable does not break deterministic evaluation | judge-off test |
| P5-10 | Single-annotator limitation is stated unless two annotators exist; no inter-annotator claim otherwise | report text |
| P5-11 | Judge output is schema-validated; structured-output failures are surfaced, not ignored | tests |
| P5-12 | **CLI foundation (F-47):** a `driftwatch` command with `health` (API and dependency readiness) and `eval run` (runs a dataset through the runner); stable exit codes (values TBD, Phase 5) | CLI tests |
| P5-13 | The annotation guide is written and committed before labelling starts | guide file, commit order |

#### Owner decisions on the Phase 5 gates

Decided by the project owner on 2026-12-27, not by the builder or the auditor. An independent audit of `40df43c` gave the verdict READY WITH LIMITATIONS: no S1, two S2 ([triage](evidence/phase-5/audit-triage.md)). The gate wording above is unchanged. The closures apply to the code after the fixes of F1 and F2. The requirements RD4, RD5, RG2 and G7 of the [RTM](phase-5/RTM.md) stay open until a person has labelled the claims.

| Gate | Decision | Date | Evidence or reason |
|---|---|---|---|
| **P5-1** | CLOSED | 2026-12-27 | `test_one_changed_character_is_refused`, `test_a_split_reads_its_own_file_only` |
| **P5-2** | CLOSED AS LIMITED | 2026-12-27 | It holds for the simulated model; with real models 2 of 15 cases varied in three evaluators. `test_two_runs_of_one_configuration_agree`; [live proof](evidence/phase-5/outputs/proof-evaluation-live-model.json) |
| **P5-3** | CLOSED | 2026-12-27 | `test_each_evaluator_meets_its_pre_registered_bar`; the pass marks are accepted as set ([bars](phase-5/EVALUATOR-BARS.md)) |
| **P5-4** | CLOSED | 2026-12-27 | `test_a_claim_keeps_its_evidence_and_not_its_text`, `test_a_failed_extraction_is_a_state_of_its_own` |
| **P5-5** | CLOSED | 2026-12-27 | `test_repeats_are_recorded_one_by_one`, `test_the_number_of_repeats_is_bounded` |
| **P5-6** | CLOSED | 2026-12-27 | Criterion `29ca025`, labels `1f3c417`, freeze `6e33e4e`, result `1bba7a5`; the minimums are accepted as set ([procedure](phase-5/JUDGE-VALIDATION.md)) |
| **P5-7** | OPEN | 2026-12-27 | The annotator is an AI. The [report](evidence/phase-5/results.md) exists; labels by a person do not |
| **P5-8** | CLOSED | 2026-12-27 | `test_the_advisory_flag_is_in_every_judge_result_and_in_the_summary` |
| **P5-9** | CLOSED | 2026-12-27 | `test_without_its_model_the_judge_costs_only_its_own_figure` |
| **P5-10** | OPEN | 2026-12-27 | The annotator is an AI. The limitation is stated in the [report](evidence/phase-5/results.md), section 4 |
| **P5-11** | CLOSED | 2026-12-27 | `test_every_provider_failure_is_a_result`; 15 injected failures in the stub proof |
| **P5-12** | CLOSED | 2026-12-27 | `test_the_codes_are_fixed`, `test_health_follows_the_readiness_of_the_api` |
| **P5-13** | CLOSED | 2026-12-27 | Guide `d4acaf3`, labels `1f3c417` |

**Do not build:** release blocking, benchmark leaderboard, live detectors.

### Phase 6: Prompt/model versioning, comparisons and CI release gate (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P6-1 | Prompt, model (with digest where available) and retrieval versions are immutable; changes create new versions | tests |
| P6-2 | Paired comparison preserves case pairing; records seeds, dataset hash, evaluator version and runtime | tests |
| P6-3 | Quality, cost and latency rules are independently testable; missing token/cost data follows the explicit policy, not zero | tests |
| P6-4 | The gate fails closed on incomplete, invalid, insufficient-sample, unknown-baseline or unverifiable-metadata runs | tests |
| P6-5 | **A/A test**: the gate run on a baseline against a repeat of itself does not report a policy regression above the tolerated false-fail rate (tolerance, repeats TBD, Phase 6) | A/A report |
| P6-6 | **Repeat runs** are used by the gate (N TBD, Phase 6) and recorded | decision artifact |
| P6-7 | **Uncertainty on paired differences** is reported for each gated metric (method and level TBD, Phase 6); resampling seeds are recorded | decision artifact |
| P6-8 | **Exit codes:** `driftwatch release check` returns stable, distinct codes for pass, policy regression, invalid/incomplete and **inconclusive** (codes TBD, Phase 6). Inconclusive is a non-pass outcome | tests, one per code |
| P6-9 | The same saved run yields the same decision under the same policy | repeat-decision test |
| P6-10 | A deliberately degraded prompt fails; a candidate within policy passes | `live-model` run on home; fixture variants in CI |
| P6-11 | JSON and Markdown decision artifacts contain identifiers, versions, deltas, intervals, thresholds, policy version, reason codes, failed cases, **A/A status and the repeat count** | artifact review |
| P6-12 | CI states clearly whether a gate result came from fixtures or a real model run; an example pipeline file is provided | CI output, example file |
| P6-13 | Judge-derived metrics are used for gating only if the validation record is passing and matches the judge identity (ADR-0006) | tests |
| P6-14 | **Comparison API (F-46):** returns, for one baseline/candidate comparison, paired deltas, intervals, A/A status, repeat count, advisory-judge status and the gate decision with reason codes; unknown id returns 404; bounded and versioned | API tests |

#### Owner decisions on the Phase 6 gates

Decided by the project owner on 2026-12-28 (second card), not by the builder or the auditor. An independent audit of `1df3e98` gave the verdict READY WITH LIMITATIONS: one S1, two S2 ([triage](phase-6/audit-triage.md)). The gate wording above is unchanged. The fixes after the audit were made and reviewed by the builder only; an independent re-check of the fixes of F1 and F2 runs in a separate session, and its result was not known when this was written. The owner's words are in the [completion report](evidence/phase-6/completion-report.md), section 15.

| Gate | Decision | Date | Evidence or reason |
|---|---|---|---|
| **P6-1** | OPEN | 2026-12-28 | Waits for the independent re-check of the F1 fix to be reported and triaged |
| **P6-2** | CLOSED | 2026-12-28 | Tests and saved runs ([RTM](phase-6/RTM.md), G2) |
| **P6-3** | CLOSED | 2026-12-28 | Tests ([RTM](phase-6/RTM.md), G3) |
| **P6-4** | CLOSED | 2026-12-28 | Tests, proof and kill proofs ([RTM](phase-6/RTM.md), G4) |
| **P6-5** | CLOSED AS LIMITED | 2026-12-28 | The model hardly varies, so the A/A test says little about quality ([results](evidence/phase-6/results-v2.md)) |
| **P6-6** | CLOSED AS LIMITED | 2026-12-28 | The model hardly varies, so the repeats say little about quality |
| **P6-7** | CLOSED | 2026-12-28 | Intervals and seed in every decision ([RTM](phase-6/RTM.md), G7) |
| **P6-8** | OPEN | 2026-12-28 | Waits for the independent re-check of the F2 fix to be reported and triaged |
| **P6-9** | CLOSED | 2026-12-28 | Repeated decisions with the same bytes ([RTM](phase-6/RTM.md), G9) |
| **P6-10** | OPEN (not met) | 2026-12-28 | No live run has shown the gate catching a worse prompt (tests 1 and 2: inconclusive, exit code 12) or passing a harmless one: the reworded prompt was pre-registered as benign; it was not harmless (it breaks q15 in every repeat) and was blocked, exit code 10. Next step: `P6-R9` in Phase 7 |
| **P6-11** | CLOSED | 2026-12-28 | Decision artifacts in JSON and Markdown ([RTM](phase-6/RTM.md), G11) |
| **P6-12** | CLOSED | 2026-12-28 | CI summary and example pipeline; the example has never run ([RTM](phase-6/RTM.md), G12) |
| **P6-13** | CLOSED | 2026-12-28 | Tests with four kinds of record; no judge ran ([RTM](phase-6/RTM.md), G13) |
| **P6-14** | CLOSED | 2026-12-28 | API tests and proof ([RTM](phase-6/RTM.md), G14) |

**Do not build:** automatic deployment or rollback, live detectors, UI.

### Phase 6A: Live detectors and basic alert model (v1; new)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| 6A-1 | Each detector's configuration records signal, window, baseline source and selection, minimum sample, method, parameters and version (all values TBD, Phase 6A) | configuration files and tests |
| 6A-2 | Latency detector detects an increase and stays quiet on a replay of baseline traffic; both outcomes are reported with counts. **The increase is created by 6A's own minimal fixture or replay injection (a replayed dataset with recorded durations scaled); it uses neither the Phase 7 scenario schema nor its runner** | `fixture` tests; `live-model` run on home limited to "quiet on real baseline traffic" |
| 6A-3 | Token-usage detector does the same for token usage (same 6A-owned replay injection), excludes `unknown` tokens and reports how many were excluded | tests |
| 6A-4 | Sampled quality detector evaluates a sample of requests that have captured content, reports sample size and evaluator version, and labels judge-derived output advisory when the judge has not passed validation | tests |
| 6A-5 | Every detector can return `insufficient_data` and `not_evaluable`; missing data is never reported as `ok` | tests |
| 6A-6 | Projects without content capture are `not_evaluable` for quality; no content is read | test |
| 6A-7 | Basic alerts store detector id/version, window, baseline reference, severity, fingerprint, `created_at` and **typed** evidence references (v1 types: request, trace, prompt/model/retrieval version IDs, detector evidence payload). The reference type is extensible so non-request evidence can be added additively (used by Phase 8); duplicates are suppressed while one is open | migration and API tests |
| 6A-8 | List and get alert APIs exist and are versioned | API tests |
| 6A-9 | The detector runner is not in the ingestion path; its placement is recorded (ADR) | design record |
| 6A-10 | Detector staleness is visible (heartbeat or last-run time) | test |
| 6A-11 | Compose runs the detector runner | clean-start log |

#### Owner decisions on the Phase 6A gates

Decided by the project owner on 2027-01-02, not by the builder or the auditor, after an independent audit of `2fc2016` (READY WITH LIMITATIONS: no S1, no S2) and the fixes of 2027-01-01, which were reviewed by the builder only. The gate wording above is unchanged. The judge takes no part: it is ADVISORY.

| Gate | Decision | Date | Evidence and limitations |
|---|---|---|---|
| **6A-1** | CLOSED | 2027-01-02 | Configuration files, tests; values set before the code |
| **6A-2** | CLOSED | 2027-01-02 | Increase: tests, proof, sweep. Quiet: replay, and 24 of 24 live windows ok without an alert (I2). Limitation: validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01 |
| **6A-3** | CLOSED | 2027-01-02 | Increase: tests, proof, sweep; `unknown` and `estimated` left out and counted. Live: 24 of 24 windows ok for each detector, but only 2 different patterns among them. Limitation: validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01 |
| **6A-4** | CLOSED AS LIMITED | 2027-01-02 | It compares words, not truth. Tests, proof, sweep; live 12 of 12 windows ok. It compares words, finds a large drop only, and rests on 40 questions of which q21 to q40 are drafts that nobody reviewed; the judge is off and ADVISORY. Limitation: validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01. With one of twelve seeds of the sweep it does not meet the criterion (5 false alerts of 1,000). Known limit 6A-R1 (owner, 2027-01-02): across 12 seeds the quality detector gave 0 to 5 false alerts per 1,000 no-fault windows; the pre-registered criterion allows 4; one seed gave 5; nothing was changed |
| **6A-5** | CLOSED | 2027-01-02 | Tests of every state, proof with every service down, and the database refuses an `ok` without a baseline |
| **6A-6** | CLOSED | 2027-01-02 | Statements recorded: none names the content; a database role that cannot read content is enough |
| **6A-7** | CLOSED | 2027-01-02 | Migration, store, suppression, references, kill of the runner at each step |
| **6A-8** | CLOSED | 2027-01-02 | Tests, proof, random queries |
| **6A-9** | CLOSED | 2027-01-02 | ADR-0023, still Proposed; test of the imports |
| **6A-10** | CLOSED | 2027-01-02 | Tests, proof, and live: stale 101.2 s after the stop, fresh 5.1 s after the start (I3). Limitation: validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01 |
| **6A-11** | CLOSED | 2027-01-02 | Starts with the stack without an error (proof, README steps). Profile measured: PASS, core (I1) |

**Do not build:** alert acknowledge/resolve/reopen, grouping, cooldown, evidence graph, investigation, UI.

### Phase 7: Failure-injection framework and detector benchmark (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P7-1 | Each scenario declares: ID and version, detector under test, fault type and severity, injection point and parameters, start/end or affected range, expected behaviour, ground-truth labels, seed and repeat count, and kind (`synthetic`, `fixture`, `live-model`) | scenario files and schema validation |
| P7-2 | Scenarios 1-6 (prompt regression, retrieval degradation, weaker model, groundedness regression, token/cost increase, latency increase) and 9 (no-fault control) are implemented; 7, 8, 10 are not (ADR-0003). A deterministic degraded-stub variant is labelled separately from a genuinely weaker local model | scenario list |
| P7-3 | The unit of analysis (request, window, or scenario) is defined before metrics are computed; denominators are not mixed | methodology document |
| P7-4 | Reports give TP, FP, TN, FN, precision, recall, F1, specificity, time-to-detect distribution, alert count per scenario and missed-scenario rate | benchmark report |
| P7-5 | Time-to-detect is measured from an explicit fault-start timestamp to the `created_at` of the first alert attributable to the fault (ADR-0002) | test and report |
| P7-6 | Calibration data and held-out benchmark data are separate; thresholds are never tuned on the held-out data | split records, commit order |
| P7-7 | Seeded runs are repeated; every seed and run is recorded; sample size and uncertainty are reported | report |
| P7-8 | At least one controlled failure is caught and at least one negative control demonstrates how false alarms are measured | report |
| P7-9 | False negatives and false positives are published, not hidden; a deliberately weak detector is reported as weak (test) | report, test |
| P7-10 | Synthetic/stub results are separated from real model-backed results | report structure |
| P7-11 | The scenario schema and runner need no change to host the Phase 8 scenarios | schema review |
| P7-12 | `driftwatch benchmark run` runs a scenario set and writes the report (F-33); stable exit codes (values TBD, Phase 7) | CLI tests |

#### Owner decisions on the Phase 7 gates

Decided by the project owner on 2027-01-02, not by the builder or the auditor, after an independent audit of `b262395` (READY WITH LIMITATIONS: no S1, no S2) and the fixes of 2027-01-01, which were reviewed by the builder only. The gate wording above is unchanged. The judge takes no part: it is ADVISORY.

| Gate | Decision | Date | Evidence and limitations |
|---|---|---|---|
| **P7-1** | CLOSED | 2027-01-02 | Schema, ten scenario files and the six example declarations; 1,600 hostile files refused or valid |
| **P7-2** | CLOSED AS LIMITED | 2027-01-02 | Scenario 3 exists only as a deterministic stub. Scenarios 1 to 6 and 9; 7, 8 and 10 refused. Scenario 3 exists only as a degraded stub, labelled synthetic |
| **P7-3** | CLOSED | 2027-01-02 | [methodology](benchmark-methodology.md), fixed before the first run; one unit in each table |
| **P7-4** | CLOSED | 2027-01-02 | [results](evidence/phase-7/results.md) and the report of each stored run |
| **P7-5** | CLOSED | 2027-01-02 | From the declared fault start to `created_at` of the first alert that belongs to the fault |
| **P7-6** | CLOSED AS LIMITED | 2027-01-02 | The recorded held-out set was started twice (P7-D24). Split files, freeze and ledger against the Git history. The fixture set was started twice; held out from this phase only. The freezes do not cover the code of detectors, runner and planner; a list of its hashes was made afterwards |
| **P7-7** | CLOSED AS LIMITED | 2027-01-02 | One live run of each fault. 20 repeats for each level of recorded and made-up data, every seed and run stored, intervals at 95 %. Live: one run of each fault, no interval |
| **P7-8** | CLOSED | 2027-01-02 | Faults found; no false alarm in the held-out runs without a fault: 80 fixture and 80 synthetic runs, and 80 fixture runs with a harmless change. Live, three faults found once each, and a quiet half hour |
| **P7-9** | CLOSED | 2027-01-02 | Missed prompts published: `degraded` 20 of 20 fixture runs, `degraded-2` 20 of 20 fixture runs, and only the first lowers groundedness. Every false alert published: three in fixture runs, one in synthetic runs. Four weak controls called weak |
| **P7-10** | CLOSED | 2027-01-02 | One kind in each file and table; fixture, synthetic and live results are never added up; three sums in the report were corrected after the audit |
| **P7-11** | CLOSED | 2027-01-02 | [schema review](phase-7/schema-review.md), a review on paper with example files; Phase 8 is not built |
| **P7-12** | CLOSED | 2027-01-02 | Exit codes 0, 3 and 20 to 23, tests of the command and `poe proof-benchmark` |

**Do not build:** leaderboard or superiority claims; ML scenarios.

### Phase 10A: v1 UI, three screens (v1; new)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| 10A-1 | Node toolchain pinned with lockfile; frontend lint, type, build and test run in CI (ADR-0013, Accepted 2026-12-18); contract-to-TypeScript generation works | CI run |
| 10A-2 | **Request detail** (consumes the P4-9 API): usage, cost, latency, model/prompt/retrieval versions, trace link, optional redacted content, measured/estimated/unknown shown distinctly | UI test |
| 10A-3 | **Comparison** (consumes the P6-14 API): baseline versus candidate with paired deltas, uncertainty, A/A status, advisory-judge status and the gate decision | UI test |
| 10A-4 | **Alerts:** read-only list with evidence references that open request detail | UI test |
| 10A-5 | A reviewer can navigate from an alert to its request detail and trace link | UI test and manual walkthrough |
| 10A-6 | Empty, loading and failed-backend states are honest; no invented data | UI tests |
| 10A-7 | Timestamps are time-zone-aware with UTC stored; pagination and bounded windows; the three screens meet **WCAG 2.2 level AA** (proposed standard, owner to confirm), including keyboard operation and contrast | tests, automated accessibility check (tool TBD, Phase 10A) and manual checklist |
| 10A-8 | Compose adds the frontend | clean-start log |
| 10A-9 | No infrastructure chart duplicates Grafana | review |

**Do not build:** other screens, alert actions, investigation, or new backend query endpoints (the UI consumes the APIs of F-45, F-46 and F-30; a missing field is a defect in those phases).

### Phase 11A: v1 hardening, load test and demo release (v1)

| ID | Acceptance criterion | Evidence |
|---|---|---|
| 11A-1 | Invalid tokens, malformed and oversized payloads, and rate limits are tested | test report |
| 11A-2 | PostgreSQL and Redis restarts with worker recovery are tested at scale, including the **Redis restart under load** from ADR-0004 with reconciliation | report |
| 11A-3 | Migrations verified from a clean database; retention and deletion of captured content verified; CORS and exposed ports reviewed | report |
| 11A-4 | Image tags and dependency lockfiles pinned; container health checks and deterministic startup order | compose file review |
| 11A-5 | Load test (matrix TBD, adjusted to the home machine) records ingestion requests/s, events accepted/s, events durably processed/s, API P50/P95/P99, worker duration, queue depth and oldest pending age, error and retry rates, dead letters, duplicate behaviour, drain time; machine, versions, payload, concurrency, duration and workers are published | load report with raw data |
| 11A-6 | "Accepted" is never reported as "processed"; reconciliation totals match | reconciliation table |
| 11A-7 | API throughput tests use synthetic events and are separated from end-to-end model tests | report structure |
| 11A-8 | Clean-start `docker compose up` works from documented prerequisites on the home machine; Windows and Ollama connectivity is documented and verified | clean-start log |
| 11A-9 | Seeded demo journey (roadmap Phase 11 §D steps 1-12) works without paid keys, using the v1 CLI (`health`, `eval run`, `release check`, `benchmark run`); at least one regression is detected, alerted and blocks a candidate, and the gate failure is shown **with its uncertainty interval** | demo run log |
| 11A-10 | A failure-benchmark report includes misses and false alarms | report |
| 11A-11 | README claims match evidence; limitations documented (no ML, no triage, no investigation, no benign control) | README review |
| 11A-12 | Demo recording shows a regression, an alert and a blocked release (recorded by the owner) | recording path, labelled "captured by owner" |
| 11A-13 | No known critical bug remains. **Critical means data loss, duplicate logical records or secret exposure** | defect list |
| 11A-14 | Documentation set exists: Windows setup and Ollama connectivity, troubleshooting guide, backup/export instructions for the demo database, API and SDK examples, dataset and metric definitions, benchmark and load-test methodology | documentation review |

### Phase 8: Classical-ML monitoring and delayed labels (v1.1)

Roadmap Phase 8 acceptance applies unchanged, plus the moved scenarios.

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P8-1 | One reproducible classifier with model artifact, training-data hash, feature schema and reference distributions | artifacts, hashes |
| P8-2 | PSI and KS pass known-value and edge-case tests; binning, smoothing, missing-value and multiple-testing handling are documented; KS is not applied to categorical data | tests, documentation |
| P8-3 | Prediction drift is reported separately from input drift | tests |
| P8-4 | Performance metrics appear only when labels exist, with coverage and delay shown; absent labels mean "unknown", never "unchanged" | tests |
| P8-5 | Scenarios run through the Phase 7 framework: stable baseline, harmful feature shift, benign feature shift, concept drift, data-quality failure, delayed/partial labels (ADR-0003); time-to-detect follows P7-5 and is measured to the first alert created under P8-8 | scenario results |
| P8-6 | A benign shift is not reported as an accuracy-degradation claim; one harmful and one benign case are both demonstrated | report |
| P8-7 | The ML path runs independently of the LLM pipeline | independent run |
| P8-8 | Phase 8 detections create alerts in the Phase 6A alert model, using typed evidence references for non-request evidence (feature name, window, reference-profile ID, prediction-observation IDs, label coverage). The extension is additive: 6A alerts, APIs and tests still pass; no lifecycle (Phase 9) | migration and API tests; 6A regression tests |

**Do not build:** automated retraining, feature store.

### Phase 11B: v1.1 packaging (v1.1)
| ID | Acceptance criterion | Evidence |
|---|---|---|
| 11B-1 | ML demo is runnable from the documented workflow (profile or job) without paid keys; docs explain each signal | demo log, docs |
| 11B-2 | README and limitations updated; claims match evidence | review |

### Phase 9: Alert lifecycle, evidence graph and investigation (v1.2)

Roadmap Phase 9 acceptance applies, building on the Phase 6A alert model (additive migrations; API versioning preserved).

| ID | Acceptance criterion | Evidence |
|---|---|---|
| P9-1 | Lifecycle (new, acknowledged, resolved), documented reopen behaviour and resolution notes with preserved history | tests |
| P9-2 | Deduplication, grouping and cooldown prevent alert storms | tests |
| P9-3 | Each alert links to detector, run/window, policy version, requests, trace IDs, prompt/model/retrieval versions and evaluator evidence; partial/missing evidence is tested | tests |
| P9-4 | Language says "possible contributor" where causality is unproven | UI/API text review |
| P9-5 | An ML alert (created under P8-8) links to affected feature, window and available labels in the investigation view | tests |

### Phase 10B: Remaining UI and CLI (v1.2)
| ID | Acceptance criterion | Evidence |
|---|---|---|
| 10B-1 | Overview, requests list, evaluations, release gates, investigation, ML drift and settings screens work against the real backend with honest states | UI tests |
| 10B-2 | CLI adds the remaining commands: dataset validation, comparison and report export (health, evaluation run, release check and benchmark run exist from v1: P5-12, P6-8, P7-12) | CLI tests |
| 10B-3 | A reviewer can navigate from an alert to evidence and representative requests | walkthrough |
| 10B-4 | No Grafana duplication | review |

### Phase 11C: v1.2 packaging (v1.2)
| ID | Acceptance criterion | Evidence |
|---|---|---|
| 11C-1 | Full demo journey including investigation; README and limitations updated | demo log, review |

## 3. Per-phase "do not build" summary

Phase 0 documentation only; 1 no business logic or frontend; 2 no judge, gate, UI, ML; 3 no multi-cloud or agents; 4 no comparison dashboard or quality claims; 5 no blocking or leaderboard; 6 no deployment automation; 6A no lifecycle or UI; 7 no superiority claims or ML scenarios; 10A no other screens; 8 no retraining.

## 4. Feature → primary phase (exactly one each)

| Feature | Primary phase | Supporting phases | Release |
|---|---|---|---|
| F-01 Versioned event contract and validation | 1 | 2 | v1 |
| F-02 Engineering foundation (settings, logging, harness) | 1 | all | v1 |
| F-03 CI for DriftWatch itself | 1 | 6, 10A, 11A | v1 |
| F-04 PostgreSQL schema and migrations | 2 | 3, 5, 6, 6A | v1 |
| F-05 Ingestion API | 2 | 11A | v1 |
| F-06 Redis Streams with AOF and no-trim policy | 2 | 4, 11A | v1 |
| F-07 Worker (idempotent, retry, recovery, dead letter) | 2 | 11A | v1 |
| F-08 Python SDK | 2 | 3 | v1 |
| F-09 Compose base stack | 2 | 3, 4, 6A, 10A, 11A | v1 |
| F-10 Provider interface, Ollama, stub | 3 | 5 | v1 |
| F-11 Sample RAG app | 3 | | v1 |
| F-12 OpenTelemetry and correlation | 3 | | v1 |
| F-13 Opt-in content capture and redaction | 3 | 6A, 11A | v1 |
| F-14 Prometheus metrics and operational alert rules | 4 | | v1 |
| F-15 Grafana dashboards | 4 | | v1 |
| F-16 Token and cost accounting | 4 | 6 | v1 |
| F-17 Request summary and time-series APIs | 4 | 10A | v1 |
| F-45 Request-detail API | 4 | 10A | v1 |
| F-18 Dataset system and evaluation runner | 5 | 6 | v1 |
| F-19 Deterministic evaluators | 5 | 6A | v1 |
| F-20 Claim-level groundedness evaluator | 5 | 6A | v1 |
| F-21 Local LLM judge | 5 | | v1 |
| F-22 Judge validation, pre-registered minimum, advisory flag | 5 | 6, 6A | v1 |
| F-23 Immutable version registry | 6 | | v1 |
| F-24 Paired comparison engine | 6 | 10A | v1 |
| F-25 Release policy, decision artifact, CLI | 6 | 10A | v1 |
| F-26 Gate rigour: A/A, repeats, uncertainty | 6 | 5, 10A | v1 |
| F-46 Comparison API | 6 | 10A | v1 |
| F-47 CLI foundation and `health` command (v1 CLI: health, eval run, release check, benchmark run) | 5 | 6, 7, 10B | v1 |
| F-27 Live latency detector | 6A | 7 | v1 |
| F-28 Live token-usage detector | 6A | 7 | v1 |
| F-29 Live sampled-quality detector | 6A | 7 | v1 |
| F-30 Basic alert model and API | 6A | 7, 8, 10A, 9 | v1 |
| F-31 Failure-injection framework | 7 | 8 | v1 |
| F-32 LLM-side scenario library | 7 | | v1 |
| F-33 Benchmark metrics and reports | 7 | 8, 11A | v1 |
| F-34 UI: request detail | 10A | | v1 |
| F-35 UI: comparison | 10A | | v1 |
| F-36 UI: alerts | 10A | | v1 |
| F-37 Reliability and security hardening | 11A | | v1 |
| F-38 Load test | 11A | | v1 |
| F-39 One-command demo, README, recording | 11A | | v1 |
| F-40 Reproducible classifier and reference profile | 8 | | v1.1 |
| F-41 PSI/KS monitoring | 8 | | v1.1 |
| F-42 Delayed labels and performance metrics | 8 | | v1.1 |
| F-43 ML benchmark scenarios and ML alerts in the 6A alert model | 8 | 7, 6A | v1.1 |
| F-44 v1.1 packaging | 11B | | v1.1 |
| F-50 Alert lifecycle, grouping, cooldown | 9 | | v1.2 |
| F-51 Evidence graph and investigation API | 9 | | v1.2 |
| F-52 Remaining UI screens | 10B | | v1.2 |
| F-53 Remaining CLI commands (dataset validation, comparison, report export) | 10B | | v1.2 |
| F-54 v1.2 packaging | 11C | | v1.2 |

Check: 42 v1 features (F-01 to F-39 and F-45 to F-47), 5 v1.1 features (F-40 to F-44), 5 v1.2 features (F-50 to F-54), 52 in total; each appears once above. IDs are stable labels, not an ordering: the release is given by the Release column. F-45 to F-47 were added during Phase 0 remediation (ADR-0016); F-48 and F-49 are unused.

## 5. Roadmap statements superseded by accepted ADRs

| Roadmap location | Replaced by |
|---|---|
| §0 success criteria and §8 checklist | PRODUCT_REQUIREMENTS.md §4-5 (ADR-0007) |
| §7 dependency table | section 1.2 of this file (ADR-0001, 0002, 0007) |
| Phase 2 §C "bounded retention/trim" | ADR-0004 |
| Phase 6 §C-D (no repeat/uncertainty) | ADR-0005 |
| Phase 5 §D / Phase 6 §C (judge without bar) | ADR-0006 |
| Phase 7 §B items 7, 8, 10 and time-to-detect wording | ADR-0003, ADR-0002 |
| Phase 11 §C (Compose introduced last) | ADR-0008 |
| Phase 1 frontend build and CI check 7 | ADR-0013 (moved to Phase 10A) |
| Phase 3 §B corpus wording ("small, fixed collection") | ADR-0014 (openly licensed technical documentation) |
| Phase 2 worker retry and dead-letter ("retry and backoff" as one counter for every failure) | ADR-0015 (a PostgreSQL outage does not consume the retry budget) |
| Phase 10 CLI list (all v1.2); UI screens with no owning API; Phase 7 as the source of detector injection; gate-protocol timing of measured values | ADR-0016 (F-45, F-46, F-47, 6A-7, P8-8, 6A replay injection, rule 5 exception) |
| Event attribute limits left open alongside the Phase 2 size limits (TBD register; roadmap §3.3) | ADR-0017 G1 (attribute ceiling fixed in Phase 1; event, batch and rate limits stay in Phase 2) |
| Phase 1 workstream 5 (domain types for evaluations, alerts and release decisions) | ADR-0017 G3 (deferred to Phases 5, 6 and 6A) |
| Phase 1 acceptance "Backend ... build from a clean checkout" (P1-2) | ADR-0017 G4 (`uv build --all-packages`, then clean install, import and a schema-in-wheel check) |
| §3.1 citations listed among the opt-in content fields | ADR-0017 addendum A3 (citations carry identifiers only and are not content) |
| Not a roadmap statement: the P1-11 phrase "The HTTP status mapping of the three states is `TBD (Phase 1)`" in section 2 of this file | ADR-0017 decision D12 (ready 200, degraded 200, not ready 503). Accepted 2026-12-20; the approval is recorded in the ADR's status line |
| Phase 1 workstream 9, integration test harness | ADR-0017 fifth addendum (deferred to Phase 2) |

## 6. TBD register (no values invented in Phase 0)

**Dated note, 2026-12-25 (builder).** The outcome of every row below whose target is Phase 3 or Phase 3 planning is in section 11 of the [Phase 3 completion report](evidence/phase-3/completion-report.md); its new rows are in section 12. One row was not done: the `fsync` guarantee under WSL2, proposed for Phase 11A.

**Dated note, 2026-12-26 (Phase 3 closeout).** The new rows named in section 12 of the completion report, and the findings of the Phase 3 closing audit, are now in the table below (audit F3). Two more record corrections:

- **Audit F9, verified.** [MODEL-SELECTION.md](phase-3/MODEL-SELECTION.md) section 1 says "it gets no further runs if it fails" only for `qwen2.5:7b`. The script applied this to every candidate that failed filter F2, so `granite4:3b` (GPU share 0.849) and `phi4-mini` (0.635) were not asked the questions either, and the output cites "procedure section 1" for them. The choice is unaffected: section 4 requires every filter to pass.
- **Audit F12, verified.** ADR-0011 decides the profile membership of the Collector and the sample application "with a measurement". The `sample` profile (D19) was built first (`1cca512`, `ad0cdb9`) and measured afterwards (`b002aa2`). The verdict is unaffected: condition R ran with all services of the built profile, and `docker-compose.yml` has not changed since the measurement.

**Dated note, 2026-12-27 (builder, Phase 5).** The outcome of every row below whose target is Phase 5 is in section 9 of the [Phase 5 completion report](evidence/phase-5/completion-report.md) and in [PLAN section 6](phase-5/PLAN.md); the rows themselves are unchanged. New rows are at the end of the table.

**Dated note, 2026-12-27 (after the independent audit of Phase 5).** The findings that are not fixed have rows `P5-F…` at the end of the table; `P5-HL` is the labelling by the owner. F20 (the double `verdict` and the class of a refused connection) keeps its two earlier rows. All findings and what became of them: [audit-triage.md](evidence/phase-5/audit-triage.md).

**Dated note, 2026-12-28 (after the independent audit of Phase 6).** The findings and what became of them: [audit-triage.md](phase-6/audit-triage.md). New rows `P6-F8` and `P6-R1` to `P6-R8` are at the end of the table. No gate of Phase 6 had been decided then.

**Dated note, 2026-12-28 (after the owner's second card).** The owner decided the gates of Phase 6 (table in section 2). New rows: `P6-R9`, the next step for P6-10, and `P6-R10`, a decision that is made. `P6-F8` and `P6-R1` to `P6-R8` stay as they are; for `P6-R8` an independent re-check of the fixes of F1 and F2 is running, and its result is not known here.

**Dated note, 2027-01-01 (owner decisions after the audit of Phases 6A and 7).** O1: P6-10 stays open, new row `P6-R11`. O4: the document check is made stronger (P6-D39 to P6-D41, owner review pending). No gate is changed by this note.

**Dated note, 2027-01-02 (owner decisions after the fixes of 2027-01-01).** The owner accepted P6-D39 to P6-D42. The gates of Phase 6 stay as they were: nine closed, P6-5 and P6-6 closed as limited, and open are P6-1, P6-8 and P6-10. P6-D26 to P6-D38 are not decided by this.

**Dated note, 2027-01-02 (owner decisions on Phase 6A).** Ten gates of Phase 6A are closed, and 6A-4 is closed as limited (table in section 2). `6A-R1` is a known limit. A6-D29 is accepted; A6-D1 to A6-D28 keep the state they have, and ADR-0023 stays Proposed.

**Dated note, 2027-01-02 (owner decisions on Phase 7).** Nine gates of Phase 7 are closed, and P7-2, P7-6 and P7-7 are closed as limited (table in section 2). `P7-R7` is a known limit, target Phase 7B (proposed). P7-D25 to P7-D29 are accepted; P7-D1 to P7-D24 keep the state they have, and ADR-0024 stays Proposed.

| Parameter | Set in |
|---|---|
| Python version, package manager, lint/type tools, contract format, migration tool | Phase 1: **closed 2026-12-20 by ADR-0017** (D1-D4, D7, D9) |
| HTTP status mapping of the readiness states ready / degraded / not ready (P1-11) | Phase 1: **closed 2026-12-20 by ADR-0017** (D12: 200 / 200 / 503) |
| Event size, batch size, rate limits; retry count, backoff, pending-idle time; size guard for the stream | **decided 2026-12-22, ADR-0018 D4, D6, D10, D12** (values as proposed in docs/phase-2/PLAN.md) |
| String size limits for content fields. Together with the event and batch limits above they MUST be set before any HTTP endpoint exists (ADR-0017 addendum A3) | **decided 2026-12-22, ADR-0018 D4** (a per-event byte limit bounds every string) |
| Explicit JSON nesting-depth cap, set together with the request body-size limit. Until then the threshold depends on the Python build (ADR-0017 second addendum) | **decided 2026-12-22, ADR-0018 D20** (32 levels) |
| Exception hook at the service entry point that sends uncaught exceptions through the redacting log pipeline (ADR-0017 third addendum) | **decided 2026-12-22, ADR-0018 D19** |
| Redis fsync policy and resulting loss window; load level for the restart test | **decided 2026-12-22, ADR-0018 D9**: the policy is fixed by the pre-registered measurement; the value is recorded in the ADR before dependent results. Load level: PLAN section 8.2. **Measured 2026-12-22: `appendfsync always`** (ADR-0018 addendum of 2026-12-22) |
| Worker async model; token configuration mechanism | **decided 2026-12-22, ADR-0018 D11 (synchronous) and D5 (hashed tokens in configuration)** |
| Outage backoff and dependency probe interval; safeguard for a message-specific failure that surfaces as a connection-type error (ADR-0015) | **decided 2026-12-22, ADR-0018 D12** |
| Pass criterion of the core-profile re-measurement (P2-17, ADR-0011); the WSL memory cap, whether to set it and its value (proposal in BASELINE_REPORT.md section 8.3) | WSL memory cap **decided 2026-12-22, ADR-0018 D28** (4 GB, applied). The P2-17 pass criterion stays open: P2-17 needs Ollama, deferred to Phase 3 (ADR-0018 D1). **Settled 2026-12-24:** the P2-17 pass criterion is recorded in docs/phase-2/P2-17-PROCEDURE.md, approved by the owner before any run (amendment A1 to C5 before the first measurement run). Measured 2026-12-25: INCONCLUSIVE (docs/evidence/phase-2/p2-17/results.md). P2-17 closed 2026-12-25 by owner risk acceptance (verdict INCONCLUSIVE; Phase 2 owner-decisions table) |
| Integration test harness, `tests/integration` (roadmap Phase 1 workstream 9; ADR-0017 fifth addendum) | **decided 2026-12-22, ADR-0018 D23** |
| Cap on the number of errors returned for one invalid payload, set together with the body-size limits (audit F18) | **decided 2026-12-22, ADR-0018 D20** (20 per event, in the API response) |
| Cap on the length of each individual string in log output (ADR-0017 sixth addendum) | **decided 2026-12-22, ADR-0018 D19** (2,048 characters) |
| Exceptions raised by unusual caller objects during log formatting are not caught: handle them, or keep this documented boundary (ADR-0017 sixth addendum) | **decided 2026-12-22, ADR-0018 D19** |
| `print` and handlers that a third-party library attaches itself bypass the redacting log pipeline (ADR-0017 third and eighth addenda) | **decided 2026-12-22, ADR-0018 D19** |
| One character policy for identifier-like string fields (`source_id`, `provider_name`, `model_id`, `model_version`, `prompt_id`, `prompt_version`, `retrieval_config_version`), including whether to move from a blocklist to an allowlist by Unicode category, and how it is enforced for users of the schema alone. Reason: the `source_id` blocklist cannot exclude every look-alike blank character (for example variation selectors, U+034F, U+3164), and the other fields accept the characters `source_id` now refuses (ADR-0017 A7) | **decided 2026-12-22, ADR-0018 D20: deferred to a later contract version** (a tighter rule is a major version); target Phase 11A at the latest |
| Cap on the number of top-level keys in one log record (S3; closing audit M7; ADR-0017 tenth addendum) | **decided 2026-12-22, ADR-0018 D19** (64) |
| python-dotenv is used through `dotenv.parser.parse_stream`, an undocumented interface, and is not a declared direct dependency (found while fixing M1). Options: declare it explicitly (needs owner approval) or replace the parser. The M1 tests must stay green on any upgrade (S3) | **decided 2026-12-22, ADR-0018 D24** (declare 1.2.4 as a direct dependency) |
| Tests for: `hide_input_in_errors`; the `RecursionError` catch of the allowlist; the copy that leaves the caller's record unchanged; the registry duplicate-code check (S3; closing audit M3; its lower-case `.env` line is covered by the M1 tests) | **decided 2026-12-22, ADR-0018 plan section 6**: written in Stage D |
| Console tracebacks have no cap on the length of a cause chain or the number of group members (S3; closing audit M6) | Phase 11A (moved 2026-12-22, ADR-0018: not on the ingestion path) |
| docs/CONTRACT.md, "Using the schema without the Python validator": say that such users accept a trailing newline on anchored patterns, for example `"p1\n"` (S3; closing audit M8) | Phase 11A (moved 2026-12-22, ADR-0018: not on the ingestion path) |
| `validate_object` can raise on a 5,000-digit integer or `Decimal("NaN")`, and shared references can take exponential time; no JSON parser produces these (S4; closing audit M10) | Phase 11A (moved 2026-12-22, ADR-0018: not on the ingestion path) |
| Phase 2 backlog, builder report section 11 (2026-12-23). NUL in an attribute value passes validation and PostgreSQL `jsonb` refuses it; the event is dead-lettered after five attempts and kept (S3). Refusing it at the API needs a contract change | Next contract version, Phase 11A at the latest (proposed target) |
| Phase 2 backlog, builder report. CONTRACT.md says reserved registry codes are produced by nothing yet; the API and worker now produce them (S3; a status label, not a guarantee) | Next registry version, Phase 11A at the latest (proposed target) |
| Phase 2 backlog, builder report. One Windows CI run of the unit tests failed once (run 51118116517) and was not reproduced; cause unknown (S4) | Phase 3: investigate if it recurs |
| Phase 2 backlog, builder report. Whether the host honours `fsync` for `appendfsync always` under WSL2 is unverified; the AOF-tail case is a simulation, not a power-loss test (S3) | Phase 11A (moved 2026-12-26 from Phase 3: it needs a real power cut) |
| Phase 2 backlog, builder report. Redis image licence (Redis 8 terms) not reviewed for this use; the image holds no Redis licence file (S3; owner decision, no legal advice here) | Owner, before any distribution (Phase 11) |
| Phase 2 backlog, builder report. `poe verify-wheel` import-checks only the core wheel; the API, ingest, SDK and worker wheels are built but not checked (S4) | Phase 3 |
| Phase 2 backlog, builder report. A restart scenario whose clients send during the Redis outage (scenario 4 shows the restart only through the worker's redeliveries) (S4) | Phase 3 test pass |
| Phase 2 backlog, builder report. The usage example is run against a mock transport, not against the stack (S4) | Phase 3 test pass |
| Phase 2 closing audit F3 (S3). `content` holds JSON `null`, not SQL NULL, in rows without captured content | **Done 2026-12-26, Phase 4 stage C** (ADR-0020 B1): migration 0003, and new rows store SQL NULL |
| Phase 2 closing audit F5 (S3). Limit comparisons are untested at the boundary: single event, per line, declared body, streamed body, rate | Phase 3 test pass |
| Phase 2 closing audit F6 (S3). Untested: the auth scheme check, the token length cap, SQLSTATE 57P03, and the dead-letter XACK (a dead-letter move that forgets XACK leaves a deleted entry in the pending list) | Phase 3 test pass |
| Phase 2 closing audit F7 (S3). The capture allowlist cannot be set through Compose, and an API and worker allowlist mismatch dead-letters accepted content events | Phase 3 |
| Phase 2 closing audit F9 (S4). SIGTERM is ignored during a PostgreSQL outage; the container is SIGKILLed (exit 137); no loss | Phase 3 |
| Phase 2 closing audit F10 (S4). The Redis-retry test asserts configuration, not behaviour; a refusal takes 2.0 s | Phase 3 |
| Phase 2 closing audit F11 (S4). The tags `redis:8.12.2` and `python:3.14.11-slim` now resolve to different digests than the pinned ones; define a refresh policy | Phase 3 |
| Phase 2 closing audit F12 (S4). `/metrics` and `/readyz` are unauthenticated, the server header is sent, and each `/readyz` pings Redis | Before any non-loopback deployment (Phase 11) |
| Phase 2 closing audit F13 (S4, accepted). A valid token for another project gets a different 401 body size (178 against 124 bytes); only a token holder can see it | Accepted, no target |
| Phase 2 closing audit F15 (S4, accepted; ADR-0018 D16). After a crash redelivery the `persisted` counter understates rows by the redelivered count | Accepted, no target |
| Phase 2 closing audit, not verified (S3). A dead-letter write that fails with a non-connection Redis error would crash the worker; SIGTERM during a mid-batch commit; an SQL-injection fuzz with quote characters in names; `appendfsync always` under WSL2 power loss; CI job logs are unreadable without login | Phase 3: done, except power loss, which is Phase 11A (updated 2026-12-26) |
| Phase 2 gate P2-17: the measurement procedure and pass criterion must be written and recorded BEFORE the run (BASELINE_REPORT section 8.3); Ollama installation (machine repair stage 5) is a prerequisite. Severity S2 for scheduling; P2-17 blocks the start of Phase 3 | Before Phase 3 planning. **Settled 2026-12-24:** procedure and criterion written and approved before the first run (docs/phase-2/P2-17-PROCEDURE.md); Ollama (0.40.25) present on the home laptop, and `qwen2.5:3b` pulled with the owner's approval on 2026-12-24. Measured 2026-12-25: INCONCLUSIVE. **Closed 2026-12-25 by owner risk acceptance (measurement verdict INCONCLUSIVE, not PASS)**; source: Phase 2 owner-decisions table above and the ADR-0011 addendum of 2026-12-25 |
| Phase 3 plan must include a VM-memory re-measurement with a fixed sampler and the chosen model, as an explicit gate or plan item, before the Phase 3 evaluation engine is declared complete (owner condition from P2-17, 2026-12-25) | Phase 3 planning. **Settled 2026-12-26** by gate P3-12 |
| Measurement script of gate P2-17 (S3, found 2026-12-25). The WSL VM sampler of `scripts/measure_p2_17.py` (one long-running `wsl -d docker-desktop` stream reading `/proc/meminfo` and `/proc/vmstat` at 1 s) stopped after zero or one sample in 12 of the 14 runs of 2026-12-25, leaving C6 and the VM out-of-memory part of C3 UNMEASURED there. Cause unknown: the same loop run alone gave one sample per second (docs/evidence/phase-2/p2-17/results.md section 3) | Phase 3 planning |
| Phase 2 F1 follow-up (S4, reported 2026-12-23). Redis error classes that reach the accept path unmapped and answer 500: see docs/evidence/phase-2/step-F2.md. An authentication error is answered 503 `queue_unavailable` | Owner decides; Phase 3 |
| Model choices; chunking and top-k defaults; corpus; content retention period; redaction patterns; trace backend | Phase 3 |
| Compose profile membership of the OTel Collector and of the sample app (ADR-0011 amendment, decided with a measurement) | Phase 3 |
| Phase 3 closing audit F1 (S3). Redaction misses common credential shapes: `DB_PASSWORD=`, `AWS_SECRET_ACCESS_KEY=`, `client_secret=`, `redis://:password@host`, PGP key blocks, and the body of PEM keys with `Proc-Type`/`DEK-Info` lines. Cause: `\b` does not match after an underscore, and `[^-]` stops at the first hyphen. **Hard rule until the redaction gaps (audit F1) are fixed: no non-public text may be captured. The capture allowlist may contain only the public-corpus sample project (`sample-rag`).** (condition of gate P3-6) | **Done 2026-12-26, Phase 4 stage B** (ADR-0020 B2); see the dated note after the Phase 3 gates |
| Phase 3 closing audit F2 (S3). A model answer with a lone surrogate gives an unhandled 500 `internal` and no event; `parse_answer` should treat it as a malformed answer | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B3): the answer is malformed, with 502 and error events; NUL likewise |
| Phase 3 closing audit F4 (S3). The VM memory measurement saved one summary per run, not the samples, so the lowest value cannot be recomputed | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B4): `measure_p4_11.py` writes every sample, and a test recomputes the figures from the files |
| Phase 3 closing audit F6 (S3). No unit or contract test fails when the Collector's removal of status text, or the retention filter that skips rows without content, is taken out (checked 2026-12-26; the integration suite was not run against these changes) | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B5): `test_the_collector_removes_texts_that_could_quote_content`, `test_the_statement_touches_only_old_rows_that_have_content`; kill proofs KE3 and KE4 |
| Phase 3 closing audit F7 (S4). The text of a caller's `tracestate` header reaches Jaeger | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B6): only `traceparent` is read |
| Phase 3 closing audit F8 (S4). A stalled sampler can be reported as `procedure failure: KeyError` instead of a sampler problem. The run is still invalid | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B7): the new script reports the sampler first. The Phase 3 script is unchanged |
| Phase 3 closing audit F10 (S4). Redaction runs on the API's event loop and can make an event larger than it was when its size was checked | **Done 2026-12-26, Phase 4 stage B** (ADR-0020 B8): checks run beside the event loop; the limit holds after redaction |
| Phase 3 closing audit F11 (S4). `reconcile` decides "balanced" from the counters only, so a missing dead-letter entry is not noticed | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B9): "balanced" also compares the dead-letter stream with its count |
| Phase 3 backlog, builder report (S3). Contract 1.0 has no field for top-k, similarity scores or the embedding model; they are in `attributes` or in the model fields of the `retrieval` event | Next contract version |
| Phase 3 backlog, builder report (S3). Retention does not cover captured content in dead-letter entries | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B10): content is removed after the same number of days, and at once for a project that may not capture |
| Phase 3 backlog, builder report, corrected 2026-12-26 (audit F5; S3). Captured content that makes the `request` event larger than 262,144 bytes: only that event is refused (`payload_too_large`), and the `retrieval` and `model_invocation` events are queued. All three are refused only when the whole batch is larger than 1,048,576 bytes (413). Default limits | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B11): the sample application sends the event without content, marked `content_omitted` |
| Phase 3 backlog, builder report (S3). The seeded questions are too easy to separate good embedding models; harder retrieval questions are needed | Phase 5, with the labels |
| Phase 3 backlog, builder report (S4). `all-minilm:l6-v2` refuses 1,200-character passages | Phase 5, when chunking changes |
| Histogram buckets; alert thresholds (queue, errors); pricing catalog entries; exporter list; alert delivery component | **Decided 2026-12-26** (ADR-0020 D1, D7, D22; PLAN sections 3.1 and 3.3): no exporters, no delivery component |
| Whether logs show `input_tokens`, `output_tokens` and `total_tokens`: an exact-name, integer-only exemption from redaction (ADR-0017 third addendum). The closing audit also measured over-redaction of ordinary names, among them `total_tokens`, `completion_tokens`, `tokens_per_second`, `tokenizer`, `records_not_found`, `seconds_needed`, `threads_needed`, `session_identifier`, `password_policy_ok` and `cookie_policy`; the rule is unchanged until this row is decided | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B13): seven exact names, whole numbers of 0 or more only; `tokens_per_second`, `tokenizer`, `session_identifier`, `password_policy_ok` and `cookie_policy` stay hidden (accepted) |
| A traceback frame name that starts with `<` is logged verbatim, so a synthetic `compile()` name can carry a path (S4; closing audit M9) | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B14): unknown forms are shown as `<other>` |
| Exception groups nested six deep lose the innermost cause in JSON output (S4; closing audit M11) | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B15): 20 levels |
| `extra={"_record": x}` gives `log_record_failed`; nothing leaks (S4; closing audit M12) | **Done 2026-12-26, Phase 4 stage E** (ADR-0020 B16): the name is dropped |
| Pass criterion of the observability-profile re-measurement (P4-11, ADR-0011) | **Decided 2026-12-26, before any run** (ADR-0020 B17): [OBSERVABILITY-MEASUREMENT.md](phase-4/OBSERVABILITY-MEASUREMENT.md). Measured the same day: [PASS](evidence/phase-4/results.md). The owner accepted the criterion and closed P4-11 on 2026-12-26 |
| Phase 4 backlog, builder report (S4). The six older image digests were not refreshed, although ADR-0019 D22 asks for it once per phase: Phase 4 could add only two images (ADR-0020 D24) | Phase 5, after the registry and contract task (owner decision 2026-12-26: D24 ratified; the digests were 1 to 7 weeks old) |
| Phase 4 backlog, builder report (S4). The error registry has no names for the failures of the query API: `not_found`, `database_unavailable`, `query_timeout`, `query_busy`. They are in a separate `error` field (ADR-0020 D18) | **FIRST Phase 5 task, before Phase 10A** (approved by the owner 2026-12-26): a new registry version with the four names (D18). Released 1.0 files are never edited |
| Phase 4 backlog, builder report (S4). Contract 1.0 cannot say that a producer estimated a token count, nor carry a cost that the provider billed (ADR-0020 D6) | **FIRST Phase 5 task, before Phase 10A** (approved by the owner 2026-12-26): contract 1.1, together with the registry version. Released 1.0 files are never edited |
| Phase 4 backlog, builder report (S4). The sample application answered one question with status 503 in a test run with several stacks at once; the reason was not recorded, and six further runs did not repeat it. The test now shows the answer | Phase 5: investigate if it recurs |
| Phase 4 backlog, builder report (S4). Operational alerts are shown in Prometheus and Grafana and sent to nobody; no source names a receiver (ADR-0020 D22) | **Moved 2026-12-28 to Phase 11A**; owner decides (Phase 6A PLAN, J3): the alerts of Phase 6A wait in the API too |
| Phase 4 backlog, builder report (S4). The limit of 20 queries per second is kept per API process, so several processes multiply it (ADR-0020 D17) | Phase 11A |
| Phase 4 closing audit F3 (S3). Secrets inside event `attributes` are stored as sent, in PostgreSQL and in the Redis file on disk, also for projects without content capture (28 of 28 test texts). The query API hides them in its answers. The contract calls attributes non-sensitive. Documented 2026-12-26 in redaction.md and the README | Phase 5: the owner decides between redacting on intake and stating it in the contract |
| Phase 4 closing audit F4 (S3). One project with 24 parallel 31-day queries made another project get `query_busy` for 9 of 18 cheap queries. Add a limit on running queries per project | Phase 11A |
| Phase 4 closing audit F5 (S3). Redaction misses session cookies, `Authorization: Token ...`, the key forms of GitLab, npm, Hugging Face and Google, `MASTER_KEY=`, and full-width or no-break-space separators. The list in redaction.md was completed 2026-12-26; the patterns are unchanged | Phase 5 |
| Phase 4 closing audit F6 (S3). RTM row T1 tests only the migration. Add a test that a new row without content stores SQL NULL | Phase 5 |
| Phase 4 closing audit F7 (S3). The local-only filter of `local_compute_ms` in the request detail had no test. Note of 2026-12-26: `test_a_paid_call_neither_adds_to_the_local_time_nor_hides_it` came with the fix of F2 and covers it | Phase 5: confirm and close |
| Phase 4 closing audit F8 (S4). An anonymous Grafana visitor can create short links | Phase 5 |
| Phase 4 closing audit F9 (S4). PLAN section 3.4 of Phase 4 says that no query reads the whole table; a 31-day summary did (0.12 s). Correct the wording | Phase 5 |
| Phase 4 closing audit F10 (S4, accepted; PLAN S13). The response time reveals that a request id of another project exists once it has about 1,000 events | Accepted, no target |
| Phase 4 closing audit F11 (S4). The README's `try_it.py`, saved in the repository, makes `poe check` fail on lint. `down` followed by `down --volumes` leaves one empty volume | Phase 5 |
| Phase 4 closing audit F13 (S4). The document check missed 5 of 8 altered numbers: in metrics.md, results.md, the baseline report, an alert threshold and the README. Extend it. Its real coverage is in the completion report, section 13 | Phase 5 |
| Phase 4 closing audit, not verified (S3). No vulnerability scan of the images was made | Phase 5 |
| Phase 4 closing audit, not verified (S3). Behaviour over days, and with several API processes | Phase 5; load with several processes is Phase 11A |
| Phase 4 closing audit, not verified (S3). Grafana in a real browser was not checked by the builder or the auditor; the owner attests the screenshot of P4-1 | Phase 5 |
| Phase 4 closing audit, not verified (S3). Kill proof KD5 (the statement itself separates projects) was not repeated by the audit | Phase 5 |
| Phase 4 closing audit, not verified (S3). The `content_omitted` path of the sample application is tested by unit tests only, not in a running stack | Phase 5 |
| Phase 4 closing audit, not verified (S3, accepted). The rule of at most two fix loops cannot be checked from the repository, because working steps between commits are not recorded | Accepted, no target |
| Owner decision 2026-12-26 (S3). The read access of ingestion tokens (ADR-0020 D16) is to be reconsidered and anonymous Grafana (D21) is to change before any shared or non-loopback deployment | Phase 11 |
| Owner decision 2026-12-26 (S4). Only the memory samples of the measurements are saved, not those of throughput and latency. Save the timing of every request in future measurements | Phase 5 |
| Owner decision 2026-12-26 (S4). The decisions B1 to B17 of Phase 4 lack a rejected alternative and a note on reversal each | Phase 5 |
| Judge accuracy metric(s), minimum values, minimum held-out size, interval rule; annotation guide; actual labelled counts | Phase 5 |
| Accuracy metric and bar for each deterministic evaluator (P5-3); CLI framework and CLI exit-code values (P5-12) | Phase 5 |
| Benchmark CLI exit-code values (P7-12) | Phase 7 |
| Accessibility check tool; owner confirmation of WCAG 2.2 AA (10A-7) | Phase 10A |
| A/A tolerance and repeats; N repeats; uncertainty method and level; minimum sample; policy thresholds; exit codes | Phase 6 |
| Detector windows, baselines, methods, parameters, sample rate, severity levels; runner placement; alert fingerprint fields | **Set 2026-12-28 under delegation, owner review pending** ([pre-registration](phase-6a/PREREGISTRATION.md) section 1; ADR-0023) |
| Compose profile membership of the detector runner (ADR-0011 amendment, decided with a measurement) | **Measured 2026-12-29, owner review pending:** PASS, core profile ([results](evidence/phase-6a/results.md) section 2) |
| Benchmark repeats, seeds, calibration/held-out split sizes, unit of analysis, severity grid; LLM-side benign-control decision | Phase 7 |
| ML dataset design, drift thresholds, binning, correction method | Phase 8 |
| Alert statuses, grouping and cooldown parameters | Phase 9 |
| Load matrix, durations, worker counts | Phase 11A |
| Repository visibility, default branch name | Phase 1: **decided 2026-12-20 by the owner**: public for now, `main` (ADR-0017, note of 2026-12-20) |
| Decide history clean-up (rewrite, or a fresh public repository with squashed history) | **Deferred by owner decision 2026-12-20**: the exposure already exists and a rewrite would not recall copies. Target: decide before the repository is first linked from a resume or application, and no later than Phase 11A |
| Phase 5 backlog, builder report (S2). The labels of the judge validation are made by an AI. The roadmap (Phase 5, D, items 4 and 5) and ADR-0006 ask for a person; until then the judge is ADVISORY | Owner: before any gate may rely on the judge (Phase 6) |
| Phase 5 backlog, builder report (S3). pgvector 1.0.0 exists; a new major version of the image needs a decision record | Phase 11A |
| Phase 5 backlog, builder report (S3). The judge accepted 2 of 15 held-out claims with an added negation, and it calls half of the contradictions `unsupported`. A better prompt or model needs new labelled held-out claims | Phase 6, if a judge is used there |
| Phase 5 backlog, builder report (S4). A judge output that names `verdict` twice is read with the last one. The schema excludes it, and no recorded output has it. The change needs a new evaluator version | With the next version of the judge |
| Phase 5 backlog, builder report (S4). With a time limit of 2 s or less, an Ollama that is not running is reported as `timeout` on Windows, not as `unavailable` | **Done 2026-12-28, Phase 6A stage B** (J4) |
| **P5-F5** (S3; independent audit of Phase 5, F5; builder). Pooled figures leave out the claims of a failed case, although evaluation.md says that they are counted | Phase 6 |
| **P5-F6** (S3; independent audit of Phase 5, F6; builder). `eval run --output` overwrites any existing file outside the dataset folder, held-out evidence included. Since the fix of F1, `poe check-held-out` detects an overwritten raw output; nothing prevents it | Phase 6 |
| **P5-F7** (S3; independent audit of Phase 5, F7; builder). Attributes named `authorization`, `cookie`, `secret_id`, `passwords`, `bearer` or `credit_card` are stored as sent if the value has no recognisable shape (D21; the owner decided on 2026-12-27 not to fix it now) | Phase 6 |
| **P5-F10** (S3; independent audit of Phase 5, F10; builder). The threshold of lexical similarity can change from 0.7 to 0.6 without a failing test | Phase 6 |
| **P5-F11** (S3; independent audit of Phase 5, F11; builder). The integration suite depends on test order: `test_s05` leaves an event in the queue, so `test_s03` (kill-after-commit) sees 99 instead of 100. A fault of the tests: no event is lost, all 100 are stored at the end | Phase 6 |
| **P5-F12** (S4; independent audit of Phase 5, F12; builder). The length limit of the judge output can be off by one without a failing test | Phase 7 |
| **P5-F13** (S4; independent audit of Phase 5, F13; builder). A question of stop words only gets answer relevance 1 for any answer | Phase 6 |
| **P5-F14** (S4; independent audit of Phase 5, F14; builder). Some httpx errors are neither mapped nor listed. Detail in the auditor's report, not in the repository | Phase 6 |
| **P5-F15** (S4; independent audit of Phase 5, F15; builder). The lexical evaluator needs about 12 s for one case at all limits together | Phase 7 |
| **P5-F19** (S4; independent audit of Phase 5, F19; owner). Commit `c9501fb` has a co-author trailer (a no-reply address), and the message of `c0a0c66` names a wrong old digest. Both commits stay as they are, history is not rewritten (owner, 2026-12-27) | Phase 11A, with the history clean-up |
| **P5-HL** (S2; independent audit of Phase 5, F18, and the owner's decision of 2026-12-27; owner). Human labels by the owner; re-run the judge once against them; then reconsider the ADVISORY status, the open gates P5-7 and P5-10 and the requirements RD4, RD5, RG2 and G7. Carries out the first Phase 5 row above | Owner-timed: after the whole project is built and before Phase 11A |
| **P6-F8** (S3, S4; independent audit of Phase 6, F8; owner). Audit S3/S4 findings not itemised in the fix prompt: owner to supply audit-report.md | Immediately after the fix run of 2026-12-28 |
| **P6-R1** (audit of Phase 6; builder). An A/A test with real variance in the answers (temperature above 0, or another runtime). With the present model an A/A test mostly tests the latency rules | Phase 7 |
| **P6-R2** (audit of Phase 6, D2 and K1; owner, builder). More reviewed questions: q21 to q40 are AI-drafted and reviewed by nobody, and 40 questions cannot show a small loss | Phase 7 |
| **P6-R3** (audit of Phase 6, K3; builder). The cost rule has never acted on live data: a local model costs 0 | With the first metered provider |
| **P6-R4** (builder). Not tested: a gate run with a paid provider, a gate run with the judge on | With the first metered provider; after P5-HL |
| **P6-R5** (builder). Not tested: two gate checks at the same time | Phase 11A |
| **P6-R6** (builder). A judge metric can gate only with labels made by a person; it depends on P5-HL | With P5-HL |
| **P6-R7** (builder). The owner role of the database can write a version, a run or a decision anew. Only a comparison with the listing in Git (`poe check-registry --expect`) finds it; nobody runs it on a schedule | Phase 11A |
| **P6-R8** (builder). The fixes after the audit of `1df3e98` (F1, F2, F3 and the five uncaught changes) were not audited independently | Owner: before P6-1 and P6-8 are decided |
| **P6-R9** (owner). P6-10 follow-up: pre-register and run retrieval-level degradation and a truly harmless candidate, with a metric shown to move under the degradation on a fixture first | Phase 7, the failure-injection benchmark |
| **P6-R10** (owner). The rule that a question which always fails only with the candidate blocks a release (decision O2 of the earlier card) is KEPT | Decided by the owner on 2026-12-28 |
| **P6-R11** (owner decision O1, 2027-01-01). P6-10 stays OPEN: safe, but underpowered at 40 questions. A larger question set. Facts from the audit: at a true loss of exactly 0.10 a regression is called about half the time however many questions are used; an 80 % chance needs about 80 to 120 questions at 0.15 and about 40 to 80 at 0.20; more repeats hardly help, because the spread lies between questions | Later, target v1.1 or Phase 11A, not scheduled |
| **6A-R1** (fix and close, 2027-01-01; S3; builder). With one of twelve seeds of the sweep the `quality` detector gives 5 false alerts of 1,000 windows without a change; the criterion allows 4 ([seed-sweep.md](evidence/fix-close-audit-2027-01/seed-sweep.md)). The detector is unchanged. Known limit 6A-R1 (owner, 2027-01-02): across 12 seeds the quality detector gave 0 to 5 false alerts per 1,000 no-fault windows; the pre-registered criterion allows 4; one seed gave 5; nothing was changed | **Known limit:** owner decision 2027-01-02. No detector and no threshold is changed |
| **6A-R2** (audit A-1; S3). Validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded | Stated as a limitation, not re-run: owner decision 2027-01-01 |
| **P7-R1** (Phase 7). A detector for prompt changes as small as those of Phase 6. Small prompt changes are not detected live | **Deferred to v1.1:** owner decision O3, 2027-01-01. The release gate is the tool for a changed prompt |
| **P7-R5** (Phase 7). There is no detector for failed requests: 47 of 6,023 live questions failed, and no rule reacts to that | **"Phase 7B: error-rate detector (proposed)"**, a small separate phase after the merges of Phases 6, 6A and 7 and before Phase 10A: owner decision O2, 2027-01-01. Not started |
| **P7-R7** (fix and close, 2027-01-01; builder). On Windows, two benchmarks that begin on the held-out split at the same moment: the second is refused, but sometimes with an unexpected "permission denied" and not with the explanation. Nothing is counted twice. To correct it, `ledger.py` changes, which needs the next list of pinned files. Known limit; Windows concurrent-benchmark refusal can carry the wrong error; nothing is counted twice; fix needs a pinned-file change; target Phase 7B (proposed) | **Phase 7B (proposed)**, where pinned files get a new version anyway: owner decision 2027-01-02. Nothing is changed now |
