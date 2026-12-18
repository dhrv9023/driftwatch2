# ADR-0013: Defer the Node/React toolchain to Phase 10A

- **Status:** Accepted, 2026-12-18. The project owner delegated this choice ("your choice whatever works fine") and approved it in conversation on that date.
- **Date:** 2026-12-14 (written); 2026-12-18 (accepted)
- **Overrides:** docs/ROADMAP.md Phase 1 acceptance ("Backend and frontend build from a clean checkout") and §5 minimum CI check 7 (frontend lint/type/build/test) until Phase 10A

## Context

The roadmap asks Phase 1 to produce a frontend build and CI checks, but the first UI work is in Phase 10 (now 10A, only three screens). Node is not installed on the office laptop (verified). A frontend skeleton built in Phase 1 would sit untested for most of the project.

## Decision

1. Phase 1 is **backend and contracts only**: Python tooling, lockfile, lint, type check, unit and schema tests, CI.
2. The Node toolchain, lockfile and frontend CI checks (lint, type, build, test) are introduced in **Phase 10A**, in the same phase as the first screens.
3. The event/API contract format must be language-neutral from Phase 1 (ADR-0009 item 7) so TypeScript types can be generated later.

## Alternatives rejected

- **Scaffold React in Phase 1 (roadmap as written):** unused, untested code and dependency drift for many phases.
- **Skip a frontend entirely:** conflicts with A7 (three screens in v1).

## Consequences

- Phase 1's gate is smaller. The roadmap's CI check 7 starts at Phase 10A.
- The risk that contract generation for TypeScript is awkward is found late; mitigated by choosing a language-neutral contract in Phase 1 and a contract-to-TypeScript spike at the start of Phase 10A (RISK_REGISTER R-14).

## Migration path

None (no existing code).
