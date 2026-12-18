# ADR-0003: Classical-ML benchmark scenarios move to Phase 8

- **Status:** Accepted (amendment A3, approved by the project owner 2026-12-14)
- **Date:** 2026-12-14
- **Overrides:** docs/ROADMAP.md Phase 7 §B items 7, 8, 10; §8 checklist item on benign input shift
- **Affected phases:** 7, 8

## Context (reason for the amendment)

Phase 7 §B lists three scenarios that need machinery built only in Phase 8:

- Item 7, input distribution shift (line 691), needs feature-level drift detection (PSI/KS, Phase 8 §B).
- Item 8, benign input shift (line 692), needs the same detectors plus a performance comparison.
- Item 10, missing/delayed labels (line 694), needs delayed-label ingestion (Phase 8 §C).

The §7 table says Phase 7 depends on Phases 5-6 only, and that Phase 8 is "independent of LLM eval".

## Decision

1. Scenarios 7, 8 and 10 are executed and reported in **Phase 8**, using the Phase 7 scenario schema and runner.
2. Phase 7 keeps scenarios 1-6 (LLM-side faults) and scenario 9 (the no-fault control for the live LLM detectors).
3. Phase 8 adds its own stable-baseline control, as already listed in Phase 8 §D.
4. Phase 7's metric definitions and experimental hygiene rules apply unchanged to Phase 8 scenarios.

> **Author's assumption, to confirm:** I classified items 7, 8 and 10 as "classical ML benchmark scenarios" because each depends on Phase 8 deliverables. If you intended a different set, say so before Phase 7 planning.

## Alternatives rejected

- **Keep them in Phase 7 and pull Phase 8 forward.** Rejected: it conflicts with ADR-0007 (classical ML is v1.1).
- **Keep them in Phase 7 as LLM-side equivalents.** Not adopted by this amendment. Whether to add an LLM-side benign-change control (for example a paraphrase of questions) is an open point for Phase 7 planning, not decided here.

## Consequences

- **v1 has no benign-shift negative control** beyond the no-fault control. This is a known gap, recorded in PRODUCT_REQUIREMENTS.md and RISK_REGISTER.md (R-12).
- The roadmap §8 checklist item "A benign input shift is tested" moves to v1.1.
- Phase 7 is smaller and has no dependency on scikit-learn.

## Migration path

None required. The scenario schema must be generic enough that Phase 8 scenarios do not require a schema change (a Phase 7 acceptance criterion).

## Affected phase gates

Phase 7 (scenario list reduced) and Phase 8 (scenario list extended, benign-shift control added to its gate).
