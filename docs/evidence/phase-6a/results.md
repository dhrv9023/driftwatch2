# Phase 6A results

Values, procedures and criteria were fixed before any of this in [PREREGISTRATION.md](../../phase-6a/PREREGISTRATION.md). The figures are as they came out. No gate is closed by them.

## 1. How small a change is found (kind `fixture`)

Made from recorded answers of the sample application, drawn again with a recorded seed; no model was called. The window comes from another session than the baseline. The level is a factor for time and tokens, and for quality the share of answers that lose their groundedness. 1,000 runs for each level, with the smallest samples that the detectors accept. Run once; raw figures: [sweep.json](outputs/sweep.json).

<!-- 6a:sweep -->
| Detector | Values, window and baseline | Target | Target detected | Smallest level detected in 80 % | False alerts of 1,000 | Upper bound of the rate | Criterion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `latency` | 40 and 120 | 1.5 | 98.1% | 1.35 | 0 | 0.0030 | met |
| `tokens-input` | 40 and 120 | 1.5 | 99.9% | 1.35 | 0 | 0.0030 | met |
| `tokens-output` | 40 and 120 | 1.5 | 97.0% | 1.5 | 0 | 0.0030 | met |
| `quality` | 60 and 180 | 0.5 | 97.5% | 0.5 | 0 | 0.0030 | met |
<!-- /6a -->

**The column of false alerts is the result of one seed.** With twelve seeds (added 2027-01-01, [seed-sweep.md](../fix-close-audit-2027-01/seed-sweep.md)):

<!-- 6a:seeds -->
| Detector | False alerts of 1,000, seed by seed | Range | Highest upper bound of the rate | Target detected | Seeds that meet the criterion |
| --- | --- | --- | --- | --- | --- |
| `latency` | 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0 | 0 to 1 | 0.0047 | 97.6% to 98.8% | 12 of 12 |
| `tokens-input` | 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 | 0 to 0 | 0.0030 | 99.9% to 100.0% | 12 of 12 |
| `tokens-output` | 0, 1, 0, 0, 1, 0, 0, 1, 0, 2, 0, 0 | 0 to 2 | 0.0063 | 95.9% to 98.0% | 12 of 12 |
| `quality` | 0, 2, 0, 1, 1, 0, 2, 0, 5, 0, 0, 1 | 0 to 5 | 0.0105 | 97.1% to 99.1% | 11 of 12 |
<!-- /6a -->

So "0" in the first table is not "never". With one of the twelve seeds `quality` had 5 false alerts of 1,000, one more than the criterion allows. No detector was changed.

Every level:

<!-- 6a:levels -->
| Detector | Level | `detected` | `ok` | `insufficient_data` | `not_evaluable` |
| --- | --- | --- | --- | --- | --- |
| `latency` | 1 | 0 | 1000 | 0 | 0 |
| `latency` | 1.1 | 14 | 986 | 0 | 0 |
| `latency` | 1.25 | 466 | 534 | 0 | 0 |
| `latency` | 1.35 | 853 | 147 | 0 | 0 |
| `latency` | 1.5 | 981 | 19 | 0 | 0 |
| `latency` | 1.75 | 1000 | 0 | 0 | 0 |
| `latency` | 2 | 1000 | 0 | 0 | 0 |
| `tokens-input` | 1 | 0 | 1000 | 0 | 0 |
| `tokens-input` | 1.1 | 3 | 997 | 0 | 0 |
| `tokens-input` | 1.25 | 528 | 472 | 0 | 0 |
| `tokens-input` | 1.35 | 939 | 61 | 0 | 0 |
| `tokens-input` | 1.5 | 999 | 1 | 0 | 0 |
| `tokens-input` | 1.75 | 1000 | 0 | 0 | 0 |
| `tokens-input` | 2 | 1000 | 0 | 0 | 0 |
| `tokens-output` | 1 | 0 | 1000 | 0 | 0 |
| `tokens-output` | 1.1 | 25 | 975 | 0 | 0 |
| `tokens-output` | 1.25 | 433 | 567 | 0 | 0 |
| `tokens-output` | 1.35 | 792 | 208 | 0 | 0 |
| `tokens-output` | 1.5 | 970 | 30 | 0 | 0 |
| `tokens-output` | 1.75 | 1000 | 0 | 0 | 0 |
| `tokens-output` | 2 | 1000 | 0 | 0 | 0 |
| `quality` | 0 | 0 | 1000 | 0 | 0 |
| `quality` | 0.1 | 19 | 981 | 0 | 0 |
| `quality` | 0.2 | 99 | 901 | 0 | 0 |
| `quality` | 0.3 | 391 | 609 | 0 | 0 |
| `quality` | 0.4 | 784 | 216 | 0 | 0 |
| `quality` | 0.5 | 975 | 25 | 0 | 0 |
| `quality` | 0.6 | 999 | 1 | 0 | 0 |
<!-- /6a -->

