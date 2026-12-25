# Phase 3 progress

## How to resume

Read this file, then docs/PHASE_GATES.md (Phase 3 gates and TBD register) and the ADRs. Work only on branch `phase-3/implementation`. Repeat the first check below. If it passes, finish the open Stage 0 items and start Stage A (docs/phase-3/PLAN.md and a Proposed ADR-0019). No Phase 3 code, plan or decision exists yet.

## State

| Item | Value |
|---|---|
| Stage | 0 (recon), **stopped at the first check** on 2026-12-25 |
| Base commit | `54c7cdf` (`main`) |
| Delegated decisions so far | none |
| Next action | The owner re-runs the failed CI job on `main`, or decides how to proceed |

## First check

| Condition | Result |
|---|---|
| `origin/main` contains the merge of `phase-2/p2-17` | yes (`54c7cdf`) |
| CI on `main` is green | **no**: run 51778237690, job `integration (linux)` failed in the step "Integration tests"; the other four jobs passed |

What is known about the failure:

- The merge commit has exactly the same files as `78ff3c0`, whose run 51777211216 passed. Since the last green `main` run (51388704672, `7c03b3a`), the only change outside docs/ is the added file `scripts/measure_p2_17.py`, which no integration test uses. This suggests an intermittent failure; it is not proven.
- The failing test is **unknown**. The public annotations hold only "Process completed with exit code 1", with no test name, and the job log needs a login. `tests/conftest.py` is meant to write an annotation for each failed test; why none appeared is also unknown.
- Run 51776050968 (`bdfb6b1`, a one-line documentation change) also failed. Its failing job was not read (public API rate limit), so whether the cause is the same is unknown.

## Stage 0 findings

| Item | Result |
|---|---|
| Unit tests | 863 passed (home, 2026-12-25) |
| Contract tests | 530 passed (home, 2026-12-25) |
| Integration tests | **NOT RUN**: the Docker engine was stopped, and it was not started because another project was using the GPU and most of the RAM |
| Versions | Git 2.56.1, uv 0.13.17, Docker client 29.10.2, Compose 5.8.1, Ollama 0.40.25 |
| Models present | `qwen2.5:3b` (`357c53fb659c`), `qwen2.5:7b` (`845dbda0ea48`) |
| Memory and disk | 15.2 GB RAM, 1.5 GB free at the check; 130 GB and 42 GB free on the two drives |
| Not checked | power state; whether Docker is runnable |

## Open issues

1. CI on `main` is red (above). It blocks every later stage.
2. Before Docker, model or measurement work: the other project's session must be finished, with no model loaded by it.
