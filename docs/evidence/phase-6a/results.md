# Phase 6A results

Values, procedures and criteria were fixed before any of this in [PREREGISTRATION.md](../../phase-6a/PREREGISTRATION.md). The figures are as they came out. No gate is closed by them.

## 1. How small a change is found (kind `fixture`)

Made from recorded answers of the sample application, drawn again with a recorded seed; no model was called. The window comes from another session than the baseline. The level is a factor for time and tokens, and for quality the share of answers that lose their groundedness. 1,000 runs for each level, with the smallest samples that the detectors accept. Run once; raw figures: [sweep.json](outputs/sweep.json).

<!-- 6a:sweep -->
| Detector | Values, window and baseline | Target | Target detected | Smallest level detected in 80 % | False alerts of 1,000 | Upper bound of the rate | Criterion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `latency` | 40 and 120 | 1.5 | 98.1% | 1.35 | 0 | 0.0030 | met |
| `tokens-input` | 40 and 120 | 1.5 | 99.9% | 1.35 | 0 | 0.0030 | met |
| `tokens-output` | 40 and 120 | 1.5 | 97.0% | 1.5 | 0 | 0.0030 | met |
| `quality` | 60 and 180 | 0.5 | 97.5% | 0.5 | 0 | 0.0030 | met |
<!-- /6a -->

Every level:

<!-- 6a:levels -->
| Detector | Level | `detected` | `ok` | `insufficient_data` | `not_evaluable` |
| --- | --- | --- | --- | --- | --- |
| `latency` | 1 | 0 | 1000 | 0 | 0 |
| `latency` | 1.1 | 14 | 986 | 0 | 0 |
| `latency` | 1.25 | 466 | 534 | 0 | 0 |
| `latency` | 1.35 | 853 | 147 | 0 | 0 |
| `latency` | 1.5 | 981 | 19 | 0 | 0 |
| `latency` | 1.75 | 1000 | 0 | 0 | 0 |
| `latency` | 2 | 1000 | 0 | 0 | 0 |
| `tokens-input` | 1 | 0 | 1000 | 0 | 0 |
| `tokens-input` | 1.1 | 3 | 997 | 0 | 0 |
| `tokens-input` | 1.25 | 528 | 472 | 0 | 0 |
| `tokens-input` | 1.35 | 939 | 61 | 0 | 0 |
| `tokens-input` | 1.5 | 999 | 1 | 0 | 0 |
| `tokens-input` | 1.75 | 1000 | 0 | 0 | 0 |
| `tokens-input` | 2 | 1000 | 0 | 0 | 0 |
| `tokens-output` | 1 | 0 | 1000 | 0 | 0 |
| `tokens-output` | 1.1 | 25 | 975 | 0 | 0 |
| `tokens-output` | 1.25 | 433 | 567 | 0 | 0 |
| `tokens-output` | 1.35 | 792 | 208 | 0 | 0 |
| `tokens-output` | 1.5 | 970 | 30 | 0 | 0 |
| `tokens-output` | 1.75 | 1000 | 0 | 0 | 0 |
| `tokens-output` | 2 | 1000 | 0 | 0 | 0 |
| `quality` | 0 | 0 | 1000 | 0 | 0 |
| `quality` | 0.1 | 19 | 981 | 0 | 0 |
| `quality` | 0.2 | 99 | 901 | 0 | 0 |
| `quality` | 0.3 | 391 | 609 | 0 | 0 |
| `quality` | 0.4 | 784 | 216 | 0 | 0 |
| `quality` | 0.5 | 975 | 25 | 0 | 0 |
| `quality` | 0.6 | 999 | 1 | 0 | 0 |
<!-- /6a -->

**What this does not show.** One model, one collection of documents, 40 questions of which 20 are AI drafts that nobody reviewed, and one laptop. The increase was multiplied in, evenly for every request; a real fault often hits some requests much and others not at all, and a change of the slowest few percent alone is not found by design. Drawing answers singly ignores that three of them belong to the same question. The bound of the false-alert rate holds for the difference between two sessions on the same evening, not for changes over days.

**Sections 2 to 4: not done.** On 2026-12-29 the start condition "no browser" was not met for the two hours that the procedure allows ([completion report](completion-report.md), section 1).

## 2. Compose profile of the runner (I1), kinds `fixture` (A, D) and `live-model` (M)

Procedure: pre-registration, section 5. A: core without the runner. D: with it. M: with it, while a model generates.

<!-- 6a:profile_runs -->
Not measured yet.
<!-- /6a -->

<!-- 6a:profile_result -->
Not measured yet.
<!-- /6a -->

## 3. Quiet on real traffic (I2), kind `live-model`

Procedure: pre-registration, section 6.

<!-- 6a:quiet -->
Not measured yet.
<!-- /6a -->

## 4. A stopped runner, live (I3), kind `live-model`

<!-- 6a:staleness -->
Not measured yet.
<!-- /6a -->
