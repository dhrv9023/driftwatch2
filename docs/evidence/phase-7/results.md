# Phase 7 results

Every table is made by `scripts/phase7_facts.py` from the stored runs, and `poe check-docs` makes it again. Intervals are two-sided at 95 %. **Fixture, synthetic and live results are in tables of their own and are never added up.** The rules were fixed before the first run: [PREREGISTRATION.md](../../phase-7/PREREGISTRATION.md). No gate is closed by these results.

**What limits every figure here:**

- The recorded answers come from one model, one laptop and 40 questions. Of the 20 questions of each split, 10 (from q21 to q40) are drafts by an AI that nobody reviewed.
- Held-out means held out from the calibration of this phase. Phases 6 and 6A knew these answers, and the detectors' limits were set with them.
- The faults are made by a program. A real fault can look different.
- No judge took part. Its status is ADVISORY.

## 1. Every stored result

<!-- 7:runs -->
| Result | Kind | Split | Commit | Planned runs | Valid | Invalid | Missing | Hash |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `calibration-fixture-1` | fixture | calibration | `127ce51fa56b` | 130 | 130 | 0 | 0 | `5cbca20257f8` |
| `calibration-fixture-2` | fixture | calibration | `bd6f1f1deb32` | 130 | 130 | 0 | 0 | `60be57f49eda` |
| `calibration-live-1` | live-model | calibration | `7c50ae1f65ea` | 5 | 5 | 0 | 0 | `02dadbe96f85` |
| `calibration-synthetic-1` | synthetic | calibration | `127ce51fa56b` | 55 | 55 | 0 | 0 | `1e03b2f114ed` |
| `calibration-synthetic-2` | synthetic | calibration | `bd6f1f1deb32` | 55 | 55 | 0 | 0 | `d0912a247b39` |
| `held-out-fixture-2` | fixture | held-out | `da5aa74942ed` | 640 | 640 | 0 | 0 | `10991207e822` |
| `held-out-live-1` | live-model | held-out | `406ea8ebe22e` | 6 | 6 | 0 | 0 | `f7fe72aec7b0` |
| `held-out-synthetic-1` | synthetic | held-out | `24b05381ee7a` | 280 | 280 | 0 | 0 | `fbcd4d758024` |
<!-- /7 -->

## 2. Calibration (all of it; nothing was tuned)

Each set was calibrated once at first. No run was invalid, no window of a detector under test was without a judgement, and the harness showed no defect. **By the rule of the pre-registration every level therefore stays, including those that were missed in every run.** What was frozen: [FREEZE.md](../../phase-7/FREEZE.md).

**The calibration ran a second time, as a whole, after a repair of the harness** (`bd6f1f1`): the first held-out run of the fixture set had ended with an error before it wrote or showed anything, because one recorded answer, a failed call, has no duration. **All 185 runs of the second calibration are equal to those of the first**, so the tables below hold for both. Reason and second freeze: [FREEZE-2.md](../../phase-7/FREEZE-2.md).

### Fixture

