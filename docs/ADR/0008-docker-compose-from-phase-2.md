# ADR-0008: Introduce Docker Compose in Phase 2 and extend it each phase

- **Status:** Accepted (amendment A8, approved by the project owner 2026-12-14)
- **Date:** 2026-12-14
- **Overrides:** docs/roadmap.md Phase 11 §C (Compose first appears at the end)
- **Affected phases:** 2 (primary), 3, 4, 6A, 8, 10A, 11A-C

## Context (reason for the amendment)

The roadmap introduces Docker Compose only in Phase 11, yet Phase 2 already needs Redis and PostgreSQL and its integration tests must run against them. Leaving Compose to the end invites a late, unreliable assembly of services and hides Windows/Docker networking problems until the final phase (the roadmap itself flags this risk, line 243).

## Decision

1. A Compose definition is introduced in **Phase 2** and extended in each phase that adds a service. Each phase gate includes "the Compose stack starts from clean and passes its health checks".
2. Planned service introduction (subject to each phase's own planning):

| Phase | Services added to Compose |
|---|---|
| 2 | Redis (AOF, named volume), PostgreSQL (pgvector-capable image), API, worker |
| 3 | Sample RAG app, OpenTelemetry Collector, trace backend (Jaeger or equivalent, TBD Phase 3). Ollama stays on the host by default; an optional container profile is evaluated |
| 4 | Prometheus, Grafana, exporters and any alert-delivery component (TBD Phase 4) |
| 5-6 | No new long-running services; evaluation and release checks run as jobs/CLI |
| 6A | Detector runner (as a worker role or a separate service, TBD Phase 6A) |
| 8 | ML demo job/profile (v1.1) |
| 10A | Web frontend (Node toolchain enters here, ADR-0013) |
| 11A | Pinned image tags, health checks, deterministic start order, one-command demo |

3. Use Compose **profiles** so that the heavier services are optional on a 16 GB machine.
4. Image tags are pinned from the start (roadmap Phase 11 §A, CLAUDE.md "pin versions"); the versions are chosen in Phase 2, not here.
5. Compose files and configuration are created in Phase 2, **not** in Phase 0.
6. Docker is **not** required on the office laptop. Compose is verified on the home machine and, for service-container tests, in CI (ADR-0011).

## Alternatives rejected

- **Keep Compose for Phase 11 (roadmap as written).** Rejected: late integration risk.
- **Run Redis and PostgreSQL natively on Windows.** Rejected: `redis-server` is absent on the office laptop (verified), and native services would diverge from the Linux service containers used in CI. (An earlier draft also said Redis has no official native Windows build. The official page, redis.io "Install Redis on Windows", does not say that: it describes native support through Memurai, a partner product, and WSL2 for Redis itself. The claim could not be verified, so it is not used as a reason.)
- **Testcontainers only, no Compose until later.** Rejected as the sole approach: it does not exercise the multi-service demo topology. It may still be used inside tests (decided in Phase 2).

## Consequences

- Docker Desktop with WSL2 (or an approved alternative) becomes a Phase 2 setup blocker on the home machine (DEVELOPMENT_ENVIRONMENT.md).
- Compose configuration is a maintained artifact with tests, not a last-minute script.
- RAM pressure on the home machine is managed with profiles (RISK_REGISTER R-02).

## Migration path

None (no existing code). Phase 11's Compose work becomes "harden and pin", not "create".

## Affected phase gates

Phase 2 (criterion P2-8) and every later gate that adds a service; Phase 11A (hardening only).
