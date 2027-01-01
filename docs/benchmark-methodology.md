# Benchmark methodology

How DriftWatch measures its own detectors (gate P7-3). Written on 2027-01-01, before any code that computes a metric. The values (repeats, seeds, levels, splits) are in [PREREGISTRATION.md](phase-7/PREREGISTRATION.md); the reasons for each choice are in [PLAN.md](phase-7/PLAN.md).

**What a result means.** "This detector, with this configuration, found these injected faults in this data, and missed or falsely reported those." It says nothing about faults nobody injected, about other traffic, or about any other product.

## 1. Units

Every table names its unit in its header. A metric has one unit, and no metric mixes two.

| Metric | Unit | Denominator |
|---|---|---|
| TP, FP, TN, FN | detector window | all scored windows |
| Precision | detector window | TP + FP |
| Recall | detector window | TP + FN |
| F1 | detector window | 2 TP + FP + FN |
| Specificity | detector window | TN + FP |
| Time-to-detect | scenario run | runs with an attributable alert; the missed ones are counted beside it |
| Missed-scenario rate | scenario run | evaluable runs that contain a fault the detector is meant to find |
| Alert count | scenario run | none, it is a count |

A **window** is one window of one detector in one run, as the detector itself cuts it. A **scenario run** is one scenario at one severity with one seed.

Windows are not independent: neighbours share a fault and a baseline. Intervals over windows therefore resample whole runs, never single windows.

## 2. Labels

The ground truth is the fault window `[start, end)` that the scenario declares. A label comes from it and from nothing the detector says.

| Window | Label |
|---|---|
| entirely inside the fault | positive |
| no overlap with the fault | negative |
| partly inside | **straddling**: not scored, counted and shown |

A straddling window holds healthy and faulty requests, so neither answer would be plainly right. Its alert still counts for time-to-detect and for the alert count: a user would see it.

A fault shorter than a window can leave no positive window. The confusion matrix then has no positives, recall is undefined, and only the figures per run apply.

## 3. What a detector's state counts as

| State | Positive window | Negative window |
|---|---|---|
| `detected` | TP | FP |
| `ok` | FN | TN |
| `insufficient_data`, `not_evaluable` | not scored, counted by state | not scored, counted by state |

A detector that could not judge has neither missed nor passed. The report shows how many windows this was. **A run in which no positive window was evaluable is "not evaluable": it is no miss, and it is not hidden.**

The matrix uses the state of every window, not the alerts: while an alert is open, further `detected` windows give no new alert, and counting alerts would turn them into misses.

## 4. Which alert belongs to the fault

An alert is **attributable** if all of these hold:

1. its detector is one that the scenario expects to fire;
2. its window overlaps the fault window;
3. its `created_at` is not before the declared start of the fault.

An alert of an expected detector that is not attributable is a false alert. Alerts of other detectors are listed apart, with their number: they may be a side effect of the same fault or a mistake, and the benchmark does not guess which.

## 5. Time-to-detect

`created_at` of the first attributable alert, minus the **declared start of the fault** (ADR-0002). Not from the first bad request, and not from the window that caught it.

- Synthetic and fixture runs use a virtual clock, which the runner and the alert store share. Live runs use recorded wall-clock time. The two are never put in one table.
- The time includes waiting: a window has to end and settle before anybody looks at it. With windows of 5 minutes, a settling time of 60 s and a look every 30 s, detection within seconds is impossible by design.
- A run without an attributable alert has no time. It is **censored**: counted in the missed-scenario rate and shown beside the distribution, never dropped and never given a made-up time.

## 6. Undefined is not zero

A metric whose denominator is 0 is `undefined`, in every format. Precision without any `detected` window is undefined; it is not 0 and not 1. F1 is undefined only if there is neither a positive window nor a detection.

## 7. Uncertainty

| Figure | Method | Alternative rejected |
|---|---|---|
| Rates per scenario run | exact (Clopper-Pearson) interval, two-sided 95 % | normal approximation: wrong at 0 of n, the most frequent result here |
| Rates per window | percentile bootstrap over whole runs, seeded | exact interval over windows: treats neighbours as independent and comes out too narrow |
| Time-to-detect | median, smallest and largest, with an exact interval of the median from order statistics | mean and standard deviation: the distribution is stepped and skewed |

If all runs agree, a bootstrap gives an interval of zero width. That shows only that the runs were alike, so the report then gives the exact interval over runs and says so.

**Language.** A sentence may claim no more than the interval allows. "No false alert in 20 runs" is written with its upper bound.

## 8. Kinds are never mixed

`synthetic` (generated, or answered by a stub), `fixture` (recorded observations replayed) and `live-model` (a real model answered) have sections, tables and files of their own. No total is formed over them.

## 9. Calibration and held-out data

Levels and candidates are tried on the calibration split only, from a list written beforehand, and every trial is reported. A freeze is committed, and then the held-out split is run once per configuration. A committed ledger records each held-out run, and CI compares it with the Git history.

The detectors were configured in Phase 6A and are **not tuned here**.

What this cannot stop: somebody who runs the held-out split in a private copy and says nothing.

## 10. Poor results

Every false positive and every miss is listed with its run and seed. A deliberately weak detector, one that always fires and one that never fires go through the same code as the real ones. The words that judge a detector come from its numbers by a fixed rule. No code path changes a result, and a poor detector does not change the exit code: the report is the product.

## 11. Addendum, 2027-01-01: after the independent audit

The text above is unchanged.

- **To section 4:** a scenario counts a run as missed if no alert belongs to the fault. That says nothing about the direction in which the fault moves the metric. For `degraded-2` the metric rises, so a miss there is no missed loss. From now on a fault that is declared as harmful is reported with the change that it makes in the metric of its detector ([addendum](phase-7/ADDENDUM-2027-01-01.md), section 1).
- **To section 8:** the rule was broken by three sums in the completion report. The document check now asks for a kind beside every number of runs and of false alerts.
- **To section 9:** a freeze should cover the code of the detectors, the runner and the planner too. For the stored results this was done afterwards, from the Git history (section 3 of the addendum).