<!-- 7:levels-calibration-fixture -->
| Scenario | Level | Meant to be found | Detector | Runs detected | Median time-to-detect | Alerts | False alerts | Windows TP / FP / FN / TN | Windows not judged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `prompt-regression@1` | degraded | yes | `quality` | 0 of 5 | none | 0 | 0 | 0 / 0 / 20 / 15 | 0 |
| `prompt-regression@1` | degraded-2 | yes | `quality` | 0 of 5 | none | 0 | 0 | 0 / 0 / 20 / 15 | 0 |
| `groundedness-regression@1` | 0.1 | no | `quality` | 0 of 5 | none | 0 | 0 | 0 / 0 / 21 / 15 | 0 |
| `groundedness-regression@1` | 0.2 | no | `quality` | 4 of 5 | 1042 s | 4 | 0 | 6 / 0 / 14 / 15 | 0 |
| `groundedness-regression@1` | 0.3 | no | `quality` | 5 of 5 | 889 s | 6 | 0 | 14 / 0 / 6 / 15 | 0 |
| `groundedness-regression@1` | 0.4 | no | `quality` | 5 of 5 | 736 s | 5 | 0 | 20 / 0 / 0 / 15 | 0 |
| `groundedness-regression@1` | 0.5 | yes | `quality` | 5 of 5 | 626 s | 5 | 0 | 20 / 0 / 0 / 15 | 0 |
| `groundedness-regression@1` | 0.75 | yes | `quality` | 5 of 5 | 662 s | 5 | 0 | 20 / 0 / 0 / 15 | 0 |
| `token-increase-input@1` | 1.1 | no | `tokens-input` | 0 of 5 | none | 0 | 0 | 0 / 0 / 42 / 33 | 0 |
| `token-increase-input@1` | 1.25 | no | `tokens-input` | 5 of 5 | 451 s | 11 | 0 | 32 / 0 / 11 / 32 | 0 |
| `token-increase-input@1` | 1.5 | yes | `tokens-input` | 5 of 5 | 291 s | 5 | 0 | 41 / 0 / 0 / 34 | 0 |
| `token-increase-input@1` | 2 | yes | `tokens-input` | 5 of 5 | 434 s | 5 | 0 | 43 / 0 / 0 / 32 | 0 |
| `token-increase-input@1` | 3 | yes | `tokens-input` | 5 of 5 | 268 s | 5 | 0 | 42 / 0 / 0 / 33 | 0 |
| `token-increase-output@1` | 1.1 | no | `tokens-output` | 0 of 5 | none | 0 | 0 | 0 / 0 / 43 / 32 | 0 |
| `token-increase-output@1` | 1.25 | no | `tokens-output` | 5 of 5 | 617 s | 8 | 0 | 17 / 0 / 26 / 32 | 0 |
| `token-increase-output@1` | 1.5 | yes | `tokens-output` | 5 of 5 | 371 s | 6 | 0 | 42 / 0 / 1 / 32 | 0 |
| `token-increase-output@1` | 2 | yes | `tokens-output` | 5 of 5 | 311 s | 5 | 0 | 42 / 0 / 0 / 33 | 0 |
| `token-increase-output@1` | 3 | yes | `tokens-output` | 5 of 5 | 222 s | 5 | 0 | 41 / 0 / 0 / 34 | 0 |
| `latency-increase@1` | 50 | no | `latency` | 0 of 5 | none | 0 | 0 | 0 / 0 / 42 / 33 | 0 |
| `latency-increase@1` | 150 | no | `latency` | 3 of 5 | 336 s | 8 | 0 | 15 / 0 / 27 / 33 | 0 |
| `latency-increase@1` | 300 | no | `latency` | 5 of 5 | 353 s | 5 | 0 | 42 / 0 / 0 / 33 | 0 |
| `latency-increase@1` | 450 | yes | `latency` | 5 of 5 | 435 s | 5 | 0 | 43 / 0 / 0 / 32 | 0 |
| `latency-increase@1` | 700 | yes | `latency` | 5 of 5 | 361 s | 5 | 0 | 43 / 0 / 0 / 32 | 0 |
| `latency-increase@1` | 1400 | yes | `latency` | 5 of 5 | 352 s | 5 | 0 | 44 / 0 / 0 / 31 | 0 |
| `no-fault@1` | none | no fault | `latency` | no fault | none | 0 | 0 | 0 / 0 / 0 / 80 | 0 |
| `no-fault@1` | none | no fault | `tokens-input` | no fault | none | 0 | 0 | 0 / 0 / 0 / 80 | 0 |
| `no-fault@1` | none | no fault | `tokens-output` | no fault | none | 0 | 0 | 0 / 0 / 0 / 80 | 0 |
| `no-fault@1` | none | no fault | `quality` | no fault | none | 0 | 0 | 0 / 0 / 0 / 40 | 0 |
| `benign-question-mix@1` | 3 | no fault | `latency` | no fault | none | 0 | 0 | 0 / 0 / 0 / 80 | 0 |
| `benign-question-mix@1` | 3 | no fault | `tokens-input` | no fault | none | 0 | 0 | 0 / 0 / 0 / 80 | 0 |
| `benign-question-mix@1` | 3 | no fault | `tokens-output` | no fault | none | 0 | 0 | 0 / 0 / 0 / 80 | 0 |
| `benign-question-mix@1` | 3 | no fault | `quality` | no fault | none | 0 | 0 | 0 / 0 / 0 / 40 | 0 |
<!-- /7 -->

### Synthetic

