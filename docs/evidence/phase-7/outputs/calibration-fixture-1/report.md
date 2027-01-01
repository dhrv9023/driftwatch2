<!-- driftwatch-benchmark-report/1 -->
# Benchmark report: fixture, calibration split

Evidence kind: **fixture: numbers recorded in Phase 6, drawn again; no model answered in this run**. Complete.

| Item | Value |
| --- | --- |
| Run | bench-b615d76c67d7 |
| Set | fixture 1 |
| Hash of the set | c4fd74058993 |
| Result file | 5cbca20257f8 |
| Commit | 127ce51fa56b |
| Freeze | none |
| Planned runs | 130 |
| Data | Recorded answers to 20 of 40 questions; 10 of the 20 are AI drafts that nobody reviewed. One model, one laptop. |

What it shows, and what not:

- The result holds for these injected faults, these detector configurations, this data and one laptop. It says nothing about faults that nobody injected.
- It is not a comparison with another product, and no claim of being better than anything follows from it.
- Held-out means held out from the calibration of this phase. The recorded answers were known to Phases 6 and 6A.
- The judge took no part. Its status is ADVISORY, and no human-validated label is used here.

## Verdicts

Made from the figures by a fixed rule. **Meets the bar here:** lower bound of the share of runs detected at least 0.80, and upper bound of the share of false windows without a fault at most 0.05. **Weak:** one of the two is missed even at the favourable end of its interval. Only levels that the detector is meant to find count. Controls are weak by construction.

| Scenario | Detector | Runs detected | Share detected | False windows without a fault | Verdict |
| --- | --- | --- | --- | --- | --- |
| prompt-regression@1 | quality | 0 of 10 | 0.000 [0.000, 0.308] | 0.000 [0.000, 0.522] | **weak** |
| groundedness-regression@1 | quality | 10 of 10 | 1.000 [0.692, 1.000] | 0.000 [0.000, 0.522] | **not shown either way** |
| token-increase-input@1 | tokens-input | 15 of 15 | 1.000 [0.782, 1.000] | 0.000 [0.000, 0.522] | **not shown either way** |
| token-increase-output@1 | tokens-output | 15 of 15 | 1.000 [0.782, 1.000] | 0.000 [0.000, 0.522] | **not shown either way** |
| latency-increase@1 | latency | 15 of 15 | 1.000 [0.782, 1.000] | 0.000 [0.000, 0.522] | **not shown either way** |
| latency-increase@1 | control-random (control) | 10 of 15 | 0.667 [0.384, 0.882] | 0.087 [0.062, 0.113] | **weak** |
| latency-increase@1 | control-always (control) | 15 of 15 | 1.000 [0.782, 1.000] | 1.000 [0.478, 1.000] | **weak** |
| latency-increase@1 | control-never (control) | 0 of 15 | 0.000 [0.000, 0.218] | 0.000 [0.000, 0.522] | **weak** |
| latency-increase@1 | control-absurd (control) | 0 of 15 | 0.000 [0.000, 0.218] | 0.000 [0.000, 0.522] | **weak** |

## Windows (unit: detector window)

TP, FP, FN, TN are counts of windows. Straddling windows and windows that the detector did not judge are in no rate.

