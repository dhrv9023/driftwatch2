# P4-11 results: the home machine with the observability services

**Verdict by the pre-registered criterion: PASS.** No item failed and none was inconclusive. The criterion was written under delegation (ADR-0020 B17), so **the owner still has to review it; gate P4-11 is not closed**.

**Note, 2026-12-26:** the owner accepted the criterion and closed P4-11 (PHASE_GATES, Phase 4). Only memory has raw samples; throughput and latency are kept as one figure per run.

- **Machine:** `home`: Windows 11 Home, about 15 GB RAM, 4 GB GPU, mains power, power plan Balanced. Docker VM of 3,917 MiB. Docker 29.10.2, Compose 5.8.1, Ollama 0.40.25, Python 3.14.11.
- **Kind:** `fixture` for A and O (no model), `live-model` for M (`qwen2.5:1.5b`, entirely on the GPU).
- **Load per run:** 60 s idle, then 10,000 events from 4 clients in batches of 50. The sending itself takes about 3 s, the whole run about 90 s.
- **Criterion:** [OBSERVABILITY-MEASUREMENT.md](../../phase-4/OBSERVABILITY-MEASUREMENT.md), committed in `8bfb07e` (2026-12-26 11:28 +05:30) and not edited since. The first run started at 19:22 +05:30, with the code of `5bc12fa`.
- **Command:** `uv run --frozen python scripts/measure_p4_11.py`. Raw samples of every run: [p4-11](p4-11/); records of all runs: [sequence.json](p4-11/sequence.json).

Conditions: **A** core profile; **O** core, Prometheus, Grafana, Collector and Jaeger; **M** as O, with the model generating during the load.

## Every run

Times are UTC. Memory is the lowest available value of the run.

| Run | Condition | Start | Validity | VM, MiB | Windows, MB | Events/s | Batch p95, ms | Drain, s |
|---|---|---|---|---|---|---|---|---|
| 0 | A | 13:52:15 | valid, warm-up, not judged | 2,836 | 3,638 | 3,481 | 77.9 | 10.0 |
| 1 | A | 13:54:49 | valid | 2,866 | 3,824 | 3,580 | 76.8 | 10.5 |
| 2 | A | 13:57:47 | **invalid:** keyboard or mouse input during the run | 2,844 | 3,932 | 3,592 | 79.2 | 9.2 |
| 3 | O | 14:00:13 | **invalid:** keyboard or mouse input during the run | 2,682 | 3,586 | 3,486 | 76.2 | 9.3 |
| 4 | M | 14:02:51 | **invalid:** a Windows Update worker appeared | 2,615 | 2,758 | 3,277 | 83.1 | 10.3 |
| 5 | A | 14:05:57 | valid | 2,838 | 4,254 | 3,574 | 79.9 | 9.2 |
| 6 | M | 14:08:23 | valid | 2,607 | 3,501 | 3,242 | 85.3 | 10.1 |
| 7 | O | 14:10:59 | valid | 2,645 | 4,354 | 3,402 | 78.3 | 9.3 |
| 8 | O | 14:13:34 | valid | 2,596 | 4,351 | 3,437 | 81.7 | 9.3 |
| 9 | M | 14:16:07 | valid | 2,610 | 3,678 | 2,956 | 92.9 | 10.2 |
| 10 | A | 14:18:44 | valid | 2,836 | 4,250 | 3,479 | 77.0 | 9.2 |
| 11 | A | 14:21:10 | valid, repeats 2 | 2,831 | 4,213 | 3,492 | 76.9 | 9.3 |
| 12 | O | 14:23:36 | valid, repeats 3 | 2,597 | 4,163 | 3,448 | 80.1 | 9.3 |
| 13 | M | 14:26:08 | valid, repeats 4 | 2,576 | 3,512 | 3,264 | 81.0 | 10.6 |

Three runs were disturbed. Each was repeated once at the end, as section 4 of the criterion says, and is not used in the verdict. Before the real runs, one short trial of the script (1,000 events, one run of each condition) tested that it works; its figures were not kept.

## Per item

Valid judged runs: 4 of A, 3 of O, 3 of M. "Worst" is the worst valid run.

| Item | Threshold | A | O | M |
|---|---|---|---|---|
| W1 sampler | self-check passed | PASS | PASS | PASS |
| W2 VM memory | at least 400 MiB | PASS, worst 2,831 | PASS, worst 2,596 | PASS, worst 2,576 |
| W3 no exhaustion | no OOM kill, no restart | PASS, 0 | PASS, 0 | PASS, 0 |
| W4 Windows memory | at least 1,536 MB | PASS, worst 3,824 | PASS, worst 4,163 | PASS, worst 3,501 |
| W5 no event lost | 10,000 accepted and stored, balanced | PASS | PASS | PASS |
| W6 services really used | see the criterion | PASS, no model | PASS, 80 Grafana queries a run, 0 failed, both targets up | PASS, the same, and 19 generations a run, 0 failed |
| W7 alerts quiet | none but `QueueGrowing` | not applicable | PASS, none fired | PASS, none fired |
| W8 throughput, median | O at least 0.85 of A, M at least 0.75 | 3,533/s | PASS, 3,437/s = **0.973** | PASS, 3,242/s = **0.918** |
| W9 batch p95, median | O at most 1.30 of A, M at most 1.60 | 77.0 ms | PASS, 80.1 ms = **1.041** | PASS, 85.3 ms = **1.109** |

**Noise of A:** 0.029 for throughput, 0.040 for p95. It is below every tolerance, so W8 and W9 can be decided.

- **O against A:** 2.7 % less throughput and 4.1 % more p95 are about as large as the noise. The data show that the cost is small, not how large it is.
- **M against A:** 8.2 % less throughput and 10.9 % more p95 are above the noise. The ranges are wide: 2,956 to 3,264 events/s and 81.0 to 92.9 ms.
- **Memory of the containers at the end (medians):** Grafana 117 to 120 MiB, Prometheus 33, Collector 23 to 24, Jaeger 13 to 14.

**Check, not part of the criterion:** with the three disturbed runs counted as valid the verdict is also PASS (0.963 and 1.029 for O, 0.910 and 1.094 for M). `test_the_published_results_follow_from_their_files` recomputes the memory figures and the verdict from the raw files.

## What the data does not show

- **Hours of use.** The load lasts seconds. No slow leak and no Prometheus store of several days was measured.
- **An open browser.** None was open, as ADR-0011 requires for live-model runs. Grafana's page needs one, and its memory comes on top; Grafana was asked for its panels through its API instead.
- **An owner's normal working state.** The laptop was idle, with other projects stopped. The free Windows memory of these runs is not what is left during other work.
- **Other models.** Only `qwen2.5:1.5b`. The sample application was not running.
- **The highest throughput.** The rate limit was raised so that it does not shape the load.

## Consequence

The measurement gives no reason to revisit ADR-0011 before Phase 5. No default was changed. **Owner decision:** accept the delegated thresholds and decide the gate.
