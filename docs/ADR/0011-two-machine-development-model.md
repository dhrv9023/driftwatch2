# ADR-0011: Two-machine development model (office authoring, home execution, hosted CI)

- **Status:** Proposed (pending project-owner approval of Phase 0)
- **Date:** 2026-12-14
- **Source:** project owner's answers on 2026-12-14: the office laptop is for writing code; testing and validation run on a home laptop.

## Context

| Machine | Role | Facts |
|---|---|---|
| Office laptop | Authoring | **Verified** by audit: Windows 11 Business, i5-6440HQ 4C/4T, 7.9 GB RAM, Intel HD 530, no WSL, no hypervisor feature active, no Python, Node, Docker, Redis, PostgreSQL or Ollama. Git 2.56.1 present, identity unset |
| Home laptop | Execution and validation | **User-stated, UNVERIFIED:** RTX 2050 with 4 GB VRAM, 16 GB RAM, 512 GB SSD. Nothing about its software has been audited |
| GitHub-hosted CI | Automated checks | Not yet created. Repository is created by the project owner; Claude cannot create it (the GitHub connector failed to connect in the audit session and `gh` is absent) |

## Decision

1. **Office laptop:** editing, Git, and review. It does **not** need Docker, Redis, PostgreSQL or Ollama. Python for local lint/unit runs is **optional** and depends on company policy (UNVERIFIED); if absent, CI is the feedback loop.
2. **Home laptop:** all execution that needs services or a model: Compose stack, integration tests, live-model runs, judge validation, benchmarks and load tests. Its environment is audited with the same read-only commands used in this audit before Phase 2 begins.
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
