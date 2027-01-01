<!-- driftwatch-benchmark-report/1 -->
# Benchmark report: synthetic, held-out split

Evidence kind: **synthetic: made-up requests; no model answered**. Complete.

| Item | Value |
| --- | --- |
| Run | bench-ec64c073beac |
| Set | synthetic 1 |
| Hash of the set | 9be2b0f9cd49 |
| Result file | fbcd4d758024 |
| Commit | 24b05381ee7a |
| Freeze | d93be4df63a2 |
| Planned runs | 280 |
| Data | Made-up requests. No question, no model. |

What it shows, and what not:

- The result holds for these injected faults, these detector configurations, this data and one laptop. It says nothing about faults that nobody injected.
- It is not a comparison with another product, and no claim of being better than anything follows from it.
- Held-out means held out from the calibration of this phase. The recorded answers were known to Phases 6 and 6A.
- The judge took no part. Its status is ADVISORY, and no human-validated label is used here.

## Verdicts

Made from the figures by a fixed rule. **Meets the bar here:** lower bound of the share of runs detected at least 0.80, and upper bound of the share of false windows without a fault at most 0.05. **Weak:** one of the two is missed even at the favourable end of its interval. Only levels that the detector is meant to find count. Controls are weak by construction.

| Scenario | Detector | Runs detected | Share detected | False windows without a fault | Verdict |
| --- | --- | --- | --- | --- | --- |
| retrieval-degradation@1 | quality | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| weaker-model-stub@1 | quality | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |

## Windows (unit: detector window)

TP, FP, FN, TN are counts of windows. Straddling windows and windows that the detector did not judge are in no rate.

| Scenario | Level | Meant to be found | Detector | TP | FP | FN | TN | Straddling | Not judged | Precision | Recall | F1 | Specificity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| retrieval-degradation@1 | 0.1 | no | quality | 0 | 0 | 80 | 60 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| retrieval-degradation@1 | 0.25 | no | quality | 37 | 0 | 43 | 60 | 20 | 0 | 1.000 [0.805, 1.000] | 0.463 [0.325, 0.600] | 0.632 [0.491, 0.750] | 1.000 [0.832, 1.000] |
| retrieval-degradation@1 | 0.5 | yes | quality | 80 | 0 | 0 | 60 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| retrieval-degradation@1 | 0.75 | yes | quality | 80 | 0 | 0 | 60 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| retrieval-degradation@1 | 1 | yes | quality | 80 | 0 | 0 | 60 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| weaker-model-stub@1 | 0.1 | no | quality | 1 | 0 | 79 | 60 | 20 | 0 | 1.000 [1.000, 1.000] | 0.013 [0.000, 0.037] | 0.025 [0.000, 0.072] | 1.000 [0.832, 1.000] |
| weaker-model-stub@1 | 0.25 | no | quality | 32 | 1 | 48 | 59 | 20 | 0 | 0.970 [0.903, 1.000] | 0.400 [0.263, 0.537] | 0.566 [0.416, 0.694] | 0.983 [0.950, 1.000] |
| weaker-model-stub@1 | 0.5 | yes | quality | 80 | 0 | 0 | 60 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| weaker-model-stub@1 | 0.75 | yes | quality | 80 | 0 | 0 | 60 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| weaker-model-stub@1 | 1 | yes | quality | 80 | 0 | 0 | 60 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| no-fault-synthetic@1 | none | no fault | latency | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| no-fault-synthetic@1 | none | no fault | tokens-input | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| no-fault-synthetic@1 | none | no fault | tokens-output | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| no-fault-synthetic@1 | none | no fault | quality | 0 | 0 | 0 | 640 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |

## Runs (unit: scenario run)

Time-to-detect runs from the declared start of the fault to the first attributable alert. A run without one is censored: it is in the column Missed and in no time.

