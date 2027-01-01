# Live detection

Four detectors compare the last minutes of a project with a period that somebody declared normal. A window that differs becomes an alert, which the API shows. Decisions and their reasons: [PLAN.md](PLAN.md) section 3 and [ADR-0023](../ADR/0023-phase-6a-decisions.md).

**What it does not do.** Nobody is notified: an alert waits in the API until somebody asks. An alert cannot be acknowledged or closed. Only increases of time and tokens and drops of quality are found. The quality detector compares words with the retrieved passages; it does not know whether an answer is true.

**What no detector of v1 finds** (owner decisions O2 and O3, 2027-01-01):

- **There is no detector for failed requests.** Failed requests are counted in the evidence, and no rule reacts to them. Phase 7B, an error-rate detector, is proposed and not built.
- **The live detectors catch large faults only.** A change has to reach the limits of the table below.
- **Small prompt changes are not detected live.** This is deferred to v1.1. The release gate ([release-gate.md](../phase-6/release-gate.md)) is the tool for a change of the prompt, and with 40 questions it has little power itself.
- **Nothing is judged without a baseline, and a bad baseline is followed** (A6-D5): a fault that was there when the baseline was recorded is the normal state for the detectors.
- **A fault that lasts gives one alert** (A6-D18). Missing data does not end it, and a change from warning to critical gives no new alert.

## Start

1. Start the system as README.md, "Run it", says. The service `detector` starts with it.
2. Send traffic. A detector needs the minimum sample of the table below in every window; with less it says `insufficient_data`.
3. After a time in which the application worked as it should, declare that period. Whoever does this vouches for it: a bad period becomes the measure of all that follows.

```text
uv run --locked poe detector-baseline --project sample-rag --from 2026-12-28T10:00:00Z --to 2026-12-28T10:30:00Z
```

The command needs `DRIFTWATCH_DATABASE_PASSWORD` in its environment, and `DRIFTWATCH_DATABASE_PORT` if the port is not the usual one. The newest declaration that ends before a window counts. Declare again after every wanted change of the model, the prompt or the retrieval: otherwise the change itself is the alert.

4. Ask:

| Request | Answer |
|---|---|
| `GET /v1/alerts` | the alerts of the token's project, newest first. Filters: `detector`, `severity`, `from`, `to`; pages: `limit`, `after` with the value of `next` |
| `GET /v1/alerts/{alert_id}` | one alert; 404 if there is none, also if it belongs to another project |
| `GET /v1/detectors` | whether the runner is alive, and for each detector its last window, its state and the reason |

**Look at `/v1/detectors` before you trust an empty list of alerts.** An empty list and `"stale": true` mean that nobody has looked.

## The detectors

<!-- 6a:detectors -->
| Detector | Signal | Window | Least values, window and baseline | Sample | `detected` when | `critical` from |
| --- | --- | --- | --- | --- | --- | --- |
| `latency` | `duration_ms` of `request` | 5 minutes | 40 and 120 | 100%, at most 5,000 and 5,000 | median at least 1.25 times, and p < 0.001 | 2 times |
| `tokens-input` | `input_tokens` of `model_invocation` | 5 minutes | 40 and 120 | 100%, at most 5,000 and 5,000 | median at least 1.25 times, and p < 0.001 | 2 times |
| `tokens-output` | `output_tokens` of `model_invocation` | 5 minutes | 40 and 120 | 100%, at most 5,000 and 5,000 | median at least 1.25 times, and p < 0.001 | 2 times |
| `quality` | `content` of `request` | 10 minutes | 60 and 180 | 75%, at most 200 and 400 | mean at least 0.20 lower, and p < 0.001 | 0.40 lower |
<!-- /6a -->

A window is judged once, 60 s after its end. The files are in `packages/detection/src/driftwatch_detection/configs`. A value is changed by a new file with a new version, never in place: the runner refuses to start if a version that was used has other contents.

- **Latency:** a request that ran into its time limit counts with the time it took. Errors and cancelled requests are left out, and their number is in the evidence.
- **Tokens:** only counts that the provider measured. `unknown` and `estimated` ones are left out and counted apart.
- **Quality:** a sample of the answers, chosen by a hash, so that anybody can choose the same again. Two more scores are shown and decide nothing. The judge is off; its standing is written into the evidence, it is ADVISORY, and it never decides.

## States

