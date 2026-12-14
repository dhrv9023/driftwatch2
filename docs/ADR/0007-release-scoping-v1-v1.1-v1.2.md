# ADR-0007: Release scoping: v1, v1.1, v1.2

- **Status:** Accepted (amendment A7, approved by the project owner 2026-12-14)
- **Date:** 2026-12-14
- **Overrides:** docs/roadmap.md §0 v1 success criteria, §7 table, §8 done checklist, Phases 8-11 release assignment
- **Affected phases:** all; new phase labels 6A, 10A, 10B, 11A, 11B, 11C

## Context (reason for the amendment)

The roadmap's v1 includes every phase through 11. The project owner wants a credible, defensible first release that can be finished and demonstrated, with the classical-ML pipeline and the full UI added later. The development hardware (an office laptop for writing code and a home laptop for execution, ADR-0011) makes the full roadmap a long single release.

## Decision

| Release | Contents |
|---|---|
| **v1** | Phases 0-7, plus Phase 6A (ADR-0001, ADR-0002), **three UI screens** (request detail, comparison, alerts; Phase 10A), v1 hardening, **load test** and **demo** (Phase 11A) |
| **v1.1** | Phase 8 (classical-ML monitoring, delayed labels, the scenarios moved by ADR-0003), packaged by Phase 11B |
| **v1.2** | Phase 9 (alert lifecycle, evidence graph, root-cause investigation), Phase 10B (remaining UI screens and CLI), packaged by Phase 11C |

Phase labels: the roadmap's phase numbers are preserved so existing references stay valid. New work uses suffix letters instead of renumbering. Phase 10 is split into 10A (v1 screens) and 10B (rest). Phase 11 is split into 11A, 11B and 11C (hardening, load test and demo per release).

The v1 success criteria and the v1 "done" checklist are rewritten in docs/PRODUCT_REQUIREMENTS.md. Because accepted ADRs override the roadmap (CLAUDE.md), docs/roadmap.md is **not edited**.

The three v1 screens are read-only with respect to alerts: request detail (usage, versions, trace link, optional redacted content), comparison (baseline against candidate with paired deltas, uncertainty and gate decision), alerts (list and evidence references).

## Alternatives rejected

- **Ship the roadmap's full v1.** Rejected by the owner for scope and risk.
- **Drop the UI from v1.** Rejected: the owner wants three screens, and a demo benefits from them.
- **Renumber phases.** Rejected: it would invalidate every roadmap cross-reference and every ADR citation.

## Consequences

- v1 has no classical-ML capability, no alert triage workflow and no investigation view. The README must say so.
- Roadmap §0 criteria 8 and 9 and the corresponding checklist items are rescoped (see PRODUCT_REQUIREMENTS.md).
- Demo steps 7-12 stay in v1; step 13 (classical-ML demo) moves to v1.1.

## Migration path

None (no existing code). When v1.1 and v1.2 begin, each starts with its own Prompt A reconnaissance (roadmap §6).

## Affected phase gates

Every phase gate is restated in docs/PHASE_GATES.md with its release. Phase 11 criteria are split three ways.