**What this does not show.** One model, one collection of documents, 40 questions of which 20 are AI drafts that nobody reviewed, and one laptop. The increase was multiplied in, evenly for every request; a real fault often hits some requests much and others not at all, and a change of the slowest few percent alone is not found by design. Drawing answers singly ignores that three of them belong to the same question. The bound of the false-alert rate holds for the difference between two sessions on the same evening, not for changes over days.

**Sections 2 to 4 were measured on 2026-12-29 and 2026-12-31**, on one laptop on mains power, with `qwen2.5:1.5b` and `nomic-embed-text:v1.5` and the judge off, at commit `532d24d`. A first start on 2026-12-29 was not a run: a start rule was not met.

## 2. Compose profile of the runner (I1), kinds `fixture` (A, D) and `live-model` (M)

Procedure: pre-registration, section 5. A: core without the runner. D: with it. M: with it, while a model generates.

<!-- 6a:profile_runs -->
| Run | Condition | Valid | Lowest free memory of the VM, MiB | Lowest free memory of Windows, MB | Events per s | Batch P95, ms | Detections during the load | Heartbeat age at the end, s | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | A | yes | 2827.5 | 2988.8 | 3225.7 | 86.0 |  |  | warm-up, not judged |
| 1 | A | no: keyboard or mouse input during the run | 2817.7 | 3087.0 | 3266.4 | 83.1 |  |  |  |
| 2 | A | yes | 2815.3 | 2982.1 | 3401.5 | 82.9 |  |  |  |
| 3 | D | yes | 2714.1 | 3082.2 | 3392.9 | 81.4 | 42 | 11.0 |  |
| 4 | M | yes | 2705.1 | 3631.1 | 2853.1 | 96.4 | 42 | 13.9 |  |
| 5 | A | yes | 2822.3 | 4128.8 | 3437.6 | 78.7 |  |  |  |
| 6 | M | yes | 2721.9 | 3606.9 | 2786.5 | 98.1 | 42 | 13.1 |  |
| 7 | D | yes | 2688.9 | 4050.4 | 3313.2 | 82.1 | 42 | 11.3 |  |
| 8 | D | yes | 2702.7 | 4070.7 | 3478.9 | 79.2 | 42 | 11.3 |  |
| 9 | M | yes | 2716.6 | 3377.9 | 2805.5 | 101.1 | 42 | 13.6 |  |
| 10 | A | yes | 2811.3 | 3999.6 | 3508.9 | 76.4 |  |  |  |
| 11 | A | yes | 2807.7 | 3969.2 | 3543.9 | 74.7 |  |  |  |
<!-- /6a -->

<!-- 6a:profile_result -->
| Item | A | D | M |
| --- | --- | --- | --- |
| W1 sampler | PASS | PASS | PASS |
| W2 VM memory | PASS | PASS | PASS |
| W3 no exhaustion | PASS | PASS | PASS |
| W4 host memory | PASS | PASS | PASS |
| W5 no event lost | PASS | PASS | PASS |
| W6 runner really worked | PASS | PASS | PASS |
| W8 throughput |  | PASS | PASS |
| W9 batch latency |  | PASS | PASS |
| throughput, ratio to A | noise 0.041 | 0.977 | 0.808 |
| latency_p95, ratio to A | noise 0.106 | 1.05 | 1.265 |
| **Verdict** | **PASS** | profile `core` |  |
<!-- /6a -->

