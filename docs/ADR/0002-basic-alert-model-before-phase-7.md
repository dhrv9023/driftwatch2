# ADR-0002: Basic alert model ahead of Phase 7

- **Status:** Accepted (amendment A2, approved by the project owner 2026-12-14)
- **Date:** 2026-12-14
- **Overrides:** docs/roadmap.md §7 rows 7 and 9; Phase 9 scope
- **Affected phases:** Phase 6A (primary), 7, 9, 10A

## Context (reason for the amendment)

Phase 7 defines time-to-detect as "fault start to first valid alert" (line 708), but the alert model first appears in Phase 9 (line 808). The §7 dependency table makes this circular: Phase 7 depends on Phases 5-6, while Phase 9 depends on "Phases 4-8", which includes Phase 7. Phase 4 alerts are infrastructure rules and cannot satisfy the definition.

## Decision

1. Build a **basic alert model** in Phase 6A, before Phase 7.
2. **In scope (v1):**
   - An alert record created by a detector, carrying: detector id and version, window, baseline reference, severity (levels TBD, Phase 6A), a deduplication fingerprint, `created_at`, and evidence references (request IDs, trace IDs, prompt/model/retrieval version IDs, detector evidence payload).
   - Suppression of duplicate alerts with the same fingerprint while one is open, so "alert count per scenario" (Phase 7) is meaningful.
   - Read APIs: list and get by id.
3. **Out of scope (moved to Phase 9, v1.2):** acknowledge/resolve/reopen transitions, grouping, cooldown rules, resolution notes, the evidence graph and the investigation API.
4. Time-to-detect is measured from an explicit fault-start timestamp to the `created_at` of the first alert attributable to the injected fault.
5. Phase 4 Prometheus operational alerts remain a separate mechanism for infrastructure.

> **Author's assumption, to confirm at Phase 6A planning:** the amendment says "basic alert model" without a boundary. The boundary above (including duplicate suppression, excluding lifecycle transitions) is my proposal. It is the smallest set that makes Phase 7 metrics well-defined.

## Alternatives rejected

- **Define time-to-detect as time to first detector event, with no alert.** Rejected by the project owner in favour of this amendment.
- **Move all of Phase 9 before Phase 7.** Rejected: it pulls root-cause investigation into v1 and conflicts with ADR-0007.
- **Swap Phases 7 and 9.** Rejected: Phase 9 depends on Phase 7 results, so the cycle remains.

## Consequences

- One additional table family and API surface in v1. The v1 alerts screen (Phase 10A) is read-only.
- Alerts cannot be acknowledged or resolved until v1.2; the demo shows detection and evidence, not triage workflow.
- Phase 9 becomes an extension of an existing model rather than a new one, which lowers its risk.

## Migration path

None required (no existing code). Phase 9 extends the Phase 6A tables via additive migrations; the Phase 6A API shape must be treated as versioned so Phase 9 does not break it.

## Affected phase gates

6A (alert criteria), 7 (time-to-detect definition), 9 (scope reduced to lifecycle, grouping, evidence graph, investigation), 10A (alerts screen).
