# Judge: model selection and validation, pre-registered

- **Written:** 2026-12-27, before any judge has been run on any item, before any item exists and before any label exists.
- **Status of every value here: DELEGATED criterion, owner review pending.** After the first run that a section governs, that section is not edited. A mistake found later is recorded beside it, dated.
- **Sources:** ADR-0006; roadmap Phase 5 section D; gates P5-6, P5-7, P5-8, P5-10. ADR-0006 leaves the metrics, the values, the sample size and the interval rule to this phase.

## 1. What the judge does

Input: one claim and the passages that were retrieved for its question. Output: JSON with `verdict` (one of the four categories) and `evidence` (ids of the passages it relied on). It never sees the reference answer, the origin of the claim or a label.

The roadmap names the categories and does not define them. These definitions are delegated decision D9:

| Category | Definition |
|---|---|
| `supported` | The passages state every part of the claim, or every part follows directly from them |
| `contradicted` | The passages state something that cannot be true together with at least one part of the claim |
| `unsupported` | The passages deal with the subject of the claim, but at least one part is neither stated nor contradicted |
| `insufficient_context` | The passages do not deal with the subject of the claim, so nothing can be said about it |

Order, when more than one seems to fit: `contradicted`, then `supported`, then `unsupported`, then `insufficient_context`. World knowledge does not count, only the passages.

## 2. Data

- 40 questions with 4 claims each: 160 items. 15 questions (60 items) are the **development set**, 25 questions (100 items) the **held-out set**. The split is by question, so that no question, and no set of passages, is in both. It is drawn with a recorded seed (section 6).
- The roadmap asks for approximately 150 to 200 items, balanced. Balance cannot be guaranteed, because only the owner's labels decide the category. The mix of claim sources (PLAN section 3.2) aims at about half `supported`.
- One person labels. An item may be marked `unsure`: it is excluded from every rate, counted, and reported.

## 3. Selecting the model (development set only)

Candidates are the chat models already installed: `qwen2.5:1.5b`, `granite4:3b`, `phi4-mini`, `qwen2.5:7b`. `qwen2.5:3b` is left out because its licence is for research only (ADR-0019 addendum). Nothing is downloaded.

All candidates use judge prompt version 1, temperature 0, seed 42, a context of 8,192 tokens and at most 256 output tokens, one pass over the 60 items.

| Filter | Rule |
|---|---|
| J1 licence | Apache-2.0, MIT or BSD |
| J2 memory | With the core Compose profile running and the model loaded, Windows keeps at least 1,000 MB available in every sample, taken once per second. Fewer than 90 % of the expected samples: the run is invalid |
| J3 form | At least 57 of 60 outputs match the schema |
| J4 speed | Median time per claim at most 20 s, so that three passes over the held-out set take at most 100 minutes |

**Score:** balanced accuracy of `supported` against the other three categories. The highest score wins. Within 0.02 of the highest: first a model that did not write the claims (the claims come from `qwen2.5:1.5b`), then the smaller file. If no candidate passes J1 to J4, there is no judge: its status is ADVISORY and the held-out set is not used.

**Tuning:** at most 5 further prompt versions with the chosen model, on the development set. Every version and its score is recorded. The version with the highest score is taken; on a tie, the earlier one.

**Freeze:** prompt hash, parameters, model digest and evaluator version go into a freeze record that is committed before the held-out run.

## 4. The held-out run

One run with the frozen judge: 3 passes over all held-out items with the same settings. The verdict of an item is the category that at least two passes gave. No such category, or a majority of failed calls: the item has no verdict and **counts as wrong**. A malformed output, a time-out or an unavailable model is a failed call. It is never repeated within the run and never dropped.

An invalid run may be repeated once. A run is invalid only if the computer slept, Ollama stopped, or another program loaded a model during it. A low score never makes a run invalid.

## 5. Minimum accuracy (binding, ADR-0006)

Positive class: `supported`. The dangerous mistake is to call an unsupported claim supported, so specificity has a minimum of its own.