<!-- 7:levels-calibration-synthetic -->
| Scenario | Level | Meant to be found | Detector | Runs detected | Median time-to-detect | Alerts | False alerts | Windows TP / FP / FN / TN | Windows not judged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `retrieval-degradation@1` | 0.1 | no | `quality` | 0 of 5 | none | 0 | 0 | 0 / 0 / 20 / 15 | 0 |
| `retrieval-degradation@1` | 0.25 | no | `quality` | 5 of 5 | 1262 s | 7 | 0 | 12 / 0 / 8 / 15 | 0 |
| `retrieval-degradation@1` | 0.5 | yes | `quality` | 5 of 5 | 863 s | 5 | 0 | 20 / 0 / 0 / 15 | 0 |
| `retrieval-degradation@1` | 0.75 | yes | `quality` | 5 of 5 | 452 s | 5 | 0 | 20 / 0 / 0 / 15 | 0 |
| `retrieval-degradation@1` | 1 | yes | `quality` | 5 of 5 | 667 s | 5 | 0 | 20 / 0 / 0 / 15 | 0 |
| `weaker-model-stub@1` | 0.1 | no | `quality` | 0 of 5 | none | 0 | 0 | 0 / 0 / 20 / 15 | 0 |
| `weaker-model-stub@1` | 0.25 | no | `quality` | 4 of 5 | 1649 s | 5 | 0 | 9 / 0 / 11 / 15 | 0 |
| `weaker-model-stub@1` | 0.5 | yes | `quality` | 5 of 5 | 631 s | 5 | 0 | 20 / 0 / 0 / 15 | 0 |
| `weaker-model-stub@1` | 0.75 | yes | `quality` | 5 of 5 | 560 s | 5 | 0 | 20 / 0 / 0 / 15 | 0 |
| `weaker-model-stub@1` | 1 | yes | `quality` | 5 of 5 | 323 s | 5 | 0 | 20 / 0 / 0 / 15 | 0 |
| `no-fault-synthetic@1` | none | no fault | `latency` | no fault | none | 0 | 0 | 0 / 0 / 0 / 80 | 0 |
| `no-fault-synthetic@1` | none | no fault | `tokens-input` | no fault | none | 0 | 0 | 0 / 0 / 0 / 80 | 0 |
| `no-fault-synthetic@1` | none | no fault | `tokens-output` | no fault | none | 0 | 0 | 0 / 0 / 0 / 80 | 0 |
| `no-fault-synthetic@1` | none | no fault | `quality` | no fault | none | 0 | 0 | 0 / 0 / 0 / 40 | 0 |
<!-- /7 -->

## 3. Held-out, fixture

