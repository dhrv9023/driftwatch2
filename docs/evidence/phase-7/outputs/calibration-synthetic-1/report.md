<!-- driftwatch-benchmark-report/1 -->
# Benchmark report: synthetic, calibration split

Evidence kind: **synthetic: made-up requests; no model answered**. Complete.

| Item | Value |
| --- | --- |
| Run | bench-6a389a2c3b13 |
| Set | synthetic 1 |
| Hash of the set | 9be2b0f9cd49 |
| Result file | 1e03b2f114ed |
| Commit | 127ce51fa56b |
| Freeze | none |
| Planned runs | 55 |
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
| retrieval-degradation@1 | quality | 15 of 15 | 1.000 [0.782, 1.000] | 0.000 [0.000, 0.522] | **not shown either way** |
| weaker-model-stub@1 | quality | 15 of 15 | 1.000 [0.782, 1.000] | 0.000 [0.000, 0.522] | **not shown either way** |

## Windows (unit: detector window)

TP, FP, FN, TN are counts of windows. Straddling windows and windows that the detector did not judge are in no rate.

| Scenario | Level | Meant to be found | Detector | TP | FP | FN | TN | Straddling | Not judged | Precision | Recall | F1 | Specificity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| retrieval-degradation@1 | 0.1 | no | quality | 0 | 0 | 20 | 15 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| retrieval-degradation@1 | 0.25 | no | quality | 12 | 0 | 8 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 0.600 [0.500, 0.700] | 0.750 [0.667, 0.824] | 1.000 [0.478, 1.000] |
| retrieval-degradation@1 | 0.5 | yes | quality | 20 | 0 | 0 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| retrieval-degradation@1 | 0.75 | yes | quality | 20 | 0 | 0 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| retrieval-degradation@1 | 1 | yes | quality | 20 | 0 | 0 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| weaker-model-stub@1 | 0.1 | no | quality | 0 | 0 | 20 | 15 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| weaker-model-stub@1 | 0.25 | no | quality | 9 | 0 | 11 | 15 | 5 | 0 | 1.000 [0.398, 1.000] | 0.450 [0.150, 0.750] | 0.621 [0.261, 0.857] | 1.000 [0.478, 1.000] |
| weaker-model-stub@1 | 0.5 | yes | quality | 20 | 0 | 0 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| weaker-model-stub@1 | 0.75 | yes | quality | 20 | 0 | 0 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| weaker-model-stub@1 | 1 | yes | quality | 20 | 0 | 0 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| no-fault-synthetic@1 | none | no fault | latency | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| no-fault-synthetic@1 | none | no fault | tokens-input | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| no-fault-synthetic@1 | none | no fault | tokens-output | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| no-fault-synthetic@1 | none | no fault | quality | 0 | 0 | 0 | 40 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |

## Runs (unit: scenario run)

Time-to-detect runs from the declared start of the fault to the first attributable alert. A run without one is censored: it is in the column Missed and in no time.

| Scenario | Level | Meant to be found | Detector | Runs | Evaluable | Missed | Missed share | Median time-to-detect | Shortest, longest | Alerts | False alerts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| retrieval-degradation@1 | 0.1 | no | quality | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| retrieval-degradation@1 | 0.25 | no | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 1262 s | 961 s, 1614 s | 7 | 0 |
| retrieval-degradation@1 | 0.5 | yes | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 863 s | 646 s, 1058 s | 5 | 0 |
| retrieval-degradation@1 | 0.75 | yes | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 452 s | 328 s, 734 s | 5 | 0 |
| retrieval-degradation@1 | 1 | yes | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 667 s | 349 s, 767 s | 5 | 0 |
| weaker-model-stub@1 | 0.1 | no | quality | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| weaker-model-stub@1 | 0.25 | no | quality | 5 | 5 | 1 | 0.200 [0.005, 0.716] | 1649 s | 1111 s, 2373 s | 5 | 0 |
| weaker-model-stub@1 | 0.5 | yes | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 631 s | 473 s, 1019 s | 5 | 0 |
| weaker-model-stub@1 | 0.75 | yes | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 560 s | 303 s, 836 s | 5 | 0 |
| weaker-model-stub@1 | 1 | yes | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 323 s | 206 s, 616 s | 5 | 0 |
| no-fault-synthetic@1 | none | no fault | latency | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault-synthetic@1 | none | no fault | tokens-input | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault-synthetic@1 | none | no fault | tokens-output | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault-synthetic@1 | none | no fault | quality | 5 | 0 | 0 | no fault | none | none | 0 | 0 |

## Alerts of other detectors (unit: scenario run)

They may be a side effect of the same fault or a mistake; the benchmark does not guess.

| Scenario | Detector | Runs | Runs with an alert | Alerts |
| --- | --- | --- | --- | --- |
| retrieval-degradation@1 | latency | 25 | 0 | 0 |
| retrieval-degradation@1 | tokens-input | 25 | 0 | 0 |
| retrieval-degradation@1 | tokens-output | 25 | 0 | 0 |
| weaker-model-stub@1 | latency | 25 | 0 | 0 |
| weaker-model-stub@1 | tokens-input | 25 | 0 | 0 |
| weaker-model-stub@1 | tokens-output | 25 | 0 | 0 |

## Every miss and every false alert

Repeats of the runs; their seeds are in the result file. Controls are left out.

| Scenario | Level | Detector | Missed repeats | Repeats with a false alert |
| --- | --- | --- | --- | --- |
| retrieval-degradation@1 | 0.1 | quality | 1, 2, 3, 4, 5 | none |
| weaker-model-stub@1 | 0.1 | quality | 1, 2, 3, 4, 5 | none |
| weaker-model-stub@1 | 0.25 | quality | 5 | none |

## Runs that are missing or invalid

| Run | What |
| --- | --- |
| none |  |

## Set-up

| Scenario | What it does | Injection point | Repeats | Requests | Failed requests |
| --- | --- | --- | --- | --- | --- |
| retrieval-degradation@1 | A share of requests gets passages that do not fit | retrieval_change | 5 | 33000 | 0 |
| weaker-model-stub@1 | A degraded stub gives a share of answers without support | adapter_wrapper | 5 | 33000 | 0 |
| no-fault-synthetic@1 | Made-up requests without any change | none | 5 | 6600 | 0 |

Intervals are two-sided at 95%. Rates over windows draw whole runs again, 10,000 times with seed 20270101; if all runs agree, the exact interval over runs is given. Shares of runs have the exact interval.
