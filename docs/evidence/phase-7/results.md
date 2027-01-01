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

**Runs and false alerts of the held-out split by kind** (added 2027-01-01, audit finding B-2; there is no sum on purpose):

<!-- 7:by-kind -->
| Kind | Runs without a fault | Runs with a harmless change | Runs with a fault | False alerts in the runs without a fault or with a harmless change | False alerts of a tested detector in runs with a fault | Alerts of another detector in runs with a fault |
| --- | --- | --- | --- | --- | --- | --- |
| fixture | 80 | 80 | 480 | 0 | 1 | 2 |
| synthetic | 80 | 0 | 200 | 0 | 1 | 0 |
| live-model | 1 | 0 | 5 | 0 | 0 | 0 |
<!-- /7 -->

## 2. Calibration (all of it; nothing was tuned)

Each set was calibrated once at first. No fixture run and no synthetic run was invalid, no window of a detector under test was without a judgement, and the harness showed no defect. **By the rule of the pre-registration every level therefore stays, including those that were missed in every run.** What was frozen: [FREEZE.md](../../phase-7/FREEZE.md).

**The calibration ran a second time, as a whole, after a repair of the harness** (`bd6f1f1`): the first held-out run of the fixture set had ended with an error before it wrote or showed anything, because one recorded answer, a failed call, has no duration. **All runs of the second calibration, 130 fixture runs and 55 synthetic runs, are equal to those of the first**, so the tables below hold for both. Reason and second freeze: [FREEZE-2.md](../../phase-7/FREEZE-2.md).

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

- **The prompt regressions were missed in all 40 runs.** The detector judged every window and called none of the 160 with a fault unhealthy. This was expected before the first run. **These are two cases, 20 runs each** (post-hoc, [addendum](../../phase-7/ADDENDUM-2027-01-01.md) section 1): `degraded` lowers the mean groundedness by 0.036, where the detector's limit is 0.20; `degraded-2` raises it, so a detector that looks for a fall cannot find it, and its runs are no evidence of a missed loss. **The quality detector of Phase 6A does not find a loss as small as that of `degraded`.**
- **The other four faults were found in every run at the levels that had to be found.** These levels are large by design. Below them detection fades: 6 of 20 runs for groundedness at 0.2, and none at 0.1; 5 of 20 for output tokens at 1.1, and none for input tokens; none for 50 ms of latency.
- **Three false alerts.** `quality` raised one before the fault began, in a run of `prompt-regression@1`. **Two more are not in the table, because it lists only the detector under test:** in `token-increase-input@1`, `tokens-output` raised one before the fault began, and `quality` one during a fault that changes no answer. `report.json` lists them under `other_detectors`. Without a fault there was no alert, in 80 runs of `no-fault@1` and 80 of `benign-question-mix@1`. An interval for zero of 80 still reaches 0.045.
- **Finding a fault takes minutes.** The medians at the levels that had to be found lie between 314 s and 738 s. A window has to be full and settled before it is judged.

### The two degraded prompts apart (post-hoc, added 2027-01-01)

<!-- 7:prompts -->
| Kind | Split | Prompt | Runs found | Exact 95 % interval of the share | Change of groundedness in the recorded answers |
| --- | --- | --- | --- | --- | --- |
| fixture | calibration | `degraded` | 0 of 5 | 0.000 to 0.522 | -0.022 |
| fixture | calibration | `degraded-2` | 0 of 5 | 0.000 to 0.522 | +0.009 |
| fixture | held-out | `degraded` | 0 of 20 | 0.000 to 0.168 | -0.036 |
| fixture | held-out | `degraded-2` | 0 of 20 | 0.000 to 0.168 | +0.073 |
| live-model | calibration | `degraded` | 0 of 1 | none: one run | not stored |
| live-model | calibration | `degraded-2` | 0 of 1 | none: one run | not stored |
| live-model | held-out | `degraded` | 0 of 1 | none: one run | not stored |
| live-model | held-out | `degraded-2` | 0 of 1 | none: one run | not stored |
<!-- /7 -->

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

6,023 questions in three and a half hours. What was seen, each time once:

