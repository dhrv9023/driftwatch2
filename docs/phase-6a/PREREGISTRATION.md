# Phase 6A pre-registration: every value, procedure and criterion

**DELEGATED criterion, owner review pending.** Written on 2026-12-28 and committed before any code of a detector and before any sweep or live run. After the commit nothing here is edited; a later change is a new recorded decision, and results made before it keep the old value. **Results are reported exactly as they come out.**

**What was known.** The values rest on arithmetic (section 2) with the spread of 240 recorded answers of the *first* live measurement of Phase 6 (`docs/evidence/phase-6/release`: baseline and repeat arms of I2 and I3, `qwen2.5:1.5b`): latency median 665 ms, standard deviation of the logarithm 0.35; input tokens 894, 0.21; output tokens 42, 0.40; `groundedness_lexical` 0.67 with failed extractions as 0. 20 of the 40 questions (q21 to q40) are AI drafts that nobody reviewed. **The sweep uses the second measurement** (`release-v2`), whose figures were not looked at for this. Both use the same 40 questions, model and laptop, so they are separate runs but not independent data. No claim label, judge record or held-out item was used.

## 1. Values of the detectors, configuration version 1

| Value | Latency | Tokens, input and output | Quality |
|---|---|---|---|
| Id | `latency` | `tokens-input`, `tokens-output` | `quality` |
| Signal | `duration_ms` of `request` events, status `success` or `timeout` | measured `input_tokens` or `output_tokens` of successful `model_invocation` events | `groundedness_lexical`, version 1, of successful `request` events with captured content |
| Window and step | 5 minutes | 5 minutes | 10 minutes |
| Baseline | the newest declared period that ends before the window starts | the same | the same |
| Minimum sample, window | 40 | 40 | 60 evaluated answers |
| Minimum sample, baseline | 120 | 120 | 180 evaluated answers |
| Condition 1 | median at least 1.25 times the baseline's | the same | mean at least 0.20 below the baseline's |
| Condition 2 | one-sided Mann-Whitney test, normal approximation with tie correction, p < 0.001 | the same | the same, for lower values |
| `critical` from | ratio 2.0 | ratio 2.0 | drop 0.40 |
| Most values read | 5,000 each | 5,000 each | 200 in the window, 400 in the baseline |
| Sample | all | all | rate 0.75, seed `driftwatch-6a-1` |
| **Target to detect** | **1.5 times** | **1.5 times** | **half of the answers lose their groundedness** (score 0) |

Common: settling time 60 s; look-back 1 hour; values in at least 4 of the 5 equal parts of a window; at most 10 revisions; a baseline of 5 minutes to 7 days. The runner looks every 30 s. The heartbeat is stale after 120 s; a detector is stale when its last evaluated window ended more than 2 steps + 60 s + 120 s ago.

A failed extraction counts as 0; an answer to which the evaluator does not apply is left out and counted. Severity: `warning` below the limit in the table, `critical` from it. Fingerprint fields: project, detector id, detector version, configuration hash, window length, baseline id, direction. Open: until a later window of the same detector, version and baseline is `ok`.

## 2. Why these values can detect their targets (arithmetic, no simulation)

- **Latency:** with 40 and 120 values the logarithm of the ratio of medians has a standard error of about 0.08. The target lies 0.18 above the limit of 1.25, about 2.3 standard errors; no change lies 0.22 below it. Output tokens: 0.09, 2.0.
- **Quality:** the target lowers the mean by about 0.34. With 60 and 180 the standard error is about 0.07, so the test is passed with a probability near 0.94; with 30 and 90 it would be near 0.56. For that reason the window is 10 minutes.
- **Traffic needed:** about 8 requests a minute. Below it the answer is `insufficient_data`.
- A level of 0.001 is for one window. A project gives about 1,000 windows a day in all, so even a rare false alert will be seen by somebody.

## 3. Replay injection

A pure helper repeats recorded observations: latency and tokens times a factor; for quality a share of the scores, chosen with the seed, becomes 0. Times are spread evenly over the window. "Quiet" means `ok`. The Phase 7 scenario schema is not used.

## 4. Sensitivity sweep (AR-23), kind `fixture`

