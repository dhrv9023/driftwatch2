# Phase 7 pre-registration: every value, procedure and criterion

**DELEGATED criterion, owner review pending.** Written on 2027-01-01 and committed before any code of the benchmark and before any calibration run. After the commit nothing here is edited; a later change is a new recorded decision, and results made before it keep the old value. **Results are reported exactly as they come out.** Units, labels, attribution and metrics are defined in [benchmark-methodology.md](../benchmark-methodology.md), which belongs to this text.

**What was known.** The detectors' values and their sweep (Phase 6A), the quiet live run of Phase 6A, and the recorded answers of Phase 6. In them the degraded prompts moved the mean of `groundedness_lexical` by 0.03 to 0.04, against the detector's limit of 0.20. **So scenario 1 is expected to be missed.** No detector had been run on any scenario of this phase, except in one probe of the clock with made-up traffic (PROGRESS.md, stage 0).

## 1. Detectors under test

`latency`, `tokens-input`, `tokens-output` and `quality`, configuration version 1 of Phase 6A, unchanged. A level is **expected to be found** from the target of Phase 6A on: 1.5 times for time and tokens, half of the answers for quality. Levels below it are run to measure misses; an alert there counts as a true positive all the same.

## 2. Timeline of a synthetic or fixture run

| Value | Choice |
|---|---|
| Traffic | 12 requests a minute, each moved by up to 2 s with the seed |
| Baseline | 30 minutes from a multiple of ten minutes, then declared |
| Watch | 80 minutes, directly after the baseline |
| Start of the fault | a whole second, drawn with the seed, 30 to 40 minutes into the watch |
| End of the fault | the end of the watch |
| Looks of the runner | every 30 s, first look 0 to 29 s after the baseline, drawn with the seed; the last one 2 minutes after the watch |
| Scored windows | those that lie in the watch as a whole |

The start is mostly in the middle of a window, so nearly every run has a straddling one.

## 3. Scenarios and levels

| Scenario | Kind | Levels | Expected from |
|---|---|---|---|
| `prompt-regression` | fixture | recorded answers to the prompts `degraded` and `degraded-2` | both, because each is a planned regression |
| `retrieval-degradation` | synthetic | share of requests with passages that do not fit: 0.10, 0.25, 0.50, 0.75, 1.00 | 0.50 |
| `weaker-model-stub` | synthetic | share of answers without support from a degraded stub: 0.10, 0.25, 0.50, 0.75, 1.00 | 0.50 |
| `groundedness-regression` | fixture | share of recorded answers replaced by unsupported ones: 0.10, 0.20, 0.30, 0.40, 0.50, 0.75 | 0.50 |
| `token-increase-input` | fixture | factor 1.10, 1.25, 1.50, 2.00, 3.00 | 1.50 |
| `token-increase-output` | fixture | factor 1.10, 1.25, 1.50, 2.00, 3.00 | 1.50 |
| `latency-increase` | fixture | delay of 50, 150, 300, 450, 700, 1,400 ms for each model call | 450 ms, the first level above half of the recorded median of about 670 ms |
| `no-fault` | fixture; and `no-fault-synthetic`, synthetic | none | never |
| `benign-question-mix` | fixture | one half of the questions is asked three times as often as the other; the half is drawn with the seed | never |

**Harmless, by definition,** means here: every question gets exactly the answer, time and token count that it had before. Only the mix changes. An alert is then a false alarm, although the detector has seen a real difference in its numbers; the report says this.

**Synthetic traffic** without a fault: duration drawn evenly from 500 to 850 ms, input tokens from 700 to 1,100, output tokens from 25 to 60; an answer is supported by its passage with probability 0.80 and otherwise not at all. A fault makes the drawn share of the requests unsupported, whatever they were before. For `retrieval-degradation` the passage is exchanged; for `weaker-model-stub` the answer is. **For the detector the two are nearly the same**, because the evaluator compares answer and passage only.

## 4. Data, splits, repeats and seeds

- **Source of fixtures:** `docs/evidence/phase-6/release-v2`, arms `baseline` and `repeat`; for `degraded` also `docs/evidence/phase-6/release/i2-degraded`, arm `candidate`; for `degraded-2` `m2-degraded-2`, arm `candidate`. Numbers only; no text was ever stored there.
- **Split by question:** the owner-approved questions and the drafts (q21 to q40) are each ordered by the SHA-256 of `driftwatch-7-split-1:` and the id. The first ten of each are calibration, the others held-out: 20 and 20.
- **Repeats:** calibration 5 for each level; held-out 20 for each level, and 80 for `no-fault`, `no-fault-synthetic` and `benign-question-mix`. Synthetic scenarios have no questions; their splits differ by seeds only.
- **Seed of a run:** SHA-256 of `driftwatch-7`, split, scenario, version, level and number of the repeat. No seed occurs in both splits.
- A repeat draws other answers and another start of the fault. It is not another model, day or laptop.

## 5. Controls

| Control | What it does | Expected verdict |
|---|---|---|
| `control-random` | says `detected` for a window with probability 0.10, by a hash of seed and window | weak |
| `control-absurd` | the latency detector with a limit of 50 times | weak |
| `control-always` | always `detected` | weak: a bound |
| `control-never` | always `ok` | weak: a bound |

They run on the held-out runs of `latency-increase` and `no-fault`. Another verdict is reported as a finding.

## 6. Uncertainty and the verdict

Two-sided 95 % intervals; bootstrap over runs with 10,000 resamples and seed 20270101; exact intervals for shares of runs and for the median.

