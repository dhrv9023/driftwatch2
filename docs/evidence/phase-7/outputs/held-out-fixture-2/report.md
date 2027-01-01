<!-- driftwatch-benchmark-report/1 -->
# Benchmark report: fixture, held-out split

Evidence kind: **fixture: numbers recorded in Phase 6, drawn again; no model answered in this run**. Complete.

| Item | Value |
| --- | --- |
| Run | bench-46c13160f499 |
| Set | fixture 1 |
| Hash of the set | c4fd74058993 |
| Result file | 10991207e822 |
| Commit | da5aa74942ed |
| Freeze | c989fa654645 |
| Planned runs | 640 |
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
| prompt-regression@1 | quality | 0 of 40 | 0.000 [0.000, 0.088] | 0.000 [0.000, 0.045] | **weak** |
| groundedness-regression@1 | quality | 40 of 40 | 1.000 [0.912, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| token-increase-input@1 | tokens-input | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| token-increase-output@1 | tokens-output | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| latency-increase@1 | latency | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| latency-increase@1 | control-random (control) | 38 of 60 | 0.633 [0.499, 0.754] | 0.091 [0.075, 0.107] | **weak** |
| latency-increase@1 | control-always (control) | 60 of 60 | 1.000 [0.940, 1.000] | 1.000 [0.955, 1.000] | **weak** |
| latency-increase@1 | control-never (control) | 0 of 60 | 0.000 [0.000, 0.060] | 0.000 [0.000, 0.045] | **weak** |
| latency-increase@1 | control-absurd (control) | 0 of 60 | 0.000 [0.000, 0.060] | 0.000 [0.000, 0.045] | **weak** |

## Windows (unit: detector window)

TP, FP, FN, TN are counts of windows. Straddling windows and windows that the detector did not judge are in no rate.

| Scenario | Level | Meant to be found | Detector | TP | FP | FN | TN | Straddling | Not judged | Precision | Recall | F1 | Specificity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prompt-regression@1 | degraded | yes | quality | 0 | 0 | 80 | 60 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| prompt-regression@1 | degraded-2 | yes | quality | 0 | 1 | 80 | 59 | 20 | 0 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 0.983 [0.950, 1.000] |
| groundedness-regression@1 | 0.1 | no | quality | 0 | 0 | 80 | 61 | 19 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| groundedness-regression@1 | 0.2 | no | quality | 7 | 0 | 73 | 60 | 20 | 0 | 1.000 [0.541, 1.000] | 0.087 [0.037, 0.150] | 0.161 [0.072, 0.261] | 1.000 [0.832, 1.000] |
| groundedness-regression@1 | 0.3 | no | quality | 28 | 0 | 52 | 60 | 20 | 0 | 1.000 [0.735, 1.000] | 0.350 [0.200, 0.500] | 0.519 [0.333, 0.667] | 1.000 [0.832, 1.000] |
| groundedness-regression@1 | 0.4 | no | quality | 50 | 0 | 30 | 60 | 20 | 0 | 1.000 [0.832, 1.000] | 0.625 [0.512, 0.738] | 0.769 [0.678, 0.849] | 1.000 [0.832, 1.000] |
| groundedness-regression@1 | 0.5 | yes | quality | 76 | 0 | 4 | 60 | 20 | 0 | 1.000 [0.832, 1.000] | 0.950 [0.900, 0.988] | 0.974 [0.947, 0.994] | 1.000 [0.832, 1.000] |
| groundedness-regression@1 | 0.75 | yes | quality | 80 | 0 | 0 | 60 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| token-increase-input@1 | 1.1 | no | tokens-input | 0 | 0 | 166 | 134 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| token-increase-input@1 | 1.25 | no | tokens-input | 102 | 0 | 69 | 129 | 20 | 0 | 1.000 [0.832, 1.000] | 0.596 [0.506, 0.689] | 0.747 [0.672, 0.816] | 1.000 [0.832, 1.000] |
| token-increase-input@1 | 1.5 | yes | tokens-input | 171 | 0 | 0 | 129 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| token-increase-input@1 | 2 | yes | tokens-input | 171 | 0 | 0 | 129 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| token-increase-input@1 | 3 | yes | tokens-input | 170 | 0 | 0 | 130 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| token-increase-output@1 | 1.1 | no | tokens-output | 8 | 0 | 161 | 131 | 20 | 0 | 1.000 [0.478, 1.000] | 0.047 [0.012, 0.094] | 0.090 [0.023, 0.172] | 1.000 [0.832, 1.000] |
| token-increase-output@1 | 1.25 | no | tokens-output | 84 | 0 | 86 | 130 | 20 | 0 | 1.000 [0.832, 1.000] | 0.494 [0.404, 0.589] | 0.661 [0.575, 0.742] | 1.000 [0.832, 1.000] |
| token-increase-output@1 | 1.5 | yes | tokens-output | 167 | 0 | 3 | 130 | 20 | 0 | 1.000 [0.832, 1.000] | 0.982 [0.964, 1.000] | 0.991 [0.982, 1.000] | 1.000 [0.832, 1.000] |
| token-increase-output@1 | 2 | yes | tokens-output | 168 | 0 | 0 | 132 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| token-increase-output@1 | 3 | yes | tokens-output | 166 | 0 | 0 | 134 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 50 | no | latency | 0 | 0 | 174 | 127 | 19 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 150 | no | latency | 48 | 0 | 125 | 127 | 20 | 0 | 1.000 [0.824, 1.000] | 0.277 [0.208, 0.351] | 0.434 [0.344, 0.519] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 300 | no | latency | 171 | 0 | 0 | 129 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 450 | yes | latency | 169 | 0 | 0 | 131 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 700 | yes | latency | 172 | 0 | 0 | 128 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 1400 | yes | latency | 172 | 0 | 0 | 128 | 20 | 0 | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 50 | no | control-random | 22 | 15 | 152 | 112 | 19 | 0 | 0.595 [0.464, 0.714] | 0.126 [0.075, 0.181] | 0.209 [0.129, 0.284] | 0.882 [0.831, 0.930] |
| latency-increase@1 | 150 | no | control-random | 16 | 22 | 157 | 105 | 20 | 0 | 0.421 [0.278, 0.564] | 0.092 [0.052, 0.135] | 0.152 [0.087, 0.216] | 0.827 [0.772, 0.881] |
| latency-increase@1 | 300 | no | control-random | 19 | 18 | 152 | 111 | 20 | 0 | 0.514 [0.333, 0.690] | 0.111 [0.061, 0.164] | 0.183 [0.106, 0.259] | 0.860 [0.789, 0.926] |
| latency-increase@1 | 450 | yes | control-random | 20 | 13 | 149 | 118 | 20 | 0 | 0.606 [0.425, 0.800] | 0.118 [0.072, 0.168] | 0.198 [0.126, 0.271] | 0.901 [0.829, 0.962] |
| latency-increase@1 | 700 | yes | control-random | 15 | 11 | 157 | 117 | 20 | 0 | 0.577 [0.348, 0.750] | 0.087 [0.040, 0.145] | 0.152 [0.072, 0.240] | 0.914 [0.874, 0.953] |
| latency-increase@1 | 1400 | yes | control-random | 16 | 11 | 156 | 117 | 20 | 0 | 0.593 [0.417, 0.759] | 0.093 [0.056, 0.132] | 0.161 [0.099, 0.222] | 0.914 [0.873, 0.953] |
| latency-increase@1 | 50 | no | control-always | 174 | 127 | 0 | 0 | 19 | 0 | 0.578 [0.562, 0.593] | 1.000 [0.832, 1.000] | 0.733 [0.720, 0.745] | 0.000 [0.000, 0.168] |
| latency-increase@1 | 150 | no | control-always | 173 | 127 | 0 | 0 | 20 | 0 | 0.577 [0.563, 0.590] | 1.000 [0.832, 1.000] | 0.732 [0.721, 0.742] | 0.000 [0.000, 0.168] |
| latency-increase@1 | 300 | no | control-always | 171 | 129 | 0 | 0 | 20 | 0 | 0.570 [0.557, 0.583] | 1.000 [0.832, 1.000] | 0.726 [0.715, 0.737] | 0.000 [0.000, 0.168] |
| latency-increase@1 | 450 | yes | control-always | 169 | 131 | 0 | 0 | 20 | 0 | 0.563 [0.550, 0.577] | 1.000 [0.832, 1.000] | 0.721 [0.710, 0.732] | 0.000 [0.000, 0.168] |
| latency-increase@1 | 700 | yes | control-always | 172 | 128 | 0 | 0 | 20 | 0 | 0.573 [0.560, 0.587] | 1.000 [0.832, 1.000] | 0.729 [0.718, 0.739] | 0.000 [0.000, 0.168] |
| latency-increase@1 | 1400 | yes | control-always | 172 | 128 | 0 | 0 | 20 | 0 | 0.573 [0.560, 0.587] | 1.000 [0.832, 1.000] | 0.729 [0.718, 0.739] | 0.000 [0.000, 0.168] |
| latency-increase@1 | 50 | no | control-never | 0 | 0 | 174 | 127 | 19 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 150 | no | control-never | 0 | 0 | 173 | 127 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 300 | no | control-never | 0 | 0 | 171 | 129 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 450 | yes | control-never | 0 | 0 | 169 | 131 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 700 | yes | control-never | 0 | 0 | 172 | 128 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 1400 | yes | control-never | 0 | 0 | 172 | 128 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 50 | no | control-absurd | 0 | 0 | 174 | 127 | 19 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 150 | no | control-absurd | 0 | 0 | 173 | 127 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 300 | no | control-absurd | 0 | 0 | 171 | 129 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 450 | yes | control-absurd | 0 | 0 | 169 | 131 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 700 | yes | control-absurd | 0 | 0 | 172 | 128 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| latency-increase@1 | 1400 | yes | control-absurd | 0 | 0 | 172 | 128 | 20 | 0 | undefined | 0.000 [0.000, 0.168] | 0.000 [0.000, 0.168] | 1.000 [0.832, 1.000] |
| no-fault@1 | none | no fault | latency | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| no-fault@1 | none | no fault | tokens-input | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| no-fault@1 | none | no fault | tokens-output | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| no-fault@1 | none | no fault | quality | 0 | 0 | 0 | 640 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| no-fault@1 | none | no fault | control-random | 0 | 116 | 0 | 1164 | 0 | 0 | 0.000 [0.000, 0.059] | undefined | 0.000 [0.000, 0.059] | 0.909 [0.893, 0.925] |
| no-fault@1 | none | no fault | control-always | 0 | 1280 | 0 | 0 | 0 | 0 | 0.000 [0.000, 0.045] | undefined | 0.000 [0.000, 0.045] | 0.000 [0.000, 0.045] |
| no-fault@1 | none | no fault | control-never | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| no-fault@1 | none | no fault | control-absurd | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| benign-question-mix@1 | 3 | no fault | latency | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| benign-question-mix@1 | 3 | no fault | tokens-input | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| benign-question-mix@1 | 3 | no fault | tokens-output | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| benign-question-mix@1 | 3 | no fault | quality | 0 | 0 | 0 | 640 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |
| benign-question-mix@1 | 3 | no fault | control-random | 0 | 129 | 0 | 1151 | 0 | 0 | 0.000 [0.000, 0.057] | undefined | 0.000 [0.000, 0.057] | 0.899 [0.881, 0.916] |
| benign-question-mix@1 | 3 | no fault | control-always | 0 | 1280 | 0 | 0 | 0 | 0 | 0.000 [0.000, 0.045] | undefined | 0.000 [0.000, 0.045] | 0.000 [0.000, 0.045] |
| benign-question-mix@1 | 3 | no fault | control-never | 0 | 0 | 0 | 1280 | 0 | 0 | undefined | undefined | undefined | 1.000 [0.955, 1.000] |

## Runs (unit: scenario run)

Time-to-detect runs from the declared start of the fault to the first attributable alert. A run without one is censored: it is in the column Missed and in no time.

| Scenario | Level | Meant to be found | Detector | Runs | Evaluable | Missed | Missed share | Median time-to-detect | Shortest, longest | Alerts | False alerts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prompt-regression@1 | degraded | yes | quality | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| prompt-regression@1 | degraded-2 | yes | quality | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 1 | 1 |
| groundedness-regression@1 | 0.1 | no | quality | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| groundedness-regression@1 | 0.2 | no | quality | 20 | 20 | 14 | 0.700 [0.457, 0.881] | 1110 s [1020, 1959] | 1020 s, 1959 s | 6 | 0 |
| groundedness-regression@1 | 0.3 | no | quality | 20 | 20 | 8 | 0.400 [0.191, 0.639] | 1264 s [1060, 1558] | 693 s, 1879 s | 15 | 0 |
| groundedness-regression@1 | 0.4 | no | quality | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 965 s [732, 1404] | 405 s, 2889 s | 29 | 0 |
| groundedness-regression@1 | 0.5 | yes | quality | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 738 s [684, 898] | 575 s, 1049 s | 22 | 0 |
| groundedness-regression@1 | 0.75 | yes | quality | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 672 s [558, 772] | 160 s, 946 s | 20 | 0 |
| token-increase-input@1 | 1.1 | no | tokens-input | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| token-increase-input@1 | 1.25 | no | tokens-input | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 560 s [453, 743] | 360 s, 2194 s | 44 | 0 |
| token-increase-input@1 | 1.5 | yes | tokens-input | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 391 s [307, 447] | 232 s, 495 s | 20 | 0 |
| token-increase-input@1 | 2 | yes | tokens-input | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 402 s [318, 458] | 241 s, 483 s | 20 | 0 |
| token-increase-input@1 | 3 | yes | tokens-input | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 314 s [266, 435] | 193 s, 480 s | 20 | 0 |
| token-increase-output@1 | 1.1 | no | tokens-output | 20 | 20 | 15 | 0.750 [0.509, 0.913] | 1724 s | 609 s, 2238 s | 7 | 0 |
| token-increase-output@1 | 1.25 | no | tokens-output | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 586 s [421, 873] | 249 s, 2476 s | 47 | 0 |
| token-increase-output@1 | 1.5 | yes | tokens-output | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 474 s [408, 503] | 248 s, 569 s | 23 | 0 |
| token-increase-output@1 | 2 | yes | tokens-output | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 374 s [314, 425] | 222 s, 501 s | 20 | 0 |
| token-increase-output@1 | 3 | yes | tokens-output | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 358 s [265, 436] | 194 s, 472 s | 20 | 0 |
| latency-increase@1 | 50 | no | latency | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 150 | no | latency | 20 | 20 | 1 | 0.050 [0.001, 0.249] | 1063 s [561, 1417] | 350 s, 2492 s | 36 | 0 |
| latency-increase@1 | 300 | no | latency | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 414 s [346, 466] | 236 s, 566 s | 20 | 0 |
| latency-increase@1 | 450 | yes | latency | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 360 s [284, 393] | 202 s, 492 s | 20 | 0 |
| latency-increase@1 | 700 | yes | latency | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 358 s [309, 452] | 233 s, 500 s | 20 | 0 |
| latency-increase@1 | 1400 | yes | latency | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 336 s [242, 407] | 177 s, 501 s | 20 | 0 |
| latency-increase@1 | 50 | no | control-random | 20 | 20 | 6 | 0.300 [0.119, 0.543] | 708 s [295, 1535] | 90 s, 2782 s | 40 | 15 |
| latency-increase@1 | 150 | no | control-random | 20 | 20 | 9 | 0.450 [0.231, 0.685] | 597 s [294, 1695] | 255 s, 2631 s | 40 | 22 |
| latency-increase@1 | 300 | no | control-random | 20 | 20 | 9 | 0.450 [0.231, 0.685] | 1452 s [410, 1902] | 385 s, 2947 s | 37 | 18 |
| latency-increase@1 | 450 | yes | control-random | 20 | 20 | 5 | 0.250 [0.087, 0.491] | 922 s [280, 1709] | 62 s, 2186 s | 37 | 13 |
| latency-increase@1 | 700 | yes | control-random | 20 | 20 | 10 | 0.500 [0.272, 0.728] | 1086 s [305, 1837] | 165 s, 1847 s | 29 | 11 |
| latency-increase@1 | 1400 | yes | control-random | 20 | 20 | 7 | 0.350 [0.154, 0.592] | 1368 s [440, 2198] | 62 s, 2797 s | 29 | 11 |
| latency-increase@1 | 50 | no | control-always | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 215 s [95, 252] | 63 s, 360 s | 320 | 127 |
| latency-increase@1 | 150 | no | control-always | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 219 s [132, 294] | 64 s, 351 s | 320 | 127 |
| latency-increase@1 | 300 | no | control-always | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 197 s [123, 252] | 61 s, 357 s | 320 | 129 |
| latency-increase@1 | 450 | yes | control-always | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 200 s [138, 277] | 62 s, 348 s | 320 | 131 |
| latency-increase@1 | 700 | yes | control-always | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 258 s [165, 305] | 87 s, 354 s | 320 | 128 |
| latency-increase@1 | 1400 | yes | control-always | 20 | 20 | 0 | 0.000 [0.000, 0.168] | 171 s [110, 217] | 62 s, 280 s | 320 | 128 |
| latency-increase@1 | 50 | no | control-never | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 150 | no | control-never | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 300 | no | control-never | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 450 | yes | control-never | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 700 | yes | control-never | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 1400 | yes | control-never | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 50 | no | control-absurd | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 150 | no | control-absurd | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 300 | no | control-absurd | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 450 | yes | control-absurd | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 700 | yes | control-absurd | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| latency-increase@1 | 1400 | yes | control-absurd | 20 | 20 | 20 | 1.000 [0.832, 1.000] | none | none | 0 | 0 |
| no-fault@1 | none | no fault | latency | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | tokens-input | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | tokens-output | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | quality | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | control-random | 80 | 0 | 0 | no fault | none | none | 116 | 116 |
| no-fault@1 | none | no fault | control-always | 80 | 0 | 0 | no fault | none | none | 1280 | 1280 |
| no-fault@1 | none | no fault | control-never | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| no-fault@1 | none | no fault | control-absurd | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | latency | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | tokens-input | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | tokens-output | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | quality | 80 | 0 | 0 | no fault | none | none | 0 | 0 |
| benign-question-mix@1 | 3 | no fault | control-random | 80 | 0 | 0 | no fault | none | none | 129 | 129 |
| benign-question-mix@1 | 3 | no fault | control-always | 80 | 0 | 0 | no fault | none | none | 1280 | 1280 |
| benign-question-mix@1 | 3 | no fault | control-never | 80 | 0 | 0 | no fault | none | none | 0 | 0 |

## Alerts of other detectors (unit: scenario run)

They may be a side effect of the same fault or a mistake; the benchmark does not guess.

| Scenario | Detector | Runs | Runs with an alert | Alerts |
| --- | --- | --- | --- | --- |
| prompt-regression@1 | latency | 40 | 0 | 0 |
| prompt-regression@1 | tokens-input | 40 | 0 | 0 |
| prompt-regression@1 | tokens-output | 40 | 0 | 0 |
| groundedness-regression@1 | latency | 120 | 0 | 0 |
| groundedness-regression@1 | tokens-input | 120 | 0 | 0 |
| groundedness-regression@1 | tokens-output | 120 | 0 | 0 |
| token-increase-input@1 | latency | 100 | 0 | 0 |
| token-increase-input@1 | quality | 100 | 1 | 1 |
| token-increase-input@1 | tokens-output | 100 | 1 | 1 |
| token-increase-output@1 | latency | 100 | 0 | 0 |
| token-increase-output@1 | quality | 100 | 0 | 0 |
| token-increase-output@1 | tokens-input | 100 | 0 | 0 |
| latency-increase@1 | quality | 120 | 0 | 0 |
| latency-increase@1 | tokens-input | 120 | 0 | 0 |
| latency-increase@1 | tokens-output | 120 | 0 | 0 |

## Every miss and every false alert

Repeats of the runs; their seeds are in the result file. Controls are left out.

| Scenario | Level | Detector | Missed repeats | Repeats with a false alert |
| --- | --- | --- | --- | --- |
| prompt-regression@1 | degraded | quality | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 | none |
| prompt-regression@1 | degraded-2 | quality | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 | 15 |
| groundedness-regression@1 | 0.1 | quality | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 | none |
| groundedness-regression@1 | 0.2 | quality | 2, 3, 5, 6, 8, 11, 13, 14, 15, 16, 17, 18, 19, 20 | none |
| groundedness-regression@1 | 0.3 | quality | 3, 4, 6, 8, 9, 10, 11, 16 | none |
| token-increase-input@1 | 1.1 | tokens-input | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 | none |
| token-increase-output@1 | 1.1 | tokens-output | 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 13, 14, 15, 17, 20 | none |
| latency-increase@1 | 50 | latency | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 | none |
| latency-increase@1 | 150 | latency | 11 | none |

## Runs that are missing or invalid

| Run | What |
| --- | --- |
| none |  |

## Set-up

| Scenario | What it does | Injection point | Repeats | Requests | Failed requests |
| --- | --- | --- | --- | --- | --- |
| prompt-regression@1 | Recorded answers to a degraded prompt take over | prompt_change | 20 | 52800 | 174 |
| groundedness-regression@1 | A share of recorded answers loses its support | dataset_transform | 20 | 158400 | 0 |
| token-increase-input@1 | Reported input tokens times a factor | usage_inflation | 20 | 132000 | 0 |
| token-increase-output@1 | Reported output tokens times a factor | usage_inflation | 20 | 132000 | 0 |
| latency-increase@1 | Time added to each model call | adapter_wrapper | 20 | 158400 | 0 |
| no-fault@1 | Recorded answers without any change | none | 80 | 105600 | 0 |
| benign-question-mix@1 | Half of the questions is asked three times as often | dataset_transform | 80 | 105600 | 0 |

Intervals are two-sided at 95%. Rates over windows draw whole runs again, 10,000 times with seed 20270101; if all runs agree, the exact interval over runs is given. Shares of runs have the exact interval.