- **Noise:** baseline from the 240 baseline and repeat answers of `m2-degraded-2`, window from the 240 of `m3-reworded`, drawn with replacement. They are two sessions, so a difference between sessions counts as noise and is part of the false-alert rate. Shown as well, deciding nothing: both from `m2-degraded-2`.
- **Levels:** latency and tokens 1.0, 1.1, 1.25, 1.35, 1.5, 1.75, 2.0; quality share 0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6.
- **Runs:** 1,000 for each level and size. Seed: SHA-256 of `driftwatch-6a-sweep-1`, detector, size, level and run number.
- **Sizes:** the minimum samples (40 and 120; quality 60 and 180), **which decide**; and 60 and 360 (quality 90 and 270), shown as well.
- **Reported for each level:** share of detected, quiet, `insufficient_data`; the smallest level detected in at least 80 % of the runs; the false alerts at no change with the exact one-sided 95 % upper bound.
- **Criterion for 6A-2 and 6A-3** (quality is judged alike): the target is detected in at least 80 % of the runs **and** the upper bound of the false-alert rate is at most 0.01 (at most 4 of 1,000). If not, this is a finding and the gate stays open; target and values stay.
- The recorded answers are 40 questions asked three times in each arm. Drawing them singly ignores that they belong together.

## 5. I1: Compose profile of the runner

Question: may `detector` be in the core profile, that is, start with every plain `docker compose up`?

| Condition | Services | Model |
|---|---|---|
| **A** | core without the runner | none |
| **D** | core with the runner | none |
| **M** | as D | `qwen2.5:1.5b`, generating back-to-back during the load |

- **Order:** A (warm-up, not judged), A, A, D, M, A, M, D, D, M, A; 60 s of cooling between runs. Load, samplers, guards, invalid runs and noise as in [P4-11](../phase-4/OBSERVABILITY-MEASUREMENT.md) sections 2 to 5.
- **Work for the runner:** in every condition 1,440 made-up requests with made-up content, and their model calls, spread over the 2 hours before, are sent first. The 60 s of idling follow. In D and M a baseline of the first 50 minutes is declared when the load starts, so the runner evaluates every window of the last hour again, quality included, during the load.
- **Criteria:** W1 to W5 of P4-11 unchanged (10,000 load events; the events sent before are counted apart). W6: in D and M at least 30 detections were written after the load began and the heartbeat was at most 120 s old at the end; in M the model was resident and every generation succeeded; in A and D no model was loaded. W7 does not apply (no Prometheus). W8 and W9: D at least 0.85 of the throughput and at most 1.30 times the batch P95 of A; M 0.75 and 1.60.
- **Decision:** PASS puts the runner into the core profile. FAIL or INCONCLUSIVE puts it into an optional profile `detection`. **Until the measurement it is in the core profile.**

## 6. I2: quiet on real baseline traffic (live-model, 6A-2)

- **Traffic:** the sample application with `qwen2.5:1.5b` and `nomic-embed-text:v1.5`, capture on for its project only, judge off. The 40 questions of `datasets/rag` in their order, again and again, one every 5 s: q01 to q20 approved by the owner, **q21 to q40 AI drafts, not reviewed**.
- **Course:** 2 minutes of warm-up, not used; 30 minutes of baseline, starting and ending on a multiple of 10 minutes, then declared; 2 hours under watch. That is 24 windows for latency and for each token detector, and 12 for quality.
- **False alert:** any alert. Nothing was changed on purpose, so none can be right.
- **Criterion, for each detector:** no alert **and** at least 80 % of its windows `ok`. Reported with the exact one-sided 95 % upper bound of the share of windows with a detection: 0 of 24 gives 11.7 %, 0 of 12 gives 22.1 %. The criterion says "quiet here", not "false alerts are rare"; that rests on section 4.
- The same questions return in every window, so windows differ less than with real users.

## 7. I3: staleness, live (6A-10)

After I2 on the same stack. The runner is stopped. **Pass:** within 150 s of the stop (120 s and one look every 5 s with room for the last heartbeat) `GET /v1/detectors` says stale and the metric is above 120. It is started again. **Pass:** within 120 s it is no longer stale, no window has two detections with the same revision, and no alert was added for a window that had one.

## 8. When a run is invalid

Judged without looking at detections or latencies: the computer slept (more than 120 s between two samples or questions); mains power was lost; Ollama stopped or a model that this measurement did not load was resident; a sampler stopped (I1); the process ended early or could not write a file; for I1 also what P4-11 names. An invalid run is listed with its reason and repeated **once**. Any other run counts.

Order: I1, I2, I3, at most about 4 hours together. If a condition for starting (P4-11 section 4) is not met within its waiting time, the measurement is **not done** and reported so.
