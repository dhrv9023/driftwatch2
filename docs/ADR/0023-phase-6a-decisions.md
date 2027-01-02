# ADR-0023: Phase 6A decisions (live detectors, basic alert model)

- **Status:** **Proposed.** Accepted under standing delegation, owner review pending. Written on 2026-12-28 before any code of the phase
- **Date:** 2026-12-28
- **Deciders:** the builder, under the owner's delegation for Phase 6A
- **Affected gates:** 6A-1 to 6A-11

## Context

ADR-0001 asks for three live detectors and leaves every value to this phase. ADR-0002 asks for alerts without a lifecycle, and for duplicates to be suppressed "while one is open", without saying what open means. ADR-0006 forbids a decision by an unvalidated judge. ADR-0011 leaves the Compose profile of the runner to a measurement.

## Decision

A6-D1 to A6-D28, each with the rejected alternative, are in [docs/phase-6a/PLAN.md](../phase-6a/PLAN.md) section 3. The values are in [PREREGISTRATION.md](../phase-6a/PREREGISTRATION.md). The ones that later phases build on:

1. **The runner is a service of its own** that reads PostgreSQL only (D25). It is not in the ingestion path and has no access to Redis.
2. **The baseline is a period that an operator declares** (D5). It never moves with the traffic.
3. **Missing data is never `ok`** (D4), and it does not end an alert (D18).
4. **An alert is open until a later window of the same detector and baseline is `ok`** (D18). This is computed from the detections; there is no state to change. Phase 9 can add one beside it.
5. **Detections and alerts are append only** and hashed as whole records (D20, D21), in a schema of their own (D2).
6. **References are typed, from a closed list that a later phase widens** (D22).
7. **The judge never decides in version 1** (D14).

## Alternatives rejected

- A rolling baseline: a fault that lasts becomes normal.
- Detection inside the worker: it would put model behaviour checks into the path that must never lose an event.
- Suppression by a time span: the number of alerts would measure the length of the span.

## Consequences

- Nothing is detected until somebody declares a baseline.
- Traffic below about eight requests a minute gives `insufficient_data` with the first configuration.
- A change in the slowest few percent alone is not detected.
- PostgreSQL gets four rows for each project and window, and nothing removes them yet.

## Migration path

Migration 0008 adds the schema `detection` and changes nothing that exists. Reverting it loses detections, alerts and baselines.

## Addendum, 2027-01-01: after the independent audit

The status stays **Proposed**. Nothing above is changed.

- **Owner decisions.** O2: no detector for failed requests exists in v1 until a proposed Phase 7B, a small phase of its own after the merges and before Phase 10A. O3: small prompt changes are not detected live, deferred to v1.1; the live detectors catch large faults only.
- **A6-D29** (proposed, owner review pending; [PLAN](../phase-6a/PLAN.md) section 12): the sweep is shown with twelve seeds. With one of them the `quality` detector misses the criterion by one false alert. No value of a detector was changed.

## Addendum, 2027-01-02: A6-D29 accepted by the owner

The owner accepted **A6-D29** on 2027-01-02. The line above that calls it proposed tells of 2027-01-01. The finding `6A-R1` is recorded as a known limit: no value of a detector changes. This record as a whole stays **Proposed**, and A6-D1 to A6-D28 keep the state they have. Record: [PLAN](../phase-6a/PLAN.md) section 13.