<!-- 6a:states -->
| State | Reason | Meaning |
| --- | --- | --- |
| `insufficient_data` | `no_events` | no event in the window |
| `insufficient_data` | `no_baseline` | no period was declared |
| `insufficient_data` | `baseline_overlaps_window` | every declared period ends after the window starts |
| `insufficient_data` | `window_too_small` | fewer values than the minimum |
| `insufficient_data` | `uneven_window` | values in too few parts of the window: traffic began or stopped in it |
| `insufficient_data` | `baseline_too_small` | the period has fewer values than the minimum |
| `not_evaluable` | `capture_off` | quality only: the project may not be captured |
| `not_evaluable` | `nothing_measured` | events, but none with a value that counts |
| `not_evaluable` | `baseline_too_low` | nothing can fall below, or be a multiple of, a baseline this low |
| `detected` | `shift` | both conditions of the detector hold |
| `ok` | `no_shift` | compared, and at least one condition does not hold |
<!-- /6a -->

**Missing data is never `ok`.** A window with one of the first two states is judged again when its data, its baseline or the permission to capture changes, at most 10 times and for one hour.

## Alerts

One alert for one condition: project, detector and its version, window length, baseline and direction. While it lasts, further windows are stored and point to the same alert. A window that is `ok` ends it; one without enough data does not. The next detection after that is a new alert, so a condition that comes and goes gives several.

Severity is that of the first window and does not change later. `references` names what to look at: up to 20 requests with the most extreme values, their traces, and the versions of prompt, model and retrieval that were in use. They are ids. No question, answer or passage is in an alert, a detection, a log line or a metric.

Every record carries a hash over all of it. A record that does not fit its hash is shown as `"integrity": "failed"` without its contents. The application's database role cannot change or delete records. The owner of the database can, and can also write a new hash, which nothing here would notice.

## Privacy

Quality needs captured content, which is off unless the project is in `DRIFTWATCH_CAPTURE_ALLOWLIST`. For any other project the state is `not_evaluable`, and the runner sends no statement that names the content. After the retention time has removed the content of a baseline period, that baseline cannot be used for quality any more: declare a newer one.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `DRIFTWATCH_DETECTOR_INTERVAL_S` | 30 | seconds between two looks, 1 to 60 |
| `DRIFTWATCH_DETECTOR_METRICS_PORT` | 9102 | port of `/livez` and `/metrics` of the runner |
| `DRIFTWATCH_PROJECT_TOKEN_HASHES` | none | its projects are watched, and those with a declared baseline; at most 100 |

## Metrics

`driftwatch_detector_heartbeat_age_seconds` comes from the API, because a metric of the runner would vanish with the runner. Above 120 the runner is stale; `NaN` means that there is no heartbeat or that the database does not answer. The others are on the runner's own port:

<!-- 6a:metrics -->
| Metric | Labels | Meaning |
| --- | --- | --- |
| `driftwatch_detector_evaluations_total` | `detector`, `state` | Stored detections by detector and state. |
| `driftwatch_detector_alerts_total` | `detector`, `severity` | New alerts by detector and severity. |
| `driftwatch_detector_failures_total` | `detector` | Evaluations that failed, by detector; cycle: the database could not be used. |
| `driftwatch_detector_last_cycle_timestamp_seconds` | none | When the last cycle ended with a heartbeat. 0: none yet. |
| `driftwatch_detector_cycle_seconds` | none | How long the last cycle took. |
| `driftwatch_detector_projects` | none | Projects in the last cycle. |
| `driftwatch_detector_projects_left_out` | none | Projects over the limit, which nobody watches. |
<!-- /6a -->

## When something is wrong

| What you see | Why, and what to do |
|---|---|
| `runner.stale` is true | the service is stopped, or PostgreSQL does not answer. Look at the log of `detector` |
| a single detector is stale, the runner is not | its evaluation fails: `evaluation_failed` in the log, `driftwatch_detector_failures_total` |
| `no_baseline` | declare one |
| `baseline_overlaps_window` | the only baseline ends after the window: right after a declaration this passes by itself |
| `window_too_small` | too little traffic for this detector |
| `baseline_too_small` | declare a longer period |
| `nothing_measured` | the producer sends no counts, only estimates, or every request failed |
| the runner ends at once with `RecordConflict` | a configuration file was changed without a new version |

## How it was tested

`uv run --locked poe proof-detection` starts a whole system without a model, sends made-up traffic, and checks every path of this page, with outages. The sweep, `uv run --locked poe detector-sweep`, was run once with recorded figures; how small a change each detector still finds is in [results.md](../evidence/phase-6a/results.md).