| Scenario | Level | Meant to be found | Detector | TP | FP | FN | TN | Straddling | Not judged | Precision | Recall | F1 | Specificity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prompt-regression@1 | degraded | yes | quality | 0 | 0 | 20 | 15 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| prompt-regression@1 | degraded-2 | yes | quality | 0 | 0 | 20 | 15 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| groundedness-regression@1 | 0.1 | no | quality | 0 | 0 | 21 | 15 | 4 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| groundedness-regression@1 | 0.2 | no | quality | 6 | 0 | 14 | 15 | 5 | 0 | 1.000 [0.398, 1.000] | 0.300 [0.150, 0.450] | 0.462 [0.261, 0.621] | 1.000 [0.478, 1.000] |
| groundedness-regression@1 | 0.3 | no | quality | 14 | 0 | 6 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 0.700 [0.550, 0.850] | 0.824 [0.710, 0.919] | 1.000 [0.478, 1.000] |
| groundedness-regression@1 | 0.4 | no | quality | 20 | 0 | 0 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| groundedness-regression@1 | 0.5 | yes | quality | 20 | 0 | 0 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| groundedness-regression@1 | 0.75 | yes | quality | 20 | 0 | 0 | 15 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| token-increase-input@1 | 1.1 | no | tokens-input | 0 | 0 | 42 | 33 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| token-increase-input@1 | 1.25 | no | tokens-input | 32 | 0 | 11 | 32 | 5 | 0 | 1.000 [0.478, 1.000] | 0.744 [0.682, 0.818] | 0.853 [0.811, 0.900] | 1.000 [0.478, 1.000] |
| token-increase-input@1 | 1.5 | yes | tokens-input | 41 | 0 | 0 | 34 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| token-increase-input@1 | 2 | yes | tokens-input | 43 | 0 | 0 | 32 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| token-increase-input@1 | 3 | yes | tokens-input | 42 | 0 | 0 | 33 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| token-increase-output@1 | 1.1 | no | tokens-output | 0 | 0 | 43 | 32 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| token-increase-output@1 | 1.25 | no | tokens-output | 17 | 0 | 26 | 32 | 5 | 0 | 1.000 [0.478, 1.000] | 0.395 [0.182, 0.619] | 0.567 [0.308, 0.765] | 1.000 [0.478, 1.000] |
| token-increase-output@1 | 1.5 | yes | tokens-output | 42 | 0 | 1 | 32 | 5 | 0 | 1.000 [0.478, 1.000] | 0.977 [0.927, 1.000] | 0.988 [0.962, 1.000] | 1.000 [0.478, 1.000] |
| token-increase-output@1 | 2 | yes | tokens-output | 42 | 0 | 0 | 33 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| token-increase-output@1 | 3 | yes | tokens-output | 41 | 0 | 0 | 34 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 50 | no | latency | 0 | 0 | 42 | 33 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 150 | no | latency | 15 | 0 | 27 | 33 | 5 | 0 | 1.000 [0.292, 1.000] | 0.357 [0.073, 0.651] | 0.526 [0.136, 0.789] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 300 | no | latency | 42 | 0 | 0 | 33 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 450 | yes | latency | 43 | 0 | 0 | 32 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 700 | yes | latency | 43 | 0 | 0 | 32 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 1400 | yes | latency | 44 | 0 | 0 | 31 | 5 | 0 | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 50 | no | control-random | 3 | 2 | 39 | 31 | 5 | 0 | 0.600 [0.000, 1.000] | 0.071 [0.000, 0.159] | 0.128 [0.000, 0.264] | 0.939 [0.875, 1.000] |
| latency-increase@1 | 150 | no | control-random | 4 | 2 | 38 | 31 | 5 | 0 | 0.667 [0.250, 1.000] | 0.095 [0.023, 0.175] | 0.167 [0.043, 0.280] | 0.939 [0.882, 1.000] |
| latency-increase@1 | 300 | no | control-random | 1 | 2 | 41 | 31 | 5 | 0 | 0.333 [0.000, 1.000] | 0.024 [0.000, 0.073] | 0.044 [0.000, 0.133] | 0.939 [0.875, 1.000] |
| latency-increase@1 | 450 | yes | control-random | 6 | 4 | 37 | 28 | 5 | 0 | 0.600 [0.300, 0.857] | 0.140 [0.070, 0.205] | 0.226 [0.115, 0.316] | 0.875 [0.781, 0.970] |
| latency-increase@1 | 700 | yes | control-random | 3 | 2 | 40 | 30 | 5 | 0 | 0.600 [0.250, 1.000] | 0.070 [0.024, 0.111] | 0.125 [0.044, 0.196] | 0.938 [0.871, 1.000] |
| latency-increase@1 | 1400 | yes | control-random | 3 | 3 | 41 | 28 | 5 | 0 | 0.500 [0.250, 1.000] | 0.068 [0.023, 0.111] | 0.120 [0.043, 0.189] | 0.903 [0.700, 1.000] |
| latency-increase@1 | 50 | no | control-always | 42 | 33 | 0 | 0 | 5 | 0 | 0.560 [0.533, 0.587] | 1.000 [0.478, 1.000] | 0.718 [0.696, 0.739] | 0.000 [0.000, 0.522] |
| latency-increase@1 | 150 | no | control-always | 42 | 33 | 0 | 0 | 5 | 0 | 0.560 [0.533, 0.587] | 1.000 [0.478, 1.000] | 0.718 [0.696, 0.739] | 0.000 [0.000, 0.522] |
| latency-increase@1 | 300 | no | control-always | 42 | 33 | 0 | 0 | 5 | 0 | 0.560 [0.533, 0.587] | 1.000 [0.478, 1.000] | 0.718 [0.696, 0.739] | 0.000 [0.000, 0.522] |
| latency-increase@1 | 450 | yes | control-always | 43 | 32 | 0 | 0 | 5 | 0 | 0.573 [0.547, 0.600] | 1.000 [0.478, 1.000] | 0.729 [0.707, 0.750] | 0.000 [0.000, 0.522] |
| latency-increase@1 | 700 | yes | control-always | 43 | 32 | 0 | 0 | 5 | 0 | 0.573 [0.547, 0.600] | 1.000 [0.478, 1.000] | 0.729 [0.707, 0.750] | 0.000 [0.000, 0.522] |
| latency-increase@1 | 1400 | yes | control-always | 44 | 31 | 0 | 0 | 5 | 0 | 0.587 [0.560, 0.600] | 1.000 [0.478, 1.000] | 0.739 [0.718, 0.750] | 0.000 [0.000, 0.522] |
| latency-increase@1 | 50 | no | control-never | 0 | 0 | 42 | 33 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 150 | no | control-never | 0 | 0 | 42 | 33 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 300 | no | control-never | 0 | 0 | 42 | 33 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 450 | yes | control-never | 0 | 0 | 43 | 32 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 700 | yes | control-never | 0 | 0 | 43 | 32 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 1400 | yes | control-never | 0 | 0 | 44 | 31 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 50 | no | control-absurd | 0 | 0 | 42 | 33 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 150 | no | control-absurd | 0 | 0 | 42 | 33 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 300 | no | control-absurd | 0 | 0 | 42 | 33 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 450 | yes | control-absurd | 0 | 0 | 43 | 32 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 700 | yes | control-absurd | 0 | 0 | 43 | 32 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| latency-increase@1 | 1400 | yes | control-absurd | 0 | 0 | 44 | 31 | 5 | 0 | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] | 1.000 [0.478, 1.000] |
| no-fault@1 | none | no fault | latency | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| no-fault@1 | none | no fault | tokens-input | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| no-fault@1 | none | no fault | tokens-output | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| no-fault@1 | none | no fault | quality | 0 | 0 | 0 | 40 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| no-fault@1 | none | no fault | control-random | 0 | 7 | 0 | 73 | 0 | 0 | 0.000 [0.000, 0.522] | undefined | 0.000 [0.000, 0.522] | 0.912 [0.887, 0.938] |
| no-fault@1 | none | no fault | control-always | 0 | 80 | 0 | 0 | 0 | 0 | 0.000 [0.000, 0.522] | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] |
| no-fault@1 | none | no fault | control-never | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| no-fault@1 | none | no fault | control-absurd | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| benign-question-mix@1 | 3 | no fault | latency | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| benign-question-mix@1 | 3 | no fault | tokens-input | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| benign-question-mix@1 | 3 | no fault | tokens-output | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| benign-question-mix@1 | 3 | no fault | quality | 0 | 0 | 0 | 40 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |
| benign-question-mix@1 | 3 | no fault | control-random | 0 | 10 | 0 | 70 | 0 | 0 | 0.000 [0.000, 0.522] | undefined | 0.000 [0.000, 0.522] | 0.875 [0.812, 0.925] |
| benign-question-mix@1 | 3 | no fault | control-always | 0 | 80 | 0 | 0 | 0 | 0 | 0.000 [0.000, 0.522] | undefined | 0.000 [0.000, 0.522] | 0.000 [0.000, 0.522] |
| benign-question-mix@1 | 3 | no fault | control-never | 0 | 0 | 0 | 80 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.478, 1.000] |

