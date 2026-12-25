# ADR-0011: Two-machine development model (office authoring, home execution, hosted CI)

- **Status:** Accepted, 2026-12-18. Approved by the project owner in conversation on that date.
- **Date:** 2026-12-14 (written); 2026-12-18 (accepted)
- **Source:** project owner's answers on 2026-12-14: the office laptop is for writing code; testing and validation run on a home laptop.

## Context

| Machine | Role | Facts |
|---|---|---|
| Office laptop | Authoring | **Verified** by audit: Windows 11 Business, i5-6440HQ 4C/4T, 7.9 GB RAM, Intel HD 530, no WSL, no hypervisor feature active, no Python, Node, Docker, Redis, PostgreSQL or Ollama. Git 2.56.1 present, identity unset |
| Home laptop | Execution and validation | **VERIFIED 2026-12-18** (docs/BASELINE_REPORT.md sections 8.2 and 8.3): Ryzen 5 8645HS, 15.2 GB RAM, RTX 2050 4096 MiB VRAM, Docker Desktop 4.101.0 on WSL2, Ollama 0.40.19. At the time of the original decision this row was user-stated and UNVERIFIED |
| GitHub-hosted CI | Automated checks | Not yet created. Repository is created by the project owner; Claude cannot create it (the GitHub connector failed to connect in the audit session and `gh` is absent) |

## Decision

1. **Office laptop:** editing, Git, and review. It does **not** need Docker, Redis, PostgreSQL or Ollama. Python for local lint/unit runs is **optional** and depends on company policy (UNVERIFIED); if absent, CI is the feedback loop.
2. **Home laptop:** all execution that needs services or a model: Compose stack, integration tests, live-model runs, judge validation, benchmarks and load tests. Its environment is audited with the same read-only commands used in this audit before Phase 2 begins (done 2026-12-18; see the amendment below).
3. **Hosted CI:** lint, type checks, unit and contract tests, integration tests with service containers, migration checks and image builds. It never claims live inference (roadmap line 1018). Repository visibility (and hence Actions billing treatment) is **TBD**, decided by the owner (Phase 1).
4. **Source of truth and sync:** Git via the GitHub repository. No work product lives only on one laptop.
5. **Evidence labelling:** every test or benchmark result states its executing machine (`office`, `home`, `ci`) and kind (`stub`, `fixture`, `live-model`). Performance and latency numbers come from the home machine only, with its hardware recorded.
6. **No secrets in the repository.** Any token for pushing or CI is managed by the owner outside the repository.

## Alternatives rejected

- **Everything on the office laptop:** rejected on measured facts: 7.9 GB RAM (0.8 GB free at probe), no GPU, virtualization features not active.
- **Rented cloud development machine:** rejected: cost, and the project must be reproducible locally.
- **Docker-less WSL-native services as the main path:** kept only as a fallback if Docker Desktop cannot be used on the home machine, because Compose is a v1 deliverable.

## Consequences

- A two-machine workflow risks configuration drift. Mitigation: lockfiles, pinned images, and a documented environment audit command set on both machines.
- Feedback for the office laptop is slower (push, then CI or home run).
- The home laptop is a single point of failure for validation (RISK_REGISTER R-03).

## Migration path

None. Setup steps are in docs/DEVELOPMENT_ENVIRONMENT.md and are not executed in Phase 0.

## Amendment of 2026-12-18: core profile by default, measured on the home laptop

Approved by the project owner in conversation on 2026-12-18, together with the acceptance of this ADR. The original decision above is unchanged; this amendment adds to it.

### Evidence (docs/BASELINE_REPORT.md sections 8.2 and 8.3; machine `home`, kind: measurement, not a test)

| Measurement | Result |
|---|---|
| Host | 15.2 GB RAM, Ryzen 5 8645HS (6 cores, 12 threads), RTX 2050 with 4096 MiB VRAM, Docker Desktop 4.101.0 on WSL2; WSL VM limit 7.376 GiB (no `.wslconfig` cap) |
| Redis 8.12.2 and PostgreSQL (`pgvector/pgvector:0.8.7-pg17`) idle for 2 minutes | containers: about 6 MiB and 33 MiB, about 39 MiB together; the cost is the VM, with a working set of 2.1 GB (apps open) to 3.3 GB (browser closed), 3.7 GB seen in one discarded sample |
| Host free RAM with those two containers running | apps open: 1.99 GB; browser closed, editor open: 3.30 GB |
| Same, with `qwen2.5:3b` (Q4_K_M) loaded | apps open: **0.89 GB**; browser closed: **1.90 GB**. The model used 2154 MiB of VRAM, 100% on GPU |
| Docker to host Ollama | HTTP 200 from a container via `host.docker.internal:11434` with Ollama bound to `127.0.0.1` only; no setting changed |
| Disk | Docker data on E: (13.0 GiB free); Ubuntu distro and Ollama models on C: (25.6 GiB free); the three pulled images total about 948 MB |
| Not measured | API, worker, Prometheus, Grafana, trace backend, OTel Collector, sample app, detector runner, frontend (none exist yet); a state with the editor closed; any period longer than 2 minutes. All figures are single samples. Five unrelated `supabase_*` containers (about 250 MiB) were running and are included |

