# Judge: every run and its result

Procedure and rules: [JUDGE-VALIDATION.md](../../phase-5/JUDGE-VALIDATION.md), written before any run. The labels are made by an AI (Claude Opus 5.6), not by a person. **The figures show agreement of a small model with a larger one, not with people.**

## 1. Selection, development set (60 items)

2026-12-27, machine `home`, on mains power, core Compose profile running, one model at a time, judge prompt 1, one pass each. Positive class: `supported`.

| Model | Balanced accuracy | Accuracy | Specificity | Recall | Four categories | Failed calls | Median s per claim | Lowest available memory, MB | J1 to J4 | Raw output |
|---|---|---|---|---|---|---|---|---|---|---|
| `qwen2.5:1.5b` | 0.559 | 0.467 | 0.162 | 0.957 | 0.400 | 0 | 0.5 | 2,069.8 | pass | [file](judge/dev-qwen2-5-1-5b-p1.jsonl) |
| `granite4:3b` | 0.803 | 0.767 | 0.649 | 0.957 | 0.667 | 0 | 1.4 | 1,305.6 | pass | [file](judge/dev-granite4-3b-p1.jsonl) |
| `phi4-mini` | 0.835 | 0.817 | 0.757 | 0.913 | 0.567 | 0 | 1.8 | 1,975.3 | pass | [file](judge/dev-phi4-mini-p1.jsonl) |
| `qwen2.5:7b` | **0.938** | 0.933 | 0.919 | 0.957 | 0.817 | 0 | 4.4 | 1,919.6 | pass | [file](judge/dev-qwen2-5-7b-p1.jsonl) |

- **Chosen by the rule of section 3: `qwen2.5:7b`.** No other candidate is within 0.02 of it.
- **Noise:** the computer was not idle. The builder read and wrote files during the runs, and ran a linter and a type check during the one of `phi4-mini`. That can lower the memory figures and slow the calls; all filters passed all the same, and the score does not depend on it. Why `granite4:3b` has the lowest memory figure was not examined.
- **No tuning.** Up to 5 further prompt versions were allowed, and none was made. The chosen model has 4 wrong answers of 60 in the scored question (`supported` or not); to change the prompt for 4 items would fit it to them.
- The development result is optimistic: the best of four models was picked on these same items.

Frozen on 2026-12-27 before the held-out run: `datasets/rag/judge-freeze.json`.
