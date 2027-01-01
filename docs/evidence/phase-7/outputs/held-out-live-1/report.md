<!-- driftwatch-benchmark-report/1 -->
# Benchmark report: live, held-out split

Evidence kind: **live-model: a real local model answered**. Complete.

| Item | Value |
| --- | --- |
| Run | bench-605978fcb85b |
| Set | live 1 |
| Hash of the set | a73d5022503f |
| Result file | f7fe72aec7b0 |
| Commit | 406ea8ebe22e |
| Freeze | f1c9fa7eae8d |
| Planned runs | 6 |
| Data | 20 of 40 questions; 10 of the 20 are AI drafts that nobody reviewed. One model, one laptop. |

What it shows, and what not:

- The result holds for these injected faults, these detector configurations, this data and one laptop. It says nothing about faults that nobody injected.
- It is not a comparison with another product, and no claim of being better than anything follows from it.
- Held-out means held out from the calibration of this phase. The recorded answers were known to Phases 6 and 6A.
- The judge took no part. Its status is ADVISORY, and no human-validated label is used here.

## Verdicts

Made from the figures by a fixed rule. **Meets the bar here:** lower bound of the share of runs detected at least 0.80, and upper bound of the share of false windows without a fault at most 0.05. **Weak:** one of the two is missed even at the favourable end of its interval. Only levels that the detector is meant to find count. Controls are weak by construction.

| Scenario | Detector | Runs detected | Share detected | False windows without a fault | Verdict |
| --- | --- | --- | --- | --- | --- |
| live-latency-increase@1 | latency | 1 of 1 | 1.000 [0.025, 1.000] | 0.000 (no interval) | **not formed** |
| live-token-increase@1 | tokens-input | 1 of 1 | 1.000 [0.025, 1.000] | 0.000 (no interval) | **not formed** |
| live-token-increase@1 | tokens-output | 1 of 1 | 1.000 [0.025, 1.000] | 0.000 (no interval) | **not formed** |
| live-retrieval-degradation@1 | quality | 1 of 1 | 1.000 [0.025, 1.000] | 0.000 (no interval) | **not formed** |
| live-prompt-regression@1 | quality | 0 of 2 | 0.000 [0.000, 0.842] | 0.000 (no interval) | **not formed** |

## Windows (unit: detector window)

TP, FP, FN, TN are counts of windows. Straddling windows and windows that the detector did not judge are in no rate.

| Scenario | Level | Meant to be found | Detector | TP | FP | FN | TN | Straddling | Not judged | Precision | Recall | F1 | Specificity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| live-no-fault@1 | none | no fault | latency | 0 | 0 | 0 | 6 | 0 | 0 | undefined | undefined | undefined | 1.000 (no interval) |
| live-no-fault@1 | none | no fault | tokens-input | 0 | 0 | 0 | 6 | 0 | 0 | undefined | undefined | undefined | 1.000 (no interval) |
| live-no-fault@1 | none | no fault | tokens-output | 0 | 0 | 0 | 6 | 0 | 0 | undefined | undefined | undefined | 1.000 (no interval) |
| live-no-fault@1 | none | no fault | quality | 0 | 0 | 0 | 3 | 0 | 0 | undefined | undefined | undefined | 1.000 (no interval) |
| live-latency-increase@1 | 700 | yes | latency | 3 | 0 | 0 | 2 | 1 | 0 | 1.000 (no interval) | 1.000 (no interval) | 1.000 (no interval) | 1.000 (no interval) |
| live-token-increase@1 | 2 | yes | tokens-input | 3 | 0 | 0 | 2 | 1 | 0 | 1.000 (no interval) | 1.000 (no interval) | 1.000 (no interval) | 1.000 (no interval) |
| live-token-increase@1 | 2 | yes | tokens-output | 3 | 0 | 0 | 2 | 1 | 0 | 1.000 (no interval) | 1.000 (no interval) | 1.000 (no interval) | 1.000 (no interval) |
| live-retrieval-degradation@1 | 1 | yes | quality | 1 | 0 | 0 | 1 | 1 | 0 | 1.000 (no interval) | 1.000 (no interval) | 1.000 (no interval) | 1.000 (no interval) |
| live-prompt-regression@1 | degraded | yes | quality | 0 | 0 | 1 | 1 | 1 | 0 | undefined | 0.000 (no interval) | 0.000 (no interval) | 1.000 (no interval) |
| live-prompt-regression@1 | degraded-2 | yes | quality | 0 | 0 | 1 | 1 | 1 | 0 | undefined | 0.000 (no interval) | 0.000 (no interval) | 1.000 (no interval) |

