# P3-12 (proposed gate) and the timed filters of P3-11: results

- **Procedure and criterion:** [VM-REMEASUREMENT.md](../../../phase-3/VM-REMEASUREMENT.md) and [MODEL-SELECTION.md](../../../phase-3/MODEL-SELECTION.md), both committed before the first run and not changed since. The criterion is **delegated; the owner's review is pending**.
- **Machine and kind:** `home`; condition A is `fixture`, conditions C, R and M are `live-model`. Commit `b002aa2`, 2026-12-25 20:56 to 21:29 UTC.
- **Models:** chat `qwen2.5:1.5b`, embedding `nomic-embed-text:v1.5`.
- **Raw record:** [sequence-20261225T190044Z.json](sequence-20261225T190044Z.json). The name holds the time the script started; it then waited until the laptop was quiet.

## Verdict: PASS

This is the result of a measurement by the builder. It closes no gate and is not an independent audit.

| Item | A: no model | C: chat model generating | R: sample application answering |
|---|---|---|---|
| V1 sampler self-check | PASS | PASS | PASS |
| V2 lowest VM memory, at least 400 MiB | PASS, 2,834 | PASS, 2,810 | PASS, 2,683 |
| V3 no out-of-memory kill, no restart | PASS | PASS | PASS |
| V4 lowest Windows memory, at least 1,536 MB | PASS, 4,548 | PASS, 4,013 | PASS, 3,020 |
| V5 no event lost | PASS | PASS | PASS |
| V6 models really used | PASS (none loaded) | PASS, 54 of 54 generations | PASS, 60 of 60 questions |
| V7 throughput, at least 0.80 of A | | PASS, 0.913 | 0.803, reported only |
| V8 p95 batch latency, at most 1.50 times A | | PASS, 1.164 | 1.272, reported only |
| Valid judged runs | 4 | 3 | 3 |

Noise of A: 0.018 for throughput (tolerance 0.20) and 0.058 for latency (tolerance 0.50), so V7 and V8 can be decided.

## Every run

Memory is the lowest value available during the run. The VM has 3,917 MiB in total.

| Run | Condition | Valid | VM, MiB | Windows, MB | Events/s | Batch p95, ms | Drain, s |
|---|---|---|---|---|---|---|---|
| 0 | A, warm-up, not judged | yes | 2,861 | 4,580 | 3,832 | 73.3 | 8.8 |
| 1 | A | **no**: a Windows Update worker appeared | 2,830 | 4,585 | 3,737 | 76.6 | 8.8 |
| 2 | A | yes | 2,838 | 4,548 | 3,746 | 72.8 | 8.8 |
| 3 | C | yes | 2,842 | 4,184 | 3,452 | 81.2 | 10.0 |
| 4 | R | yes | 2,683 | 3,142 | 3,056 | 95.1 | 10.8 |
| 5 | A | yes | 2,834 | 4,899 | 3,732 | 74.7 | 9.1 |
| 6 | R | yes | 2,702 | 3,033 | 2,948 | 97.9 | 10.8 |
| 7 | C | yes | 2,836 | 4,055 | 3,388 | 88.7 | 9.9 |
| 8 | C | yes | 2,810 | 4,013 | 3,412 | 87.0 | 10.0 |
| 9 | R | yes | 2,683 | 3,020 | 3,002 | 93.4 | 10.8 |
| 10 | A | yes | 2,850 | 4,722 | 3,785 | 77.1 | 9.1 |
| 11 | M, sample application alone | yes | 2,670 | 3,004 | | | |
| 101 | A, the one repeat of run 1 | yes | 2,843 | 4,601 | 3,716 | 74.8 | 9.1 |

Every run with load accepted and stored 10,000 events. Each R run also stored 63 events of the application itself. The sampler had no gap in any run, and both models were entirely on the GPU.

## Timed filters of the chat model (P3-11)

| Filter | Threshold | Result |
|---|---|---|
| F4 p95 of a whole answer | at most 20 s | **PASS**, 0.91 s (median 0.62, maximum 1.10; 60 of 60 answered) |
| F5 Windows memory | at least 1,536 MB | **PASS**, 3,004 MB |
| F6 VM memory | at least 400 MiB, complete record | **PASS**, 2,670 MiB |
| F7 ingestion beside the model | throughput at least 0.80, latency at most 1.50 | **PASS**, 0.913 and 1.164 (V7, V8) |

With F1 to F3 from Stage F, `qwen2.5:1.5b` passes every filter. The choice is no longer provisional.

## What to keep in mind

1. **The A/A pair.** The procedure names the first two judged A runs. Run 1 was invalid, so the script used the first two valid ones, runs 2 and 5. The procedure did not foresee this. It cannot change the verdict: the noise that counts is the larger spread over all four valid runs.
2. **Short load.** 10,000 events take about 3 s to send and 10 s to store. This shows the memory at that load, not a slow leak over hours.
3. **Best case for memory.** No browser was open, as ADR-0011 requires for live-model runs. With a browser open, Windows memory is lower and was not measured here.
4. **Comparison with P2-17.** That gate used another model (`qwen2.5:3b`) and stays closed by risk acceptance with the verdict INCONCLUSIVE. This result supplies the VM memory figure that was missing; it does not rewrite that verdict.
5. **R is not judged on throughput.** 0.803 of A is reported because no document sets a target.

Before run 0 the script waited about two hours because a browser was open. One earlier start of the script ended without a single run. Before that, shortened trial runs (1,000 events) of A, C, R and M tested the script itself; they took place with a browser open, were never meant to be judged, and their outputs were not kept.
