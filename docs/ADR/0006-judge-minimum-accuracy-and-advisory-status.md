# ADR-0006: Fix the judge's minimum accuracy before held-out testing; below it the judge is advisory

- **Status:** Accepted (amendment A6, approved by the project owner 2026-12-14)
- **Date:** 2026-12-14
- **Overrides:** docs/ROADMAP.md Phase 5 §D, Phase 6 §C
- **Affected phases:** 5 (primary), 6, 6A, 10A

## Context (reason for the amendment)

Phase 5 §D requires a held-out human-labelled set and reports a confusion matrix, precision, recall and F1 (line 555) but sets no pass bar. Phase 6 gates on "Minimum quality/groundedness" (line 611) without requiring that the judge producing that number was validated. v1 success criterion 6 says the judge is "compared against" labels. An unvalidated judge could therefore block a release.

## Decision

1. **Pre-registration.** Before the held-out set is scored by the judge, the project records: the accuracy metric(s) that matter, the minimum acceptable value for each, the minimum held-out sample size, and the uncertainty rule (for example, the interval bound that must clear the minimum). The metric choice and every value are **TBD (Phase 5)** and are set **before** held-out scoring.
2. **Evidence of ordering.** The pre-registration is committed to the repository, and the held-out file's hash is recorded in it, before the held-out run. The commit order is part of the Phase 5 evidence.
3. **No tuning on held-out data.** Prompt, model or parameter changes use the development/calibration set only. Any change to judge model digest, prompt hash or evaluator version **invalidates** the validation record and requires re-validation.
4. **Advisory status.** If the judge does not meet the pre-registered minimum, it is labelled **advisory**:
   - It cannot block a release; the gate must ignore judge-derived metrics for pass/fail, or treat the policy as requiring deterministic metrics.
   - Live-detector quality output derived from the judge is labelled advisory (ADR-0001).
   - Deterministic evaluators continue to work.
5. **Binding.** A validation record is bound to judge model digest, prompt hash, evaluator version and dataset hash. The gate refuses judge metrics without a matching, passing record.
6. **Single-annotator limitation.** If only one person labels, the reports say so and make no inter-annotator reliability claim (roadmap line 557). The annotation guide is written in Phase 5. Target size stays the roadmap's "approximately 150-200 balanced claim/context examples if feasible"; the actual size and class balance are recorded.

## Alternatives rejected

- **Set the bar after seeing the held-out results.** Rejected: it invalidates the held-out set.
- **Report accuracy only, with no binding consequence.** Rejected: the audit finding was exactly that.
- **Block releases with a failing judge anyway, with a warning.** Rejected: contradicts "evaluation is not ground truth" (principle 7).

## Consequences

- A weak local judge (likely on a 4 GB-VRAM GPU, UNVERIFIED) is expected to be possible, and the project handles it by design: the gate falls back to deterministic metrics. This is a defensible outcome, not a failure.
- Phase 6's demo can only claim judge-based blocking if the judge passed; otherwise the demo uses deterministic metrics and says so.
- Extra labelling effort falls on the project owner (RISK_REGISTER R-08).

## Migration path

None (no existing code). The advisory flag is part of the evaluation result contract from Phase 5, so Phases 6 and 6A can consume it.

## Affected phase gates

Phase 5 (criteria P5-6 to P5-10), Phase 6 (gate must consume the flag), Phase 6A (quality detector labelling), Phase 10A (UI must display advisory status).