## Runs (unit: scenario run)

Time-to-detect runs from the declared start of the fault to the first attributable alert. A run without one is censored: it is in the column Missed and in no time.

| Scenario | Level | Meant to be found | Detector | Runs | Evaluable | Missed | Missed share | Median time-to-detect | Shortest, longest | Alerts | False alerts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prompt-regression@1 | degraded | yes | quality | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| prompt-regression@1 | degraded-2 | yes | quality | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| groundedness-regression@1 | 0.1 | no | quality | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| groundedness-regression@1 | 0.2 | no | quality | 5 | 5 | 1 | 0.200 [0.005, 0.716] | 1042 s | 569 s, 2326 s | 4 | 0 |
| groundedness-regression@1 | 0.3 | no | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 889 s | 650 s, 2022 s | 6 | 0 |
| groundedness-regression@1 | 0.4 | no | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 736 s | 458 s, 1037 s | 5 | 0 |
| groundedness-regression@1 | 0.5 | yes | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 626 s | 379 s, 827 s | 5 | 0 |
| groundedness-regression@1 | 0.75 | yes | quality | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 662 s | 527 s, 750 s | 5 | 0 |
| token-increase-input@1 | 1.1 | no | tokens-input | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| token-increase-input@1 | 1.25 | no | tokens-input | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 451 s | 361 s, 808 s | 11 | 0 |
| token-increase-input@1 | 1.5 | yes | tokens-input | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 291 s | 245 s, 467 s | 5 | 0 |
| token-increase-input@1 | 2 | yes | tokens-input | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 434 s | 309 s, 500 s | 5 | 0 |
| token-increase-input@1 | 3 | yes | tokens-input | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 268 s | 207 s, 466 s | 5 | 0 |
| token-increase-output@1 | 1.1 | no | tokens-output | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| token-increase-output@1 | 1.25 | no | tokens-output | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 617 s | 453 s, 1749 s | 8 | 0 |
| token-increase-output@1 | 1.5 | yes | tokens-output | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 371 s | 241 s, 518 s | 6 | 0 |
| token-increase-output@1 | 2 | yes | tokens-output | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 311 s | 213 s, 509 s | 5 | 0 |
| token-increase-output@1 | 3 | yes | tokens-output | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 222 s | 179 s, 397 s | 5 | 0 |
| latency-increase@1 | 50 | no | latency | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 150 | no | latency | 5 | 5 | 2 | 0.400 [0.053, 0.853] | 336 s | 259 s, 372 s | 8 | 0 |
| latency-increase@1 | 300 | no | latency | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 353 s | 289 s, 449 s | 5 | 0 |
| latency-increase@1 | 450 | yes | latency | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 435 s | 362 s, 448 s | 5 | 0 |
| latency-increase@1 | 700 | yes | latency | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 361 s | 239 s, 429 s | 5 | 0 |
| latency-increase@1 | 1400 | yes | latency | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 352 s | 259 s, 458 s | 5 | 0 |
| latency-increase@1 | 50 | no | control-random | 5 | 5 | 3 | 0.600 [0.147, 0.947] | 2411 s | 2170 s, 2652 s | 5 | 2 |
| latency-increase@1 | 150 | no | control-random | 5 | 5 | 2 | 0.400 [0.053, 0.853] | 1513 s | 255 s, 2711 s | 7 | 2 |
| latency-increase@1 | 300 | no | control-random | 5 | 5 | 3 | 0.600 [0.147, 0.947] | 185 s | 106 s, 264 s | 5 | 2 |
| latency-increase@1 | 450 | yes | control-random | 5 | 5 | 1 | 0.200 [0.005, 0.716] | 877 s | 385 s, 2823 s | 10 | 4 |
| latency-increase@1 | 700 | yes | control-random | 5 | 5 | 2 | 0.400 [0.053, 0.853] | 1316 s | 648 s, 2011 s | 5 | 2 |
| latency-increase@1 | 1400 | yes | control-random | 5 | 5 | 2 | 0.400 [0.053, 0.853] | 948 s | 456 s, 2482 s | 6 | 3 |
| latency-increase@1 | 50 | no | control-always | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 252 s | 70 s, 342 s | 80 | 33 |
| latency-increase@1 | 150 | no | control-always | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 255 s | 61 s, 313 s | 80 | 33 |
| latency-increase@1 | 300 | no | control-always | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 264 s | 106 s, 340 s | 80 | 33 |
| latency-increase@1 | 450 | yes | control-always | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 125 s | 85 s, 354 s | 80 | 32 |
| latency-increase@1 | 700 | yes | control-always | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 211 s | 111 s, 348 s | 80 | 32 |
| latency-increase@1 | 1400 | yes | control-always | 5 | 5 | 0 | 0.000 [0.000, 0.522] | 233 s | 82 s, 348 s | 80 | 31 |
| latency-increase@1 | 50 | no | control-never | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 150 | no | control-never | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 300 | no | control-never | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 450 | yes | control-never | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 700 | yes | control-never | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 1400 | yes | control-never | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 50 | no | control-absurd | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 150 | no | control-absurd | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 300 | no | control-absurd | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 450 | yes | control-absurd | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 700 | yes | control-absurd | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 1400 | yes | control-absurd | 5 | 5 | 5 | 1.000 [0.478, 1.000] | none | none | 0 | 0 |
| no-fault@1 | none | no fault | latency | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | tokens-input | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | tokens-output | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | quality | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | control-random | 5 | 0 | 0 | no fault | none | none | 7 | 7 |
| no-fault@1 | none | no fault | control-always | 5 | 0 | 0 | no fault | none | none | 80 | 80 |
| no-fault@1 | none | no fault | control-never | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | control-absurd | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | latency | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | tokens-input | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | tokens-output | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | quality | 5 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | control-random | 5 | 0 | 0 | no fault | none | none | 10 | 10 |
| benign-question-mix@1 | 3 | no fault | control-always | 5 | 0 | 0 | no fault | none | none | 80 | 80 |
| benign-question-mix@1 | 3 | no fault | control-never | 5 | 0 | 0 | no fault | none | none | 0 | 0 |

