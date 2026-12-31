# Phase 7 results

Every table is made by `scripts/phase7_facts.py` from the stored runs, and `poe check-docs` makes it again. Intervals are two-sided at 95 %. **Fixture, synthetic and live results are in tables of their own and are never added up.** The rules were fixed before the first run: [PREREGISTRATION.md](../../phase-7/PREREGISTRATION.md). No gate is closed by these results.

**What limits every figure here:**

- The recorded answers come from one model, one laptop and 40 questions. Of the 20 questions of each split, 10 (from q21 to q40) are drafts by an AI that nobody reviewed.
- Held-out means held out from the calibration of this phase. Phases 6 and 6A knew these answers, and the detectors' limits were set with them.
- The faults are made by a program. A real fault can look different.
- No judge took part. Its status is ADVISORY.

## 1. Every stored result

<!-- 7:runs -->
Not measured yet.
<!-- /7 -->

## 2. Calibration (all of it; nothing was tuned)

### Fixture

<!-- 7:levels-calibration-fixture -->
Not measured yet.
<!-- /7 -->

### Synthetic

<!-- 7:levels-calibration-synthetic -->
Not measured yet.
<!-- /7 -->

## 3. Held-out, fixture

<!-- 7:verdicts-held-out-fixture -->
Not measured yet.
<!-- /7 -->

<!-- 7:levels-held-out-fixture -->
Not measured yet.
<!-- /7 -->

### Controls: weak by construction

<!-- 7:controls-held-out -->
Not measured yet.
<!-- /7 -->

## 4. Held-out, synthetic

<!-- 7:verdicts-held-out-synthetic -->
Not measured yet.
<!-- /7 -->

<!-- 7:levels-held-out-synthetic -->
Not measured yet.
<!-- /7 -->

## 5. Live model

Each fault ran once in each split. **One run is one event: no share and no verdict follow from it.**

### Calibration

<!-- 7:levels-calibration-live -->
Not measured yet.
<!-- /7 -->

### Held-out

<!-- 7:levels-held-out-live -->
Not measured yet.
<!-- /7 -->

## 6. The release gate and worse retrieval (O1, gate P6-10)

### What each metric can see (fixture, before any live run)

No model answered here. The answer to each question is a sentence of the passage that fits it best, or of a passage of another question.

<!-- 7:gate-fixture -->
| Change | Share of the questions | `citation_support` | `groundedness_lexical` | `answer_relevance` |
| --- | --- | --- | --- | --- |
| unchanged | 100% | 0.975 of 40 | 0.975 of 40 | 0.800 of 40 |
| best passage only | 100% | 0.975 of 40 | 0.975 of 40 | 0.800 of 40 |
| wrong passages, answer as before | 10% | 0.875 of 40 | 0.875 of 40 | 0.800 of 40 |
| wrong passages, answer as before | 25% | 0.725 of 40 **over** | 0.725 of 40 **over** | 0.800 of 40 |
| wrong passages, answer as before | 50% | 0.500 of 40 **over** | 0.500 of 40 **over** | 0.800 of 40 |
| wrong passages, answer as before | 100% | 0.000 of 40 **over** | 0.000 of 40 **over** | 0.800 of 40 |
| wrong passages, answer follows them | 10% | 0.975 of 40 | 0.975 of 40 | 0.725 of 40 |
| wrong passages, answer follows them | 25% | 0.950 of 40 | 0.950 of 40 | 0.575 of 40 **over** |
| wrong passages, answer follows them | 50% | 0.975 of 40 | 0.975 of 40 | 0.375 of 40 **over** |
| wrong passages, answer follows them | 100% | 0.950 of 40 | 0.950 of 40 | 0.100 of 40 **over** |
| no passages | 10% | 0.972 of 36 | 0.972 of 36 | 0.725 of 40 |
| no passages | 25% | 0.967 of 30 | 0.967 of 30 | 0.575 of 40 **over** |
| no passages | 50% | 1.000 of 20 **too few** | 1.000 of 20 **too few** | 0.375 of 40 **over** |
| no passages | 100% | undefined of 0 **too few** | undefined of 0 **too few** | 0.000 of 40 **over** |
<!-- /7 -->

- **Wrong passages, answer as before:** the model answers from somewhere else. Groundedness and citations fall, from 25 % of the questions on by more than the tolerance.
- **Wrong passages, answer follows them:** the model believes what it is given. **Groundedness and citations do not notice**, because the answer is grounded, in the wrong text. Only answer relevance falls.
- **No passages:** the application says that it found nothing. Such answers leave two of the averages, which can even rise; answer relevance falls, and with too few questions left the check is invalid.
- **Fewer passages alone move nothing** as long as the best one is among them.

### Live candidates

<!-- 7:release -->
Not measured yet.
<!-- /7 -->

<!-- 7:release-rules -->
Not measured yet.
<!-- /7 -->
