# ADR-0005: Release gate must pass an A/A test, support repeat runs and report uncertainty

- **Status:** Accepted (amendment A5, approved by the project owner 2026-12-14)
- **Date:** 2026-12-14
- **Overrides:** docs/ROADMAP.md Phase 6 §B-D and acceptance gate
- **Affected phases:** 6 (primary), 5, 10A, 11A

## Context (reason for the amendment)

Phase 6 §C lists thresholds and a "Minimum completed sample count" (lines 611-615) and requires fail-closed behaviour on insufficient samples (line 618). It has no requirement for noise measurement, repeated runs or uncertainty. Repeat runs appear only as "Support ... where generation is non-deterministic" in Phase 5 (line 563). Phase 6's determinism criterion ("same saved run produces the same decision", line 656) covers the arithmetic, not run-to-run variation. Local small models on a laptop GPU are noisy, so a point-estimate gate would pass or fail on chance.

## Decision

1. **A/A test.** The release-gate engine must be exercised by comparing a baseline against a repeat of itself. The gate passes the A/A test only if it does not report a policy regression at more than the tolerated false-fail rate. The tolerance, number of A/A repeats and what counts as a repeat are **TBD (Phase 6)** and are fixed before candidate runs are judged.
2. **Repeat runs.** The evaluation runner and gate support N repeats per arm. N is **TBD (Phase 6)**. Seed, temperature and sampling parameters are recorded per run; where the runtime cannot guarantee determinism (for example GPU nondeterminism), the record says so.
3. **Uncertainty on paired differences.** For each gated metric the report includes the paired difference and an uncertainty interval, using case pairing (Phase 6 §B). The method and interval level are **TBD (Phase 6)**; a paired bootstrap is a candidate, not a decision. Any resampling seed is recorded so the decision is reproducible from the saved run.
4. **Decision states.** In addition to pass, policy regression and invalid/incomplete (roadmap line 635), the gate has an **inconclusive** state when the interval does not separate from the threshold. Inconclusive is **non-pass (fail closed)** with its own exit code. Exit code values are TBD (Phase 6).
5. A gate that has not passed its A/A test for the current evaluator, model and dataset combination must not be reported as trustworthy; the report states the A/A status.
6. Latency percentiles on a small sample carry the same interval reporting; a latency rule on too few samples is inconclusive.

## Alternatives rejected

- **Point-estimate thresholds only (roadmap as written).** Rejected: no way to tell regression from noise.
- **Fixed large N without an A/A test.** Rejected: N is useful only if the noise floor is measured.
- **Inconclusive treated as pass.** Rejected: contradicts the roadmap's fail-closed rule.

## Consequences

- Release checks take longer (repeat runs on local models). Cost is time on the home machine, not money.
- Policy files need fields for repeats, interval level and tolerance.
- The comparison screen (Phase 10A) must display intervals and the A/A status.

## Migration path

None (no existing code). Phase 5's repeat-run support becomes a prerequisite, not an option, for Phase 6.

## Affected phase gates

Phase 6 (new criteria P6-5 to P6-9), Phase 5 (repeat-run support required), Phase 10A (comparison screen), Phase 11A (demo gate failure must be shown with its uncertainty).