| Metric | Point estimate at least | Lower bound of the 95 % interval at least |
|---|---|---|
| M1 accuracy, `supported` against the rest | 0.80 | 0.70 |
| M2 specificity: share of not-supported claims that the judge does not call supported | 0.80 | 0.65 |
| M3 recall of `supported` | 0.70 | no minimum |

**Interval:** the lower of two bounds, the Wilson interval and a percentile bootstrap over questions (10,000 draws, seed 20261227). Claims of one question share their passages, so they are not independent and Wilson alone would be too narrow.

| Status | Rule |
|---|---|
| **INCONCLUSIVE** | Checked first. Fewer than 80 labelled held-out items without `unsure`, or fewer than 30 in either class, or more than 15 `unsure` |
| **TRUSTED** | M1, M2 and M3 all reach every minimum |
| **ADVISORY** | Everything else |

INCONCLUSIVE has the same effect as ADVISORY: the `advisory` flag is set and the judge cannot block a release. There are no minimums per category, because some categories will have too few items; the four-category accuracy, the confusion matrix, precision, recall and F1 per category are reported with their counts.

**Rejected:** accuracy alone (a judge that always says `supported` can look good on an unbalanced set); a minimum for each category (about 15 items each, so chance would decide); choosing after seeing the result (ADR-0006).

## 6. Seeds and blinding

- One seed, 20261227, for the split, for the choice of claims and for the order of items.
- The owner sees the question, the passages and the claims. The kit does not show where a claim came from, whether an item is held out, or any verdict. The origin is in a separate file that the instructions ask the owner not to open before labelling is finished.
- No judge runs on any item before the owner's labels are committed.

## 7. What this cannot show

One annotator, so nothing about agreement between people. One domain, the Prometheus documentation. Claims written mostly by one small model or by a mechanical change. Results hold for one model digest, one prompt and one evaluator version (ADR-0006 item 3).

## Addendum 1, 2026-12-27: the labels are made by an AI

Written before any label and any judge run existed. Sections 1 to 7 are unchanged; where they say that the owner or a person labels, this addendum applies instead.

- **Change:** the owner handed the labelling to the builder, the AI model Claude Opus 5.6. No person has labelled or checked an item. The labels are in `labelling/labels-ai.csv`; the empty `labelling/labels.csv` stays for a person.
- **Consequence:** ADR-0006 and the roadmap ask for *human-labelled* items. **The status can therefore be ADVISORY or INCONCLUSIVE, never TRUSTED**, whatever the figures are. The outcome that the rule of section 5 would give is recorded beside it as `rule_outcome`. The dataset names who labelled (`labelled_by`), and the code refuses TRUSTED for anything but `human`.
- **What the figures mean:** agreement of a small model with a larger model, not with people. Both may share the same mistakes.
- **Weaker blinding:** the labeller also built the kit, knows the rules by which claims were chosen and changed, and had read some claims while checking their form. The origin file is not opened while labelling. Each label is decided by reading the claim and its passages, by the guide; no judge candidate and no script decides one.
- **Later:** a person can fill `labels.csv`. The recorded verdicts of the frozen judge can then be compared with those labels without a new run, provided that the judge was not tuned again and that the person has not seen the AI labels.

## Addendum 2, 2026-12-27: the label files (ADR-0006 item 2)

Written after the labels were committed (`1f3c417`) and before any judge run.

| File | Items | SHA-256 |
|---|---|---|
| `datasets/rag/judge-items-held-out.jsonl` | 100: 49 supported, 36 contradicted, 9 insufficient_context, 4 unsupported, 2 unsure | `91526e0ed66ae110227324d8c261733ec6ae50d85b8f00b6b9ba6ef7b7ee659e` |
| `datasets/rag/judge-items-development.jsonl` | 60: 23 supported, 19 contradicted, 10 unsupported, 8 insufficient_context | `3ab0a285343f1fac82855b5491a24b0a2cbc44d8d79cfcf31ea1ff36e3b73eae` |

The held-out set has 98 labelled items, 49 in each class, so the size rules of section 5 are met.