| Scenario | Level | Meant to be found | Detector | Runs | Evaluable | Missed | Missed share | Median time-to-detect | Shortest, longest | Alerts | False alerts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| retrieval-degradation@1 | 0.1 | no | quality | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| retrieval-degradation@1 | 0.25 | no | quality | 20 | 20 | 3 | 0.150 [0.032, 0.379] | 1006 s [802, 1670] | 482 s, 2624 s | 23 | 0 |
| retrieval-degradation@1 | 0.5 | yes | quality | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 784 s [511, 897] | 332 s, 995 s | 20 | 0 |
| retrieval-degradation@1 | 0.75 | yes | quality | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 647 s [602, 726] | 317 s, 905 s | 20 | 0 |
| retrieval-degradation@1 | 1 | yes | quality | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 436 s [352, 509] | 222 s, 847 s | 20 | 0 |
| weaker-model-stub@1 | 0.1 | no | quality | 20 | 20 | 19 | 0.950 [0.751, 0.999] | 2526 s | 2526 s, 2526 s | 1 | 0 |
| weaker-model-stub@1 | 0.25 | no | quality | 20 | 20 | 5 | 0.250 [0.087, 0.491] | 1101 s [868, 1875] | 701 s, 2385 s | 21 | 1 |
| weaker-model-stub@1 | 0.5 | yes | quality | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 564 s [516, 770] | 356 s, 1114 s | 20 | 0 |
| weaker-model-stub@1 | 0.75 | yes | quality | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 514 s [375, 624] | 171 s, 819 s | 20 | 0 |
| weaker-model-stub@1 | 1 | yes | quality | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 516 s [449, 677] | 259 s, 804 s | 20 | 0 |
| no-fault-synthetic@1 | none | no fault | latency | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault-synthetic@1 | none | no fault | tokens-input | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault-synthetic@1 | none | no fault | tokens-output | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault-synthetic@1 | none | no fault | quality | 80 | 0 | 0 | no fault | none | none | 0 | 0 |

## Alerts of other detectors (unit: scenario run)

They may be a side effect of the same fault or a mistake; the benchmark does not guess.

| Scenario | Detector | Runs | Runs with an alert | Alerts |
| --- | --- | --- | --- | --- |
| retrieval-degradation@1 | latency | 100 | 0 | 0 |
| retrieval-degradation@1 | tokens-input | 100 | 0 | 0 |
| retrieval-degradation@1 | tokens-output | 100 | 0 | 0 |
| weaker-model-stub@1 | latency | 100 | 0 | 0 |
| weaker-model-stub@1 | tokens-input | 100 | 0 | 0 |
| weaker-model-stub@1 | tokens-output | 100 | 0 | 0 |

## Every miss and every false alert

Repeats of the runs; their seeds are in the result file. Controls are left out.

| Scenario | Level | Detector | Missed repeats | Repeats with a false alert |
| --- | --- | --- | --- | --- |
| retrieval-degradation@1 | 0.1 | quality | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 | none |
| retrieval-degradation@1 | 0.25 | quality | 8, 11, 20 | none |
| weaker-model-stub@1 | 0.1 | quality | 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 | none |
| weaker-model-stub@1 | 0.25 | quality | 1, 3, 8, 16, 19 | 9 |

## Runs that are missing or invalid

| Run | What |
| --- | --- |
| none |  |

## Set-up

| Scenario | What it does | Injection point | Repeats | Requests | Failed requests |
| --- | --- | --- | --- | --- | --- |
| retrieval-degradation@1 | A share of requests gets passages that do not fit | retrieval_change | 20 | 132000 | 0 |
| weaker-model-stub@1 | A degraded stub gives a share of answers without support | adapter_wrapper | 20 | 132000 | 0 |
| no-fault-synthetic@1 | Made-up requests without any change | none | 80 | 105600 | 0 |

Intervals are two-sided at 95%. Rates over windows draw whole runs again, 10,000 times with seed 20270101; if all runs agree, the exact interval over runs is given. Shares of runs have the exact interval.
