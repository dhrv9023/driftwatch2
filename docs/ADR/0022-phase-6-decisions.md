# ADR-0022: Phase 6 decisions (version registry, paired comparison, release gate)

- **Status:** **Accepted by the owner** (2026-12-28; see the addendum of that date). Written on 2026-12-27 under standing delegation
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

## Addendum, 2026-12-28: accepted by the owner

The owner decided on 2026-12-28, after the independent audit of `1df3e98` (verdict READY WITH LIMITATIONS):

- **O4:** P6-D1 to P6-D25 and this ADR are accepted, and with them the values 3 repeats, at least 30 cases, a 95 % interval from 10,000 resamples, P95 at most 1.5 times the baseline and 5,000 ms, at most 0.01 USD per question, at most 5 % failed answers, groundedness at least 0.30.
- **O1:** P6-10: "Run a second test". A second, stronger, planned degradation is pre-registered before it runs. The first result, inconclusive, stays as test 1.
- **O2:** a question that fails in every repeat of the candidate but never in the baseline blocks a release, as a policy regression with its own reason code. One that also fails in every repeat of the baseline is listed and does not block. The rule needs at least 2 repeats.
- **O3:** the quality tolerance is 0.10 instead of 0.15, as a new pre-registration ([version 2](../phase-6/PREREGISTRATION-v2.md)). Old results keep the 0.15.

**No gate is closed by these decisions.**

### Decisions of the builder for the fixes, owner review pending

P6-D26 to P6-D37 are in [PLAN.md](../phase-6/PLAN.md) section 9.2. They change three statements above:

- "Versions are append only, by triggers in PostgreSQL and by the code": the application now also has a database role of its own without the right to change them (D26 to D29). **The owner role of the database can still rewrite a version; that is found only by comparing the registry with the digest in Git** (D30).
- "A decision is a pure function of a saved run, a policy and the judge record": a fourth input is the result of the verification against the registry and the store (D33).
- "The registry needs PostgreSQL; deciding on a saved run does not": every decision now needs it (D32). A committed decision can still be repeated without a database, from the verification that it holds.

Migration 0007 adds the table of the runs and makes the triggers fire always.

## Addendum, 2027-01-01: the document check and the source of the gate states

Written by the builder after the owner's decision O4. The text above is unchanged.

- **The last sentence of the decisions O1 to O4**, above, about the gates, tells of 2026-12-28 before the owner's second card. That card decided the gates; [PHASE_GATES](../PHASE_GATES.md) holds the states. Until this day the document check compared that sentence with a second, outdated map of gates. That map is gone, and the sentence is now recorded as a quotation with its date (P6-D40).
- P6-D39 to P6-D41 in [PLAN.md](../phase-6/PLAN.md) section 9.2 are **proposed, owner review pending**. They change the check of the documents only: no rule, threshold, policy or exit code of the release gate.

## Addendum, 2027-01-02: P6-D39 to P6-D42 accepted by the owner

The owner accepted P6-D39, P6-D40, P6-D41 and P6-D42 on 2027-01-02, the last one with the narrow exception of the secret scan for two public hashes. The line above that calls the first three proposed tells of 2027-01-01. P6-D26 to P6-D38 keep the state they had, and no gate of Phase 6 changes. Record: [PLAN.md](../phase-6/PLAN.md) section 11.