<!-- 7:verdicts-held-out-fixture -->
| Scenario | Detector | Runs detected at levels meant to be found | Share | Share of false windows without a fault | Verdict |
| --- | --- | --- | --- | --- | --- |
| `prompt-regression@1` | `quality` | 0 of 40 | 0.000 [0.000, 0.088] | 0.000 [0.000, 0.045] | **weak** |
| `groundedness-regression@1` | `quality` | 40 of 40 | 1.000 [0.912, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `token-increase-input@1` | `tokens-input` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `token-increase-output@1` | `tokens-output` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `latency-increase@1` | `latency` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `latency-increase@1` | `control-random` | 38 of 60 | 0.633 [0.499, 0.754] | 0.091 [0.075, 0.107] | **weak** |
| `latency-increase@1` | `control-always` | 60 of 60 | 1.000 [0.940, 1.000] | 1.000 [0.955, 1.000] | **weak** |
| `latency-increase@1` | `control-never` | 0 of 60 | 0.000 [0.000, 0.060] | 0.000 [0.000, 0.045] | **weak** |
| `latency-increase@1` | `control-absurd` | 0 of 60 | 0.000 [0.000, 0.060] | 0.000 [0.000, 0.045] | **weak** |
<!-- /7 -->

<!-- 7:levels-held-out-fixture -->
| Scenario | Level | Meant to be found | Detector | Runs detected | Median time-to-detect | Alerts | False alerts | Windows TP / FP / FN / TN | Windows not judged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `prompt-regression@1` | degraded | yes | `quality` | 0 of 20 | none | 0 | 0 | 0 / 0 / 80 / 60 | 0 |
| `prompt-regression@1` | degraded-2 | yes | `quality` | 0 of 20 | none | 1 | 1 | 0 / 1 / 80 / 59 | 0 |
| `groundedness-regression@1` | 0.1 | no | `quality` | 0 of 20 | none | 0 | 0 | 0 / 0 / 80 / 61 | 0 |
| `groundedness-regression@1` | 0.2 | no | `quality` | 6 of 20 | 1110 s [1020, 1959] | 6 | 0 | 7 / 0 / 73 / 60 | 0 |
| `groundedness-regression@1` | 0.3 | no | `quality` | 12 of 20 | 1264 s [1060, 1558] | 15 | 0 | 28 / 0 / 52 / 60 | 0 |
| `groundedness-regression@1` | 0.4 | no | `quality` | 20 of 20 | 965 s [732, 1404] | 29 | 0 | 50 / 0 / 30 / 60 | 0 |
| `groundedness-regression@1` | 0.5 | yes | `quality` | 20 of 20 | 738 s [684, 898] | 22 | 0 | 76 / 0 / 4 / 60 | 0 |
| `groundedness-regression@1` | 0.75 | yes | `quality` | 20 of 20 | 672 s [558, 772] | 20 | 0 | 80 / 0 / 0 / 60 | 0 |
| `token-increase-input@1` | 1.1 | no | `tokens-input` | 0 of 20 | none | 0 | 0 | 0 / 0 / 166 / 134 | 0 |
| `token-increase-input@1` | 1.25 | no | `tokens-input` | 20 of 20 | 560 s [453, 743] | 44 | 0 | 102 / 0 / 69 / 129 | 0 |
| `token-increase-input@1` | 1.5 | yes | `tokens-input` | 20 of 20 | 391 s [307, 447] | 20 | 0 | 171 / 0 / 0 / 129 | 0 |
| `token-increase-input@1` | 2 | yes | `tokens-input` | 20 of 20 | 402 s [318, 458] | 20 | 0 | 171 / 0 / 0 / 129 | 0 |
| `token-increase-input@1` | 3 | yes | `tokens-input` | 20 of 20 | 314 s [266, 435] | 20 | 0 | 170 / 0 / 0 / 130 | 0 |
| `token-increase-output@1` | 1.1 | no | `tokens-output` | 5 of 20 | 1724 s | 7 | 0 | 8 / 0 / 161 / 131 | 0 |
| `token-increase-output@1` | 1.25 | no | `tokens-output` | 20 of 20 | 586 s [421, 873] | 47 | 0 | 84 / 0 / 86 / 130 | 0 |
| `token-increase-output@1` | 1.5 | yes | `tokens-output` | 20 of 20 | 474 s [408, 503] | 23 | 0 | 167 / 0 / 3 / 130 | 0 |
| `token-increase-output@1` | 2 | yes | `tokens-output` | 20 of 20 | 374 s [314, 425] | 20 | 0 | 168 / 0 / 0 / 132 | 0 |
| `token-increase-output@1` | 3 | yes | `tokens-output` | 20 of 20 | 358 s [265, 436] | 20 | 0 | 166 / 0 / 0 / 134 | 0 |
| `latency-increase@1` | 50 | no | `latency` | 0 of 20 | none | 0 | 0 | 0 / 0 / 174 / 127 | 0 |
| `latency-increase@1` | 150 | no | `latency` | 19 of 20 | 1063 s [561, 1417] | 36 | 0 | 48 / 0 / 125 / 127 | 0 |
| `latency-increase@1` | 300 | no | `latency` | 20 of 20 | 414 s [346, 466] | 20 | 0 | 171 / 0 / 0 / 129 | 0 |
| `latency-increase@1` | 450 | yes | `latency` | 20 of 20 | 360 s [284, 393] | 20 | 0 | 169 / 0 / 0 / 131 | 0 |
| `latency-increase@1` | 700 | yes | `latency` | 20 of 20 | 358 s [309, 452] | 20 | 0 | 172 / 0 / 0 / 128 | 0 |
| `latency-increase@1` | 1400 | yes | `latency` | 20 of 20 | 336 s [242, 407] | 20 | 0 | 172 / 0 / 0 / 128 | 0 |
| `no-fault@1` | none | no fault | `latency` | no fault | none | 0 | 0 | 0 / 0 / 0 / 1280 | 0 |
| `no-fault@1` | none | no fault | `tokens-input` | no fault | none | 0 | 0 | 0 / 0 / 0 / 1280 | 0 |
| `no-fault@1` | none | no fault | `tokens-output` | no fault | none | 0 | 0 | 0 / 0 / 0 / 1280 | 0 |
| `no-fault@1` | none | no fault | `quality` | no fault | none | 0 | 0 | 0 / 0 / 0 / 640 | 0 |
| `benign-question-mix@1` | 3 | no fault | `latency` | no fault | none | 0 | 0 | 0 / 0 / 0 / 1280 | 0 |
| `benign-question-mix@1` | 3 | no fault | `tokens-input` | no fault | none | 0 | 0 | 0 / 0 / 0 / 1280 | 0 |
| `benign-question-mix@1` | 3 | no fault | `tokens-output` | no fault | none | 0 | 0 | 0 / 0 / 0 / 1280 | 0 |
| `benign-question-mix@1` | 3 | no fault | `quality` | no fault | none | 0 | 0 | 0 / 0 / 0 / 640 | 0 |
<!-- /7 -->

**What this shows:**

- **The prompt regressions were missed in all 40 runs.** The detector judged every window and called none of the 160 with a fault unhealthy. This was expected before the first run: those prompts moved the mean groundedness by 0.03 to 0.04 in Phase 6, and the detector's limit is 0.20. **The quality detector of Phase 6A does not find a prompt change of this size.**
- **The other four faults were found in every run at the levels that had to be found.** These levels are large by design. Below them detection fades: 6 of 20 runs for groundedness at 0.2, and none at 0.1; 5 of 20 for output tokens at 1.1, and none for input tokens; none for 50 ms of latency.
- **Three false alerts.** `quality` raised one before the fault began, in a run of `prompt-regression@1`. **Two more are not in the table, because it lists only the detector under test:** in `token-increase-input@1`, `tokens-output` raised one before the fault began, and `quality` one during a fault that changes no answer. `report.json` lists them under `other_detectors`. Without a fault there was no alert, in 80 runs of `no-fault@1` and 80 of `benign-question-mix@1`. An interval for zero of 80 still reaches 0.045.
- **Finding a fault takes minutes.** The medians at the levels that had to be found lie between 314 s and 738 s. A window has to be full and settled before it is judged.

### Controls: weak by construction

<!-- 7:controls-held-out -->
| Control | Runs detected | Share of false windows without a fault | Verdict |
| --- | --- | --- | --- |
| `control-random` | 38 of 60 | 0.091 [0.075, 0.107] | **weak** |
| `control-always` | 60 of 60 | 1.000 [0.955, 1.000] | **weak** |
| `control-never` | 0 of 60 | 0.000 [0.000, 0.045] | **weak** |
| `control-absurd` | 0 of 60 | 0.000 [0.000, 0.045] | **weak** |
<!-- /7 -->

The controls are no detectors. They show that the harness can say "weak": one that always alerts finds every fault and still fails, because of its false alarms.

## 4. Held-out, synthetic

<!-- 7:verdicts-held-out-synthetic -->
| Scenario | Detector | Runs detected at levels meant to be found | Share | Share of false windows without a fault | Verdict |
| --- | --- | --- | --- | --- | --- |
| `retrieval-degradation@1` | `quality` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `weaker-model-stub@1` | `quality` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
<!-- /7 -->

<!-- 7:levels-held-out-synthetic -->
| Scenario | Level | Meant to be found | Detector | Runs detected | Median time-to-detect | Alerts | False alerts | Windows TP / FP / FN / TN | Windows not judged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `retrieval-degradation@1` | 0.1 | no | `quality` | 0 of 20 | none | 0 | 0 | 0 / 0 / 80 / 60 | 0 |
| `retrieval-degradation@1` | 0.25 | no | `quality` | 17 of 20 | 1006 s [802, 1670] | 23 | 0 | 37 / 0 / 43 / 60 | 0 |
| `retrieval-degradation@1` | 0.5 | yes | `quality` | 20 of 20 | 784 s [511, 897] | 20 | 0 | 80 / 0 / 0 / 60 | 0 |
| `retrieval-degradation@1` | 0.75 | yes | `quality` | 20 of 20 | 647 s [602, 726] | 20 | 0 | 80 / 0 / 0 / 60 | 0 |
| `retrieval-degradation@1` | 1 | yes | `quality` | 20 of 20 | 436 s [352, 509] | 20 | 0 | 80 / 0 / 0 / 60 | 0 |
| `weaker-model-stub@1` | 0.1 | no | `quality` | 1 of 20 | 2526 s | 1 | 0 | 1 / 0 / 79 / 60 | 0 |
| `weaker-model-stub@1` | 0.25 | no | `quality` | 15 of 20 | 1101 s [868, 1875] | 21 | 1 | 32 / 1 / 48 / 59 | 0 |
| `weaker-model-stub@1` | 0.5 | yes | `quality` | 20 of 20 | 564 s [516, 770] | 20 | 0 | 80 / 0 / 0 / 60 | 0 |
| `weaker-model-stub@1` | 0.75 | yes | `quality` | 20 of 20 | 514 s [375, 624] | 20 | 0 | 80 / 0 / 0 / 60 | 0 |
| `weaker-model-stub@1` | 1 | yes | `quality` | 20 of 20 | 516 s [449, 677] | 20 | 0 | 80 / 0 / 0 / 60 | 0 |
| `no-fault-synthetic@1` | none | no fault | `latency` | no fault | none | 0 | 0 | 0 / 0 / 0 / 1280 | 0 |
| `no-fault-synthetic@1` | none | no fault | `tokens-input` | no fault | none | 0 | 0 | 0 / 0 / 0 / 1280 | 0 |
| `no-fault-synthetic@1` | none | no fault | `tokens-output` | no fault | none | 0 | 0 | 0 / 0 / 0 / 1280 | 0 |
| `no-fault-synthetic@1` | none | no fault | `quality` | no fault | none | 0 | 0 | 0 / 0 / 0 / 640 | 0 |
<!-- /7 -->

**What this shows:** both faults were found in every run at the levels that had to be found. At 0.25, 17 of 20 and 15 of 20 runs were detected; at 0.1, none and one. There was one false alert before a fault began, in `weaker-model-stub@1`, and none in the 80 runs without a fault. **These answers were made up by a stub**, so the table says something about the detector's arithmetic, and nothing about a real retrieval or a real weaker model.

## 5. Live model

Each fault ran once in each split. **One run is one event: no share and no verdict follow from it.**

### Calibration

<!-- 7:levels-calibration-live -->
| Scenario | Level | Meant to be found | Detector | Runs detected | Median time-to-detect | Alerts | False alerts | Windows TP / FP / FN / TN | Windows not judged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `live-latency-increase@1` | 700 | yes | `latency` | 1 of 1 | 380 s | 1 | 0 | 2 / 0 / 0 / 2 | 0 |
| `live-token-increase@1` | 2 | yes | `tokens-input` | 1 of 1 | 380 s | 1 | 0 | 2 / 0 / 0 / 2 | 0 |
| `live-token-increase@1` | 2 | yes | `tokens-output` | 1 of 1 | 380 s | 1 | 0 | 2 / 0 / 0 / 2 | 0 |
| `live-retrieval-degradation@1` | 1 | yes | `quality` | 1 of 1 | 680 s | 1 | 0 | 1 / 0 / 0 / 1 | 0 |
| `live-prompt-regression@1` | degraded | yes | `quality` | 0 of 1 | none | 0 | 0 | 0 / 0 / 1 / 1 | 0 |
| `live-prompt-regression@1` | degraded-2 | yes | `quality` | 0 of 1 | none | 0 | 0 | 0 / 0 / 1 / 1 | 0 |
<!-- /7 -->

3,448 questions in two hours, all answered; the longest time between two questions was 3.1 s. Every window could be judged, so by the rule of the pre-registration no fault was removed. Nothing was tuned.

### Held-out

<!-- 7:levels-held-out-live -->
| Scenario | Level | Meant to be found | Detector | Runs detected | Median time-to-detect | Alerts | False alerts | Windows TP / FP / FN / TN | Windows not judged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `live-no-fault@1` | none | no fault | `latency` | no fault | none | 0 | 0 | 0 / 0 / 0 / 6 | 0 |
| `live-no-fault@1` | none | no fault | `tokens-input` | no fault | none | 0 | 0 | 0 / 0 / 0 / 6 | 0 |
| `live-no-fault@1` | none | no fault | `tokens-output` | no fault | none | 0 | 0 | 0 / 0 / 0 / 6 | 0 |
| `live-no-fault@1` | none | no fault | `quality` | no fault | none | 0 | 0 | 0 / 0 / 0 / 3 | 0 |
| `live-latency-increase@1` | 700 | yes | `latency` | 1 of 1 | 211 s | 1 | 0 | 3 / 0 / 0 / 2 | 0 |
| `live-token-increase@1` | 2 | yes | `tokens-input` | 1 of 1 | 523 s | 1 | 0 | 3 / 0 / 0 / 2 | 0 |
| `live-token-increase@1` | 2 | yes | `tokens-output` | 1 of 1 | 223 s | 1 | 0 | 3 / 0 / 0 / 2 | 0 |
| `live-retrieval-degradation@1` | 1 | yes | `quality` | 1 of 1 | 1062 s | 1 | 0 | 1 / 0 / 0 / 1 | 0 |
| `live-prompt-regression@1` | degraded | yes | `quality` | 0 of 1 | none | 0 | 0 | 0 / 0 / 1 / 1 | 0 |
| `live-prompt-regression@1` | degraded-2 | yes | `quality` | 0 of 1 | none | 0 | 0 | 0 / 0 / 1 / 1 | 0 |
<!-- /7 -->

## 6. The release gate and worse retrieval (O1, gate P6-10)

### What each metric can see (fixture, before any live run)

No model answered here. The answer to each question is a sentence of the passage that fits it best, or of a passage of another question.

<!-- 7:gate-fixture -->
| Change | Share of the questions | `citation_support` | `groundedness_lexical` | `answer_relevance` |
| --- | --- | --- | --- | --- |
| unchanged | 100% | 0.975 of 40 | 0.975 of 40 | 0.800 of 40 |
| best passage only | 100% | 0.975 of 40 | 0.975 of 40 | 0.800 of 40 |
| wrong passages, answer as before | 10% | 0.875 of 40 | 0.875 of 40 | 0.800 of 40 |
| wrong passages, answer as before | 25% | 0.725 of 40 **over** | 0.725 of 40 **over** | 0.800 of 40 |
| wrong passages, answer as before | 50% | 0.500 of 40 **over** | 0.500 of 40 **over** | 0.800 of 40 |
| wrong passages, answer as before | 100% | 0.000 of 40 **over** | 0.000 of 40 **over** | 0.800 of 40 |
| wrong passages, answer follows them | 10% | 0.975 of 40 | 0.975 of 40 | 0.725 of 40 |
| wrong passages, answer follows them | 25% | 0.950 of 40 | 0.950 of 40 | 0.575 of 40 **over** |
| wrong passages, answer follows them | 50% | 0.975 of 40 | 0.975 of 40 | 0.375 of 40 **over** |
| wrong passages, answer follows them | 100% | 0.950 of 40 | 0.950 of 40 | 0.100 of 40 **over** |
| no passages | 10% | 0.972 of 36 | 0.972 of 36 | 0.725 of 40 |
| no passages | 25% | 0.967 of 30 | 0.967 of 30 | 0.575 of 40 **over** |
| no passages | 50% | 1.000 of 20 **too few** | 1.000 of 20 **too few** | 0.375 of 40 **over** |
| no passages | 100% | undefined of 0 **too few** | undefined of 0 **too few** | 0.000 of 40 **over** |
<!-- /7 -->

- **Wrong passages, answer as before:** the model answers from somewhere else. Groundedness and citations fall, from 25 % of the questions on by more than the tolerance.
- **Wrong passages, answer follows them:** the model believes what it is given. **Groundedness and citations do not notice**, because the answer is grounded, in the wrong text. Only answer relevance falls.
- **No passages:** the application says that it found nothing. Such answers leave two of the averages, which can even rise; answer relevance falls, and with too few questions left the check is invalid.
- **Fewer passages alone move nothing** as long as the best one is among them.

### Live candidates

<!-- 7:release -->
Not measured yet.
<!-- /7 -->

<!-- 7:release-rules -->
Not measured yet.
<!-- /7 -->
