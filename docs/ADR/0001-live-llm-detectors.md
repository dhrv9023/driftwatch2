# ADR-0001: Live LLM detectors (quality, latency, token usage) before the failure benchmark

- **Status:** Accepted (amendment A1, approved by the project owner 2026-12-14)
- **Date:** 2026-12-14
- **Overrides:** docs/ROADMAP.md §2.2 "Detection engine", §7 dependency table, Phase 7 prerequisites
- **Affected phases:** new Phase 6A (primary); Phases 3, 5, 7, 11A

## Context (reason for the amendment)

The Phase 0 audit found that no phase builds detectors for quality, latency or token changes on live LLM traffic:

- §2.2 (line 107) promises a "Detection engine: LLM/RAG regression rules", and §2.3 lists `packages/detection`, but no phase has a workstream that builds it.
- Phase 4 alerts cover only infrastructure (service down, queue growth, worker failures, error-rate spikes; line 484). Phase 4 also says "Do not build ... model-quality claims" (line 509).
- Phase 5 evaluates a fixed dataset offline. Phase 6 gates a fixed set. Neither watches live traffic.
- Phase 7 lists a "Detector under test" per scenario (line 674) but its deliverables are a runner and harness, not detectors.
- Phase 11 demo steps 8-9 (lines 958-959) require a quality regression to be observed and alerted. Nothing earlier produces that.

Without this amendment the product's stated differentiator (Phase 7) would benchmark detectors that do not exist.

## Decision

1. Add **Phase 6A (Live detectors and basic alert model)** after Phase 6 and before Phase 7.
2. Phase 6A builds three detectors over data already persisted by Phases 2-4:
   - **Sampled quality detector:** evaluates a sample of live requests with the Phase 5 evaluators and compares against a baseline.
   - **Latency detector:** detects a shift in the latency distribution against a baseline.
   - **Token-usage detector:** detects a shift in input/output token usage against a baseline.
3. Every detector must declare, in a versioned and recorded configuration: signal, window definition, baseline definition (source and selection rule), minimum sample, method, parameters and detector version. **All numeric values are TBD and are set in Phase 6A** (not in this ADR).
4. Every detector must be able to report four distinct states: `ok`, `detected`, `insufficient_data`, `not_evaluable` (names indicative). Missing data is never reported as healthy.
5. **Content capture** is enabled explicitly, per project, for the **sample app only**, and only where the quality detector needs it. Default stays off (CLAUDE.md, roadmap principle 11). A project without capture yields `not_evaluable` for the quality detector.
6. Unknown token counts and unknown durations are excluded and counted, never treated as zero (roadmap §3.1, Phase 4).
7. The quality detector may use the LLM judge only if the judge has passed its pre-registered minimum accuracy (ADR-0006). Otherwise judge-based output is labelled **advisory**; deterministic evaluators continue to work.
8. Detector output feeds the basic alert model (ADR-0002). Detectors and Prometheus operational alerts (Phase 4) stay separate: Prometheus covers infrastructure, detectors cover model behaviour.

## Alternatives rejected

- **Prometheus alert rules for latency and token drift.** Rejected: the comparison is against a per-version baseline with a minimum-sample rule, and the alert must link to request-level evidence, which roadmap principle 6 keeps out of Prometheus. Prometheus remains the tool for infrastructure alerts.
- **Defer detectors to Phase 9.** Rejected: Phase 7 would have nothing to benchmark.
- **Evaluate every live request.** Rejected: judge inference on the target hardware is slow (UNVERIFIED, to be measured in Phase 3/5); sampling is explicit and reported.
- **Content-free proxy signals only (for example retrieval score).** Rejected as the sole quality signal because they do not measure groundedness. They may supplement it; that choice is made in Phase 6A.

## Consequences

- v1 scope grows by one phase; the Phase 7 benchmark becomes meaningful.
- Raw prompts, responses and retrieved passages are stored for the sample app. Retention and redaction are required (retention period TBD, Phase 3).
- Sampled evaluation is an estimate, not ground truth; every quality result carries sample size and evaluator version.
- Judge inference competes for the home machine's GPU/CPU during live runs (RISK_REGISTER R-04).

## Migration path

No implementation exists, so nothing is migrated. The roadmap §7 table is superseded by the phase order in docs/PHASE_GATES.md. Phase 7's prerequisites become Phases 5, 6 and 6A.

## Affected phase gates

New gate 6A. Phase 3 gains an explicit "content capture on for sample app" criterion. Phase 5 gains the judge-advisory flag. Phase 7 now requires working detectors and alerts. Phase 11A demo steps 8-9 depend on 6A.
