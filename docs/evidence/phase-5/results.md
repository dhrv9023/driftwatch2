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

## 2. The one held-out run (100 items, 3 passes)

2026-12-27, `qwen2.5:7b` with prompt 1 as frozen in commit `6e33e4e`; 300 calls in 21 minutes, no container and no other model running. Raw output: [held-out-1.jsonl](judge/held-out-1.jsonl). Record: `datasets/rag/judge-validation.json`. Ledger: `datasets/rag/held-out-ledger.jsonl`, one line.

**Status: ADVISORY.** The figures reach every minimum, so with human labels the rule would give TRUSTED (`rule_outcome`). The labels are not human, and ADR-0006 asks for human ones. The judge must not block anything, and nobody may quote these figures as an accuracy against people.

| Metric | Result | 95 % interval | Minimum: point, lower bound |
|---|---|---|---|
| M1 accuracy, `supported` against the rest | 95 of 98, 0.969 | 0.914 to 1.000 | 0.80, 0.70 |
| M2 specificity | 47 of 49, 0.959 | 0.863 to 1.000 | 0.80, 0.65 |
| M3 recall of `supported` | 48 of 49, 0.980 | 0.893 to 1.000 | 0.70, none |
| Four categories exactly right (no minimum) | 73 of 98, 0.745 | 0.650 to 0.821 (Wilson) | none |

The interval of M1 to M3 takes the wider end of the Wilson interval and the bootstrap over questions. Two items are `unsure` and are left out. Failed or malformed calls: 0 of 300. No item got different verdicts in the three passes. That is what temperature 0 and a fixed seed should give; it says nothing about correctness. Median time per claim: 4.0 s.

| Label (rows), verdict (columns) | supported | contradicted | unsupported | insufficient_context |
|---|---|---|---|---|
| supported (49) | 48 | 0 | 1 | 0 |
| contradicted (36) | 2 | 15 | 18 | 1 |
| unsupported (4) | 0 | 1 | 3 | 0 |
| insufficient_context (9) | 0 | 0 | 2 | 7 |

| Category | Precision | Recall | F1 | Specificity |
|---|---|---|---|---|
| supported | 48 of 50, 0.960 | 48 of 49, 0.980 | 0.970 | 0.959 |
| contradicted | 15 of 16, 0.938 | 15 of 36, 0.417 | 0.577 | 0.984 |
| unsupported | 3 of 24, 0.125 | 3 of 4, 0.750 | 0.214 | 0.777 |
| insufficient_context | 7 of 8, 0.875 | 7 of 9, 0.778 | 0.824 | 0.989 |

## 3. Disagreements, read one by one

The builder read them, not a person. **All three in the scored question are mistakes of the judge:**

| Item | Label | Judge | The claim, and what the passage says |
|---|---|---|---|
| i092 | contradicted | supported | "The Prometheus Agent is **not** an operational mode …"; the passage says that it is one |
| i096 | contradicted | supported | "There is **not no** support for incremental updates."; the passage says that there is no support |
| i054 | supported | unsupported | "The client gets HTTP 429 Too Many Requests."; the passage says that requests over the limit are rejected with HTTP 429 |

- **Both dangerous mistakes are an added negation.** 15 held-out claims were made in that way, and the judge caught 13. It is a known weak spot now, and the prompt was not changed for it, because that would tune on held-out items.
- **The other 22 differ only in the kind of "not supported".** In 18 of them the judge says `unsupported` where the label is `contradicted`, for example a wrong port or directory. Its `contradicted` can be believed when it comes, but it finds fewer than half of the contradictions. **Use the judge for `supported` or not, not for the kind of failure.**

Not planned before the run, only to understand the result: the scored question by the origin of the claim.

| Origin of the claim | Right |
|---|---|
| sentence copied from a passage | 27 of 27 |
| answer of a model that saw the passages | 16 of 17 |
| answer of a model without the passages | 22 of 22 |
| answer to another question | 8 of 8 |
| changed name or number | 9 of 9 |
| changed negation | 13 of 15 |

## 4. Limits

- **One annotator, and that one is an AI** that also built the kit and this code. Its blinding was weaker than planned (addendum 1 of the procedure). No agreement between annotators can be reported, and none is claimed.
- **The task is easier than real use.** 27 of 98 claims are copied sentences, and 24 have one mechanical change. On claims that a model wrote in answer to the question, 38 of 39 are right.
- **Development and held-out items share passages** (disclosed 2026-12-27, audit F4). The split is by question, and no question and no claim is on both sides. But 25 passages are, and 72 of 100 held-out items show at least one of them. The model was chosen on the development items, so the held-out set is not independent of them in its texts.
- **In 96 of 96 mechanically made items the label follows from how the claim was made** (disclosed 2026-12-27, audit F21): in the scored question, a copied sentence is always `supported`, and a claim with a changed name, number or negation or an answer to another question never is. For these items the figures show whether the judge recognises the construction, and the annotator had little to decide.
- 98 items of 25 questions on one documentation corpus, in English. Four items in `unsupported` are too few for a figure of that category.
- Every figure holds for this model digest, prompt, evaluator version and set of parameters only. Anything else is ADVISORY without a new validation.
