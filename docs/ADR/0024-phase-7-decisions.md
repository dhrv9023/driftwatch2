# ADR-0024: Phase 7 decisions (failure injection, detector benchmark)

- **Status:** **Proposed.** Accepted under standing delegation, owner review pending. Written on 2027-01-01 before any code of the phase
- **Date:** 2027-01-01
- **Deciders:** the builder, under the owner's delegation for Phase 7
- **Affected gates:** P7-1 to P7-12

## Context

ADR-0002 defines time-to-detect by the `created_at` of an alert. ADR-0003 moves the ML scenarios to Phase 8 and asks for a schema that can host them unchanged. The gates leave the unit of analysis, the repeats, the splits, the levels and the exit codes to this phase. The detectors of Phase 6A are fixed and may not be tuned here.

## Decision

P7-D1 to P7-D18, each with the rejected alternative, are in [docs/phase-7/PLAN.md](../phase-7/PLAN.md) section 3. The values are in [PREREGISTRATION.md](../phase-7/PREREGISTRATION.md). The ones that later phases build on:

1. **The benchmark drives the production runner and alert store, unchanged** (D2), in a throwaway database (D4).
2. **Synthetic and fixture runs share one virtual clock with the alert store** (D3), so that time-to-detect comes from real alerts.
3. **The confusion matrix counts windows; time-to-detect and misses count scenario runs** (D6). Windows partly inside a fault are not scored, and are counted (D7).
4. **Registries are closed and extended by entries, not by fields** (D8). Phase 8 adds detectors, injection points and evidence types.
5. **Results are hashed files, not tables** (D5).
6. **The words that judge a detector are made from its numbers** (D15).

## Alternatives rejected

- Calling the detectors' pure function in a loop: it would leave out sampling, suppression and the alert itself.
- Counting alerts instead of windows: suppression would turn a lasting fault into misses.
- Labelling a window by its larger part: dilution, which is known behaviour, would count as an error.

## Consequences

- A benchmark run needs Docker.
- Time-to-detect cannot be shorter than what is left of a window plus the settling time.
- A changed result file whose hash was changed as well is found by the Git history only.

## Migration path

None: no table, contract, endpoint or setting changes.