## Runs (unit: scenario run)

Time-to-detect runs from the declared start of the fault to the first attributable alert. A run without one is censored: it is in the column Missed and in no time.

| Scenario | Level | Meant to be found | Detector | Runs | Evaluable | Missed | Missed share | Median time-to-detect | Shortest, longest | Alerts | False alerts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| live-no-fault@1 | none | no fault | latency | 1 | 0 | 0 | no fault | none | none | 0 | 0 |
| live-no-fault@1 | none | no fault | tokens-input | 1 | 0 | 0 | no fault | none | none | 0 | 0 |
| live-no-fault@1 | none | no fault | tokens-output | 1 | 0 | 0 | no fault | none | none | 0 | 0 |
| live-no-fault@1 | none | no fault | quality | 1 | 0 | 0 | no fault | none | none | 0 | 0 |
| live-latency-increase@1 | 700 | yes | latency | 1 | 1 | 0 | 0.000 [0.000, 0.975] | 211 s | 211 s, 211 s | 1 | 0 |
| live-token-increase@1 | 2 | yes | tokens-input | 1 | 1 | 0 | 0.000 [0.000, 0.975] | 523 s | 523 s, 523 s | 1 | 0 |
| live-token-increase@1 | 2 | yes | tokens-output | 1 | 1 | 0 | 0.000 [0.000, 0.975] | 223 s | 223 s, 223 s | 1 | 0 |
| live-retrieval-degradation@1 | 1 | yes | quality | 1 | 1 | 0 | 0.000 [0.000, 0.975] | 1062 s | 1062 s, 1062 s | 1 | 0 |
| live-prompt-regression@1 | degraded | yes | quality | 1 | 1 | 1 | 1.000 [0.025, 1.000] | none | none | 0 | 0 |
| live-prompt-regression@1 | degraded-2 | yes | quality | 1 | 1 | 1 | 1.000 [0.025, 1.000] | none | none | 0 | 0 |

## Alerts of other detectors (unit: scenario run)

They may be a side effect of the same fault or a mistake; the benchmark does not guess.

| Scenario | Detector | Runs | Runs with an alert | Alerts |
| --- | --- | --- | --- | --- |
| live-latency-increase@1 | quality | 1 | 0 | 0 |
| live-latency-increase@1 | tokens-input | 1 | 0 | 0 |
| live-latency-increase@1 | tokens-output | 1 | 0 | 0 |
| live-token-increase@1 | latency | 1 | 0 | 0 |
| live-token-increase@1 | quality | 1 | 0 | 0 |
| live-retrieval-degradation@1 | latency | 1 | 0 | 0 |
| live-retrieval-degradation@1 | tokens-input | 1 | 0 | 0 |
| live-retrieval-degradation@1 | tokens-output | 1 | 0 | 0 |
| live-prompt-regression@1 | latency | 2 | 0 | 0 |
| live-prompt-regression@1 | tokens-input | 2 | 0 | 0 |
| live-prompt-regression@1 | tokens-output | 2 | 0 | 0 |

## Every miss and every false alert

Repeats of the runs; their seeds are in the result file. Controls are left out.

| Scenario | Level | Detector | Missed repeats | Repeats with a false alert |
| --- | --- | --- | --- | --- |
| live-prompt-regression@1 | degraded | quality | 1 | none |
| live-prompt-regression@1 | degraded-2 | quality | 1 | none |

## Runs that are missing or invalid

| Run | What |
| --- | --- |
| none |  |

## Set-up

| Scenario | What it does | Injection point | Repeats | Requests | Failed requests |
| --- | --- | --- | --- | --- | --- |
| live-no-fault@1 | The sample application without any change | none | 1 | 900 | 0 |
| live-latency-increase@1 | Time added to each chat call | adapter_wrapper | 1 | 900 | 0 |
| live-token-increase@1 | The model reports twice the tokens, input and output | usage_inflation | 1 | 900 | 0 |
| live-retrieval-degradation@1 | Each question gets the passages found for the next one | retrieval_change | 1 | 858 | 22 |
| live-prompt-regression@1 | A degraded prompt of Phase 6 is in use | prompt_change | 1 | 1747 | 25 |

Intervals are two-sided at 95%. Rates over windows draw whole runs again, 10,000 times with seed 20270101; if all runs agree, the exact interval over runs is given. Shares of runs have the exact interval.