### Decisions added

1. **Core profile by default.** The default Compose profile is Redis, PostgreSQL (pgvector), the API and the worker.
2. **Optional profiles.** Prometheus, Grafana, the trace backend and the frontend are optional Compose profiles, started only when needed. Profile membership for the other later services (OTel Collector, sample app, detector runner) is `TBD`, decided in the phase that introduces each one, with a measurement.
3. **Stub provider is the development default.** Day-to-day development and tests use the deterministic stub provider (ADR-0010 item 3). Ollama remains the default runtime for any live-model run (CLAUDE.md). Results stay labelled `stub`, `fixture` or `live-model`.
4. **Live-model runs are scheduled with other workloads stopped:** browser closed, other projects' containers stopped, optional profiles off. Basis: with the model loaded, free RAM was 0.89 GB with apps open and 1.90 GB with the browser closed.
5. **Mandatory re-measurement gates.** The home laptop is re-measured at the end of Phase 2 (core services built; PHASE_GATES P2-17) and at the end of Phase 4 (observability profile added; P4-11), with the procedure of BASELINE_REPORT.md section 8.3 written before each run. The pass criterion for each is `TBD` and is recorded before the measurement is taken. **If a gate fails, this ADR is revisited** (a further amendment, or a superseding ADR) before the next phase starts.

A WSL memory cap (proposed in BASELINE_REPORT.md section 8.3) is **not** decided here; it remains a proposal for the owner.

### Consequences of the amendment

- On the measured evidence the home laptop can host the core profile plus a 3B model today; it is **not shown** to host the full v1 stack. That claim cannot be made until the two re-measurements pass.
- Developers (and CI) rarely need a live model, which keeps the home laptop's scarce RAM for the services.
- Two measurement gates add work at the end of Phases 2 and 4.

## Addendum of 2026-12-25: outcome of the Phase 2 re-measurement (P2-17)

This addendum records an outcome. It changes none of the decisions above.

- **Measurement.** P2-17 was measured on the home laptop on 2026-12-24 and 2026-12-25 under docs/phase-2/P2-17-PROCEDURE.md, whose pass criterion the owner approved before any run (one amendment, A1 for item C5, before the first measurement run; not edited afterwards). Results: docs/evidence/phase-2/p2-17/results.md.
- **Verdict: INCONCLUSIVE** (not PASS, not FAIL). No criterion item failed. B throughput (C8) was inconclusive because the noise of the no-model runs exceeded its tolerance. WSL VM headroom (C6) and the VM out-of-memory part of C3 were unmeasured in most runs because the measurement script's VM sampler failed (cause unknown).
- **Decision 5 did not trigger.** "If a gate fails, this ADR is revisited" applies to a failed gate; the criterion did not fail.
- **Owner decision, 2026-12-25.** The owner closed P2-17 **by risk acceptance**, accepting the unmeasured memory items and the inconclusive B-throughput item for reasons recorded as the owner's (no event lost and reconciliation balanced in every condition; no 5xx or 429; readiness always ready; zero container restarts and zero out-of-memory kills; host memory headroom held; condition C within tolerance on throughput, p95 latency and drain; the VM's memory peak measured from Windows about 2.4 GB of 4 GB). The gate decision is in docs/PHASE_GATES.md, Phase 2 owner decisions.
- **Condition for Phase 3.** The Phase 3 plan must include a VM-memory re-measurement with a fixed sampler and the chosen model, as an explicit gate or plan item, before the Phase 3 evaluation engine is declared complete.
- **What this does not show.** The first consequence of the amendment above said that hosting the stack could not be claimed "until the two re-measurements pass". P2-17 did not pass; it was closed by risk acceptance. The core profile beside `qwen2.5:3b` is supported by the measured items, not by a PASS, and VM headroom with a model loaded remains unmeasured for most runs.
- **Model choice.** The informational `qwen2.5:7b` runs (throughput and latency about three times worse than without a model; the model was split between GPU and CPU) are an input to the Phase 3 model choice (P3-11), not a result of this gate.