## Alerts of other detectors (unit: scenario run)

They may be a side effect of the same fault or a mistake; the benchmark does not guess.

| Scenario | Detector | Runs | Runs with an alert | Alerts |
| --- | --- | --- | --- | --- |
| prompt-regression@1 | latency | 10 | 4 | 7 |
| prompt-regression@1 | tokens-input | 10 | 0 | 0 |
| prompt-regression@1 | tokens-output | 10 | 2 | 2 |
| groundedness-regression@1 | latency | 30 | 0 | 0 |
| groundedness-regression@1 | tokens-input | 30 | 0 | 0 |
| groundedness-regression@1 | tokens-output | 30 | 0 | 0 |
| token-increase-input@1 | latency | 25 | 0 | 0 |
| token-increase-input@1 | quality | 25 | 0 | 0 |
| token-increase-input@1 | tokens-output | 25 | 0 | 0 |
| token-increase-output@1 | latency | 25 | 0 | 0 |
| token-increase-output@1 | quality | 25 | 0 | 0 |
| token-increase-output@1 | tokens-input | 25 | 0 | 0 |
| latency-increase@1 | quality | 30 | 0 | 0 |
| latency-increase@1 | tokens-input | 30 | 0 | 0 |
| latency-increase@1 | tokens-output | 30 | 0 | 0 |

