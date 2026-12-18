# ADR-0016: Scope decisions recorded during Phase 0 remediation

- **Status:** Accepted, 2026-12-18. Approved by the project owner in conversation on that date, who asked that these decisions be recorded as an ADR (CLAUDE.md: approved changes to the roadmap are recorded in docs/ADR/).
- **Date:** 2026-12-18
- **Origin:** the remediation of audit defects D2, D3, D4, D6, D9 and D10 (docs/evidence/phase-0/completion-report.md, sections 4 and 9). Until now these decisions existed only in that report and in the gates.
- **Extends, does not supersede:** ADR-0002 (basic alert model), ADR-0003 (ML scenarios in Phase 8), ADR-0007 (release scoping). It overrides docs/ROADMAP.md only where stated below.
- **Affected phases:** 4, 5, 6, 6A, 7, 8, 10A, 10B
- **Affected gates:** P4-9, P5-12, P6-8, P6-14, 6A-2, 6A-3, 6A-7, P7-12, P8-5, P8-8, 10A-2, 10A-3, 10B-2, 11A-9, and PHASE_GATES section 1 rule 5

## Context

The independent audit of 2026-12-14 found gaps that could only be closed by scope decisions, not by rewording: a UI that needs APIs no feature owned (D4), detectors that depended on a framework built later (D2, D3), ML time-to-detect that had no alert to measure to (D9), a demo that needs CLI commands that were scheduled for v1.2 (D10), and a gate protocol that could not be followed for values that exist only after a measurement (D6).

## Decisions

1. **F-45, request-detail API (Phase 4).** One request: usage and cost each labelled `measured`, `estimated` or `unknown`, latency, model/prompt/retrieval version labels as carried by the event contract, trace link, and captured content only when capture was on and already redacted. Gate P4-9. Needed by the ADR-0007 request-detail screen.
2. **F-46, comparison API (Phase 6).** One baseline/candidate comparison: paired deltas, intervals, A/A status, repeat count, advisory-judge status, gate decision with reason codes. Gate P6-14. Needed by the ADR-0007 comparison screen. **Phase 10A adds no endpoints**: it consumes F-45, F-46 and F-30; a missing field is a defect in the owning phase.
3. **F-47, CLI foundation (Phase 5), and the v1 / v1.2 CLI split.** The v1 CLI is `health`, `eval run` (Phase 5, P5-12), `release check` (Phase 6, P6-8) and `benchmark run` (Phase 7, P7-12). v1.2 (Phase 10B, F-53) adds dataset validation, comparison and report export. This splits the roadmap's Phase 10 CLI list; the demo journey of Phase 11A uses only the v1 commands.
4. **Typed evidence references in the basic alert model (6A-7).** Alert evidence references are typed. The v1 types are request, trace, prompt/model/retrieval version IDs and detector evidence payload. The type set is extensible additively, so non-request evidence can be added later. This reads ADR-0002 item 2, which already lists a "detector evidence payload", as the extension point; ADR-0002's text is not edited.
5. **ML detections create alerts in the 6A alert model (P8-8, F-43).** Phase 8 detections create alerts in the Phase 6A model using typed non-request evidence (feature name, window, reference-profile ID, prediction-observation IDs, label coverage). The change is additive: 6A alerts, APIs and tests still pass; no lifecycle (that stays in Phase 9). Time-to-detect for Phase 8 scenarios follows P7-5 and is measured to the first alert created under P8-8 (P8-5).
6. **Phase 6A uses its own replay injection (6A-2, 6A-3).** The latency and token increases that 6A's detectors must detect are created by 6A's own minimal fixture or replay injection (a replayed dataset with recorded durations or token counts scaled). 6A uses neither the Phase 7 scenario schema nor its runner, so 6A has no dependency on Phase 7.
7. **Measured-value exception to gate-protocol rule 5.** Rule 5 requires every TBD to be fixed and recorded before the implementation that depends on it and before any dependent result is seen. A value that an accepted ADR says is chosen by measurement (the Redis fsync policy, ADR-0004; the local models, ADR-0010 item 7) is fixed by a recorded measurement step: the procedure and the selection criterion are written before the measurement runs, and the chosen value is recorded before dependent implementation. Changing a recorded value needs a new recorded decision, and earlier results are labelled as obtained under the old value.

## Alternatives rejected

| Decision | Alternative | Why rejected |
|---|---|---|
| 1, 2 | Leave the APIs implicit and let Phase 10A add whatever endpoints the screens need | No feature or gate owned them (audit D4); 10A would become unplanned backend work behind a "UI" phase |
| 1, 2 | Let the UI read PostgreSQL directly | Couples the UI to the schema, bypasses bounded and versioned APIs, and breaks the capture-off redaction guarantee |
| 3 | Put the whole CLI in v1.2 (roadmap Phase 10 as written) | The v1 demo journey (roadmap Phase 11 section D, steps 2, 7 and 12) needs health, evaluation, gate and benchmark commands |
| 3 | Give each phase its own ad-hoc entry point and unify later | Exit-code and output conventions would diverge and need rework |
| 4 | Request-only evidence references, widened by a breaking migration in Phase 8 | A breaking change to a versioned alert API in v1.1 |
| 5 | ML alerts only in Phase 9 (v1.2) | P8-5 and P8-6 measure time-to-detect to the first alert; without alerts they could not be measured |
| 5 | Define ML time-to-detect to the first detection record, without an alert | ADR-0002 already rejected that definition for the LLM side; two definitions would not be comparable |
| 6 | Use the Phase 7 injection framework in 6A | A forward dependency (6A is built before Phase 7) |
| 6 | Test the detectors only on live traffic | A fault cannot be injected at a known time, so true and false positives cannot be counted |
| 7 | Require every TBD fixed before any measurement | A value that only a measurement can produce (fsync policy, model choice) could never be fixed, so the rule could never be followed |
| 7 | Drop the rule for measured values | Allows choosing a value after seeing the result it is meant to be judged by |

## Consequences

- v1 contains two query APIs and a CLI foundation that the roadmap did not list as features (52 features in total: 42 v1, 5 v1.1, 5 v1.2). RISK_REGISTER R-13 (scope growth) applies.
- Phase 10A is a pure consumer of APIs; defects in those APIs are fixed in Phases 4, 6 and 6A.
- ADR-0002 keeps its text. Its evidence list is read as extensible; the owner may ask for an amendment note in ADR-0002 instead.

## Migration path

None (no existing code). Phase 8 extends the 6A alert tables by additive migrations; the 6A API is versioned (6A-8).