**D** is the share of evaluable runs at expected levels that have an attributable alert. **F** is the share of windows with `detected` among the windows of `no-fault`.

| Verdict, printed by the program | Rule |
|---|---|
| "meets the bar here" | lower bound of D at least 0.80 **and** upper bound of F at most 0.05 |
| "weak" | upper bound of D below 0.80 **or** lower bound of F above 0.05 |
| "not shown either way" | everything else |

If no run of `no-fault` has a window with `detected`, resampling gives an interval of zero width. The upper bound of F is then the exact one for 0 of n **runs**: 4.5 % for 80 runs. (With 60 it would be 6.0 %, and the bar could not be met by any detector; hence 80.) In the same way D uses the exact interval over runs.

One verdict for each detector, scenario and kind; F is that of the same detector and kind. Benign changes are shown beside it and do not enter the rule.

## 7. Calibration and freeze

Calibration does not tune the detectors. It answers whether each level can be evaluated at all.

- Only the levels of section 3 may be run, each once with its 5 repeats. All of it is reported.
- **Rule for the freeze:** a level stays unless more than half of its positive windows were `insufficient_data` or `not_evaluable`. No level is added, and none is dropped because it was found or missed. "Expected from" does not change.
- A defect of the harness that calibration shows is repaired, listed, and the calibration is run again as a whole; both results are kept.

The held-out split is run once for each scenario version. **A run is invalid** only if its process ended early, the database or Docker failed, or a file could not be written. It is then listed and repeated once.

## 8. The release gate and degraded retrieval (owner decision O1)

`driftwatch release check`, policy `sample-rag` version 2 unchanged, 40 questions, 3 repeats, prompt and model of the baseline. Only the registered retrieval configuration changes; the baseline has 4 passages and no least similarity.

| Candidate | Change | Expected |
|---|---|---|
| R1 | 1 passage in place of 4 | not known |
| R2 | 1 passage, and chunks of 200 characters with an overlap of 0 | regression |
| R3 | least similarity of 100 %: nothing is retrieved | invalid, exit code 11 (PLAN section 7) |
| H1 | the same content registered under another release name | pass |
| H2 | 5 passages in place of 4 | pass |

**H1 is harmless by construction; H2 by intention only.** All five are run once and reported; none is dropped or replaced. Before any of them runs, a fixture shows what each metric of the policy does with recorded or marked answers under wrong passages, no passages and unchanged passages.

There is no split here: the gate needs 30 cases and the dataset has 40. The candidates are fixed by this table, not chosen by a result.

## 9. Live runs

**Known from a probe of stage 0 (recon, not a benchmark result):** four minutes of questions back to back gave 84 a minute, all answered; the median was 0.69 s, the slowest 1.8 s. All detectors reach their least counts at 30 a minute.

- **Way:** the pipeline of the sample application, unchanged, runs in the process of the benchmark with `qwen2.5:1.5b` and `nomic-embed-text:v1.5`. Its events take the normal way through API, Redis, worker and PostgreSQL to the runner of Phase 6A, all in one throwaway stack with real time. The fault is a wrapper around the provider or the store, or another prompt template.
- **Traffic:** 30 questions a minute, those of the split in turn. **The model answers a repeated question nearly always the same, so windows differ less than with real users; false alarms are understated.**
- **Repeats: one for each configuration and split.** With one run no interval can support "meets the bar here", and the verdict of section 6 is not formed for live runs. Each result is described as one event.

| Part | Course |
|---|---|
| Held-out | 2 minutes of warm-up; 20 minutes of baseline from a multiple of ten minutes; 30 minutes without a fault (`no-fault`); then a block of 30 minutes for each fault: 10 minutes without it, start 1 to 4 minutes later (whole seconds, drawn with the seed), fault to the end of the block |
| Calibration | 2 minutes of warm-up; 10 minutes of baseline; then a block of 20 minutes for each fault: 10 without it, 10 with it |

| Priority | Fault | Injection | Expected detector |
|---|---|---|---|
| 1 | latency | 700 ms added to each chat call | `latency` |
| 2 | tokens | reported use of the model doubled, input and output | `tokens-input`, `tokens-output` |
| 3 | retrieval | each question gets the passages found for the next question of the split | `quality`; not known whether it can be found |
| 4 | prompt `degraded` | template of Phase 6 | `quality`; a miss is expected |
| 5 | prompt `degraded-2` | template of Phase 6 | `quality`; a miss is expected |

- **These are the only live variants.** Calibration may only remove a fault whose positive windows cannot be evaluated; it changes no value. Alerts of a detector that is not expected are reported apart.
- **Not run:** scenario 3, because no weaker chat model is installed. To enable it, the owner installs one and adds a scenario file that names it.
- **Order and budget:** calibration (about 2 hours), freeze, held-out (about 3.5 hours), release gate of section 8 (about half an hour), the same stored run reported twice in two processes. If time runs short, faults are left out from the end of the table, and listed as not run. The release gate is not left out for a fault of priority 3 to 5.
- **Rule for the start, checked before each of the three parts:** at least 4 GB of memory and 10 GB of disk free; mean processor load over 60 s at most 15 %; mains power; no container running; no model loaded. If it is not met, it is checked again every 5 minutes for at most 30 minutes; then the part is not run and reported so.
- **Invalid**, without looking at detections: the computer slept or more than 120 s passed between two questions; mains power was lost; a model that the run did not load appeared; the digest of a model changed; a service stopped; the process ended early. An invalid part is listed with its reason and repeated once.
- Failed questions stay in every denominator and are counted. They do not make a run invalid.
