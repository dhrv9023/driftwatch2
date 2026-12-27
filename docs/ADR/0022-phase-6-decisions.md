# ADR-0022: Phase 6 decisions (version registry, paired comparison, release gate)

- **Status:** **Proposed.** Accepted under standing delegation, owner review pending
- **Date:** 2026-12-27
- **Deciders:** the builder, under the owner's delegation for Phase 6
- **Affected gates:** P6-1 to P6-14

## Context

Phase 6 decides whether a new prompt, model or retrieval configuration may replace a known one. ADR-0005 asks for an A/A test, repeats, intervals and an inconclusive state, and leaves their values to this phase. ADR-0006 forbids gating on a judge without a passing validation, and the judge is ADVISORY. ADR-0016 adds the comparison API and fixes the list of commands.

## Decision

The decisions P6-D1 to P6-D25, each with the rejected alternative, the reason, the consequence and the reversal, are in [docs/phase-6/PLAN.md](../phase-6/PLAN.md) section 3. The values are in [PREREGISTRATION.md](../phase-6/PREREGISTRATION.md), committed before the code. The ones that later phases build on:

1. **Versions are append only**, by triggers in PostgreSQL and by the code (D1 to D4). A release is a registered set of one prompt, one model and one retrieval version.
2. **A decision is a pure function** of a saved run, a policy and the judge record (D8, D20). The same inputs give the same id and the same bytes.
3. **Cases are paired, not repeats** (D10), with a percentile bootstrap over cases (D11).
4. **Each rule can answer "inconclusive"** (D12), and the gate only passes if every rule passes (D13).
5. **Every check compares the baseline with itself as well** (D14).
6. **Exit codes** 0, 10, 11, 12 (D18).
7. **Judge metrics are shown and never gated** without a passing record labelled by a person (D23).

## Alternatives rejected

- Point thresholds alone: ADR-0005.
- One score over all metrics: hides which one failed (ADR-0021 D13).
- A version number chosen by the caller: allows a changed content under an old name.

## Consequences

- With 40 cases the gate can only prove that a change is small if "small" is about 0.15. A smaller tolerance needs more cases, not a better formula.
- `reference_correctness` applies to too few reviewed cases to be gated by default; it is shown.
- A check takes three arms times the repeats.
- The registry needs PostgreSQL; deciding on a saved run does not.

## Migration path

Migration 0006 adds two tables and one trigger function and changes nothing that exists.