## Every miss and every false alert

Repeats of the runs; their seeds are in the result file. Controls are left out.

| Scenario | Level | Detector | Missed repeats | Repeats with a false alert |
| --- | --- | --- | --- | --- |
| prompt-regression@1 | degraded | quality | 1, 2, 3, 4, 5 | none |
| prompt-regression@1 | degraded-2 | quality | 1, 2, 3, 4, 5 | none |
| groundedness-regression@1 | 0.1 | quality | 1, 2, 3, 4, 5 | none |
| groundedness-regression@1 | 0.2 | quality | 3 | none |
| token-increase-input@1 | 1.1 | tokens-input | 1, 2, 3, 4, 5 | none |
| token-increase-output@1 | 1.1 | tokens-output | 1, 2, 3, 4, 5 | none |
| latency-increase@1 | 50 | latency | 1, 2, 3, 4, 5 | none |
| latency-increase@1 | 150 | latency | 4, 5 | none |

## Runs that are missing or invalid

| Run | What |
| --- | --- |
| none |  |

## Set-up

| Scenario | What it does | Injection point | Repeats | Requests | Failed requests |
| --- | --- | --- | --- | --- | --- |
| prompt-regression@1 | Recorded answers to a degraded prompt take over | prompt_change | 5 | 13200 | 0 |
| groundedness-regression@1 | A share of recorded answers loses its support | dataset_transform | 5 | 39600 | 0 |
| token-increase-input@1 | Reported input tokens times a factor | usage_inflation | 5 | 33000 | 0 |
| token-increase-output@1 | Reported output tokens times a factor | usage_inflation | 5 | 33000 | 0 |
| latency-increase@1 | Time added to each model call | adapter_wrapper | 5 | 39600 | 0 |
| no-fault@1 | Recorded answers without any change | none | 5 | 6600 | 0 |
| benign-question-mix@1 | Half of the questions is asked three times as often | dataset_transform | 5 | 6600 | 0 |

Intervals are two-sided at 95%. Rates over windows draw whole runs again, 10,000 times with seed 20270101; if all runs agree, the exact interval over runs is given. Shares of runs have the exact interval.