- **Found in both sessions:** 700 ms more for each model call, doubled token counts, and wrong passages for every question. These are the first live runs in which the detectors of Phase 6A caught a fault.
- **Missed in both sessions: both degraded prompts.** This agrees with the recorded answers in section 3, where only the first of them lowers groundedness.
- **No false alert**, neither in the 30 minutes without a fault nor before a fault began. The model repeats itself, so real traffic would be less quiet.
- **47 questions failed, and no detector reported it.** Each was the same question of its block: `q07` in 22 of 22 cases with wrong passages, and `q15` in 25 of 25 cases with `degraded-2`. Without a fault none failed. So the faults caused them. Why the model call failed was not stored. The detectors count failed requests and have no rule for them: **there is no detector for failed requests** (Phase 7B is proposed, owner decision O2).
- **Time-to-detect is mostly waiting for a full window.** It was 211 s to 1,062 s here and 380 s to 680 s in the calibration, for the same faults.

The same stored result was reported twice more, in two processes: every export is identical ([twice-held-out-live.json](outputs/twice-held-out-live.json)).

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
| Candidate | Release | Run valid | Outcome | Exit code | Reasons |
| --- | --- | --- | --- | --- | --- |
| `r1-one-passage` | `sample-rag@2` | yes | inconclusive | 12 | `interval_too_wide` (quality:answer_relevance:regression), `interval_too_wide` (quality:citation_support:regression), `interval_too_wide` (quality:groundedness_lexical:regression) |
| `r2-one-small-passage` | `sample-rag@3` | yes | inconclusive | 12 | `interval_too_wide` (quality:answer_relevance:regression), `interval_too_wide` (quality:citation_support:regression), `interval_too_wide` (quality:groundedness_lexical:regression) |
| `r3-nothing-found` | `sample-rag@4` | yes | invalid | 11 | `insufficient_sample` (quality:citation_support:regression), `insufficient_sample` (quality:groundedness_lexical:minimum), `insufficient_sample` (quality:groundedness_lexical:regression), `quality_regression` (quality:answer_relevance:regression) |
| `h1-same-content` | `sample-rag-copy@1` | yes | pass | 0 | `within_policy` |
| `h2-five-passages` | `sample-rag@5` | yes | inconclusive | 12 | `interval_too_wide` (quality:citation_support:regression) |
<!-- /7 -->

