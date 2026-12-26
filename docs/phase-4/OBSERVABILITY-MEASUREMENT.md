# P4-11: the home machine with the observability services

**DELEGATED criterion, owner review pending.** Written 2026-12-26, before any run. Not edited after the first measurement run; the commit order is the proof. In the style of [P2-17-PROCEDURE.md](../phase-2/P2-17-PROCEDURE.md) and [VM-REMEASUREMENT.md](../phase-3/VM-REMEASUREMENT.md), whose criteria this file does not change.

## 1. Question

ADR-0011 (amendment, item 5): can the home laptop still host the stack once Prometheus, Grafana and the trace backend run beside the core profile, with and without a local model?

## 2. Conditions

Load as in P2-17 section 4: 10,000 events, 4 clients, batches of 50, one worker, rate limit raised so that it does not shape the load. A 60 s idle window comes first; Prometheus scrapes throughout.

| Condition | Services | Model |
|---|---|---|
| **A** | core profile | none |
| **O** | core, Prometheus, Grafana, Collector, Jaeger | none |
| **M** | as O | the chosen chat model (`qwen2.5:1.5b`, gate P3-11), loaded and generating back-to-back during the load |

In O and M, one Grafana dashboard is asked for its queries every 10 s through Grafana, as an open browser tab would, so Grafana is not measured asleep.

Order: A (warm-up, not judged), A, A, O, M, A, M, O, O, M, A: 4 judged A runs, 3 of O, 3 of M. Cool-down 60 s between runs. The A/A pair is the first two **valid** judged A runs.

## 3. What is recorded

- **VM memory:** the self-checking sampler of `scripts/vm_sampler.py` (1 s). **Every sample of every run is written** to `run-NN-<condition>-vm.csv`, and the Windows memory samples (0.5 s) to `run-NN-<condition>-host.csv`. The summary figures must be recomputable from these files, and a test recomputes them.
- Accepted events, rows, reconciliation, restarts and OOM flags, throughput, batch latency, drain time, container memory at the end, the models resident, whether Prometheus scraped both targets during the run.
- Versions, power state, commit, start time. No host name, user name, path or model output.

## 4. Before a run, guards, invalid runs, repeats

- A run starts only on mains power, with no browser, no other container, no loaded model, no Windows Update worker and no keyboard or mouse input for 120 s.
- Windows available memory below **1,024 MB** aborts the run. That is a **FAIL** of W4, not an invalid run.
- **Invalid:** the sampler self-check fails (first sample after 10 s, a gap over 5 s, a hole, under 95 % of the samples); input during the run; a Windows Update worker; loss of mains power; a model of another session; a failure of the script. When the sampler stopped, the reason given is the sampler, whatever broke afterwards.
- An invalid run is repeated **once**, at the end. A valid run is never repeated. Every run is reported.

## 5. Pass criterion

Every valid run must meet W1 to W7. W8 and W9 compare medians with A.

| Item | Threshold | Source |
|---|---|---|
| W1 Sampler | self-check passed | VM-REMEASUREMENT V1 |
| W2 VM memory | lowest `MemAvailable` at least 400 MiB | P2-17 C6, V2 |
| W3 No exhaustion | VM `oom_kill` change 0; no container restarted or killed for memory | P2-17 C3, V3 |
| W4 Host memory | lowest Windows available memory at least 1,536 MB | P2-17 C5, V4 |
| W5 No event lost | 10,000 accepted, 10,000 rows, reconciliation balanced | P2-17 C1, C2 |
| W6 Services really used | O and M: both Prometheus targets were up at the end and every Grafana query succeeded. M: the model was resident at the end and every generation succeeded. A and O: no model loaded | Own judgement: an idle or broken service must not pass as "hosted" |
| W7 Alerts quiet | O and M: no alert fires during the run, other than `QueueGrowing` | Own judgement: the thresholds must suit normal load |
| W8 Throughput | O: median at least **0.85** of A. M: at least **0.75** of A | Own judgement. P2-17 allowed 0.90 for an idle model and 0.80 for a working one; the new services scrape and query, so each gets 0.05 more |
| W9 Batch latency p95 | O: median at most **1.30** times A. M: at most **1.60** times A | Own judgement, the same reasoning (P2-17: 1.20 and 1.50) |

**Noise** is the larger of the A/A difference and the spread of A over its median. A noise above the tolerance of an item (for example 0.15 for W8 in O) makes that item INCONCLUSIVE.

**PASS:** every item passes in every condition. **FAIL:** any item fails. **INCONCLUSIVE:** nothing failed, but a condition has fewer than 3 valid runs or a relative item cannot be decided. INCONCLUSIVE is not a PASS.

**What a FAIL triggers:** ADR-0011 is revisited by the owner before Phase 5 starts (ADR-0011 amendment, item 5). The builder lists options and changes no default. **INCONCLUSIVE** leaves the gate open for the owner to decide.

## 6. What this cannot show

Seconds of load are not hours of use: no slow leak, no Prometheus store of a week. No browser is open, as ADR-0011 requires for live-model runs; the real Grafana page needs one, and its memory comes on top.