**Expected:** nothing; the rule decides. **Found:** PASS, so the runner stays in the core profile, where it already was. Compose was not changed.

Run 1 of I1 is invalid: somebody touched the laptop. It was repeated once, as run 11. Run 0 is the warm-up. In D and M the runner wrote 42 detections during the load. Memory of every second is in the CSV files, every batch in [sequence.json](outputs/i1/sequence.json).

**What this does not show:** the load lasts a few seconds, on an otherwise idle laptop, without a browser and without the dashboards. The runner costs little beside the noise of A; how much exactly is not known.

## 3. Quiet on real traffic (I2), kind `live-model`

Procedure: pre-registration, section 6.

<!-- 6a:quiet -->
| Run | Valid | Detector | Windows | States | Missing | Alerts | Upper bound of the share detected | Criterion |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | yes | `latency` | 24 | ok 24 | 0 | 0 | 11.7% | PASS |
| 2 | yes | `tokens-input` | 24 | ok 24 | 0 | 0 | 11.7% | PASS |
| 2 | yes | `tokens-output` | 24 | ok 24 | 0 | 0 | 11.7% | PASS |
| 2 | yes | `quality` | 12 | ok 12 | 0 | 0 | 22.1% | PASS |
<!-- /6a -->

Run 1 of I2 is invalid: it ended early, after 23 minutes and before any window was watched, because the owner needed the laptop. It was repeated once; the table shows the second attempt, which counts.

- **Traffic:** 1,440 questions in the two hours, 12 a minute; the detectors need about 8. All were answered. The run has 5,643 events, no token count was missing, and nothing was excluded.
- **Latency:** the median of a window was between 0.935 and 1.033 times that of the baseline (limit 1.25).
- **Tokens:** the ratio was 1.0 in every window. The model gives the same question the same answer, so the 24 windows hold 2 different patterns.
- **Quality:** the mean of a window was between 0.633 and 0.750, against 0.661 in the baseline; the drop was never above 0.029 (limit 0.20). 78 to 98 answers of 120 were sampled in each window, 257 of 360 in the baseline.

Every question with its time, every detection and every alert: [run-2.json](outputs/i2/run-2.json); the duration and token counts of every event: [samples-2.json](outputs/i2/samples-2.json).

**What this does not show.** One model, one collection of documents, one laptop and one evening. 40 questions that return every 200 s; **q21 to q40 are drafts by an AI that nobody reviewed.** The upper bounds of the table treat windows as independent, and they are not: for the tokens they mean little. The run is quiet *here*. That says little about how rare false alerts are and nothing about finding a fault: both rest on section 1, with made-up increases. The quality detector compares words, and only a large drop reaches its limit.

## 4. A stopped runner, live (I3), kind `live-model`

<!-- 6a:staleness -->
| Run | Stale after, s | Metric then, s | Fresh again after, s | Windows with two detections | Second alerts | Criterion |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 101.2 | 120.201962 | 5.1 | 0 | 0 | PASS |
<!-- /6a -->

Measured after I2 on the same system: stale 101.2 s after the stop, because the last heartbeat was then 120.2 s old. The limit is on the age of the heartbeat, so the time after a stop lies between about 90 and 120 s. The stub proof had 124.2 s, by its own way of measuring; that is another run and not this result. After the start no window had a second detection. There was no alert to repeat, since none was raised: that a restart adds no second alert is shown by the stub proof only.

## 5. All live runs

| Run | Valid | What became of it |
|---|---|---|
| start of 2026-12-29, 03:19 local time | not a run | a start rule was not met for two hours |
| I1, runs 0 to 11 | all but run 1 | run 1 repeated as run 11; run 0 not judged |
| I2, attempt 1 | no | ended early at the owner's request |
| I2, attempt 2, and I3 | yes | counts |

## 6. Addendum, 2027-01-01: after the independent audit

- **I2 and I3 (audit finding A-1): validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01.** The raw file [run-2.json](outputs/i2/run-2.json) holds `valid` and an empty list `invalid_reasons`, and nothing from which that could be checked. I1 did store its samples. No run file was changed.
- **The sweep depends on its seed (audit check B7):** section 1 and [seed-sweep.md](../fix-close-audit-2027-01/seed-sweep.md).