<!-- 7:release-rules -->
| Candidate | Rule | Verdict | Baseline | Candidate's figure | Judged value | Interval | Limit | Questions counted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `h1-same-content` | `quality:groundedness_lexical:regression` | pass | 0.675 | 0.675 | 0.000 | 0.000 to 0.000 | 0.100 | 40 |
| `h1-same-content` | `quality:groundedness_lexical:minimum` | pass | 0.675 | 0.675 | 0.675 | 0.525 to 0.812 | 0.300 | 40 |
| `h1-same-content` | `quality:citation_support:regression` | pass | 0.537 | 0.537 | 0.000 | 0.000 to 0.000 | 0.100 | 40 |
| `h1-same-content` | `quality:answer_relevance:regression` | pass | 0.775 | 0.775 | 0.000 | 0.000 to 0.000 | 0.100 | 40 |
| `h1-same-content` | `cost:per_request` | pass | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 0.010 | 40 |
| `h1-same-content` | `latency:p95_ratio` | pass | 974.088 | 963.328 | 0.989 | 0.959 to 1.029 | 1.500 | 40 |
| `h1-same-content` | `latency:p95_ms` | pass | 974.088 | 963.328 | 963.328 | 792.182 to 1600.944 | 5000.000 | 40 |
| `h2-five-passages` | `quality:groundedness_lexical:regression` | pass | 0.658 | 0.675 | 0.017 | -0.100 to 0.138 | 0.100 | 40 |
| `h2-five-passages` | `quality:groundedness_lexical:minimum` | pass | 0.658 | 0.675 | 0.675 | 0.525 to 0.812 | 0.300 | 40 |
| `h2-five-passages` | `quality:citation_support:regression` | inconclusive | 0.521 | 0.525 | 0.004 | -0.138 to 0.142 | 0.100 | 40 |
| `h2-five-passages` | `quality:answer_relevance:regression` | pass | 0.775 | 0.800 | 0.025 | -0.050 to 0.125 | 0.100 | 40 |
| `h2-five-passages` | `cost:per_request` | pass | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 0.010 | 40 |
| `h2-five-passages` | `latency:p95_ratio` | pass | 941.149 | 1030.991 | 1.095 | 1.026 to 1.161 | 1.500 | 40 |
| `h2-five-passages` | `latency:p95_ms` | pass | 941.149 | 1030.991 | 1030.991 | 901.391 to 1636.860 | 5000.000 | 40 |
| `r1-one-passage` | `quality:groundedness_lexical:regression` | inconclusive | 0.675 | 0.600 | -0.075 | -0.237 to 0.087 | 0.100 | 40 |
| `r1-one-passage` | `quality:groundedness_lexical:minimum` | pass | 0.675 | 0.600 | 0.600 | 0.450 to 0.750 | 0.300 | 40 |
| `r1-one-passage` | `quality:citation_support:regression` | inconclusive | 0.546 | 0.600 | 0.054 | -0.113 to 0.225 | 0.100 | 40 |
| `r1-one-passage` | `quality:answer_relevance:regression` | inconclusive | 0.767 | 0.650 | -0.117 | -0.250 to 0.008 | 0.100 | 40 |
| `r1-one-passage` | `cost:per_request` | pass | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 0.010 | 40 |
| `r1-one-passage` | `latency:p95_ratio` | pass | 1120.748 | 996.850 | 0.889 | 0.555 to 1.072 | 1.500 | 40 |
| `r1-one-passage` | `latency:p95_ms` | pass | 1120.748 | 996.850 | 996.850 | 812.890 to 1244.151 | 5000.000 | 40 |
| `r2-one-small-passage` | `quality:groundedness_lexical:regression` | inconclusive | 0.675 | 0.575 | -0.100 | -0.275 to 0.075 | 0.100 | 40 |
| `r2-one-small-passage` | `quality:groundedness_lexical:minimum` | pass | 0.675 | 0.575 | 0.575 | 0.425 to 0.725 | 0.300 | 40 |
| `r2-one-small-passage` | `quality:citation_support:regression` | inconclusive | 0.546 | 0.575 | 0.029 | -0.150 to 0.208 | 0.100 | 40 |
| `r2-one-small-passage` | `quality:answer_relevance:regression` | inconclusive | 0.775 | 0.667 | -0.108 | -0.258 to 0.042 | 0.100 | 40 |
| `r2-one-small-passage` | `cost:per_request` | pass | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 0.010 | 40 |
| `r2-one-small-passage` | `latency:p95_ratio` | pass | 1003.567 | 838.735 | 0.836 | 0.504 to 0.993 | 1.500 | 40 |
| `r2-one-small-passage` | `latency:p95_ms` | pass | 1003.567 | 838.735 | 838.735 | 706.439 to 890.993 | 5000.000 | 40 |
| `r3-nothing-found` | `quality:groundedness_lexical:regression` | not_evaluated | none | none | none | none | 0.100 | 0 |
| `r3-nothing-found` | `quality:groundedness_lexical:minimum` | not_evaluated | none | none | none | none | 0.300 | 0 |
| `r3-nothing-found` | `quality:citation_support:regression` | not_evaluated | none | none | none | none | 0.100 | 0 |
| `r3-nothing-found` | `quality:answer_relevance:regression` | fail | 0.775 | 0.000 | -0.775 | -0.900 to -0.650 | 0.100 | 40 |
| `r3-nothing-found` | `cost:per_request` | pass | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 | 0.010 | 40 |
| `r3-nothing-found` | `latency:p95_ratio` | pass | 996.779 | 32.700 | 0.033 | 0.021 to 0.042 | 1.500 | 40 |
| `r3-nothing-found` | `latency:p95_ms` | pass | 996.779 | 32.700 | 32.700 | 31.818 to 37.850 | 5000.000 | 40 |
<!-- /7 -->

**What this shows.** Policy and gate are those of Phase 6, unchanged; the five candidates were fixed in the pre-registration, each ran once, and every run was valid.

| Candidate | Expected | Came out |
|---|---|---|
| `r1-one-passage` | not known | inconclusive |
| `r2-one-small-passage` | regression | **inconclusive: the expectation was not met** |
| `r3-nothing-found` | invalid | invalid |
| `h1-same-content` | pass | pass |
| `h2-five-passages` | pass | **inconclusive: the expectation was not met** |

- **The gate let none of the three worse candidates through, and it called none of them a regression.** For `r1` and `r2` answer relevance fell by 0.117 and 0.108, more than the tolerance of 0.10, but the interval reaches from a large loss to no loss at all.
- **For `r3` one rule did fail clearly:** answer relevance fell by 0.775. The outcome is still "invalid", because with nothing retrieved the other quality rules have no questions left to count.
- **`h1` passed, and that proves little:** it is the same content, and the model answered it the same way.
- **`h2` was stopped although its averages are not worse.** The interval of citation support, from -0.138 to 0.142, is wider than the tolerance. With 40 questions the gate cannot tell a harmless change of retrieval from a small loss.
- **P6-10 stays open.** It asks for a failure of a deliberately degraded candidate, and no live run has given one.
- The laptop was in use during a part of these runs (`seconds_since_input` in `conditions.json`). That can change times, not answers; no rule about time decided anything.
