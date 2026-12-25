# P2-17 results: home-machine re-measurement of the core profile

- **Date of the runs:** 2026-12-24 (runs 0 to 2) and 2026-12-25 (runs 3 to 14 and the repeats).
- **Machine:** `home` (coarse: 15 GB RAM laptop on mains, 4 GB NVIDIA GPU, Windows 11, WSL2 VM capped at 4 GB, Docker 29.10.2, Compose 5.8.1, Ollama 0.40.25).
- **Procedure and criterion:** [docs/phase-2/P2-17-PROCEDURE.md](../../../phase-2/P2-17-PROCEDURE.md). The criterion was approved by the owner on 2026-12-24 before any run and amended once (A1, item C5) before the first measurement run. It was not edited afterwards: the last commit to the criterion is `d2dad4a` (21:33:45), the first measurement run started at 21:33:59 and its output was committed in `1eb60d8`.
- **Raw outputs:** [outputs/](outputs/), one `run-NN[r]-X.json` per run with its 1 s series (`-host`, `-guard`, `-gpu`, `-vm`, `-docker`, `-readyz`, and `-gen` for C and D). Model output text is not stored.
- **Who decides:** this file reports the result. It does not close the gate. The owner decides.

## 1. Overall verdict

**INCONCLUSIVE**, as the approved criterion produces it. No item is FAIL. Not every item is PASS, for two reasons:

1. **C8 for B (throughput, B ≥ 0.90 × A) is INCONCLUSIVE: noise > L.** The run-to-run noise of A throughput is 0.1263 (spread of the five valid judged A runs, 3,125.0 to 3,571.4 events/s), above the tolerance L = 0.10. The criterion says A then "cannot be measured more finely than the tolerance it is judged by". The measured median of B (3,597.1) was in fact above the median of A (3,533.6); that does not change the verdict.
2. **C6 (WSL VM headroom) and the VM out-of-memory part of C3 are UNMEASURED in most runs** because the VM sampler of the measurement script failed (section 3). For A, B and C, those two items are INCONCLUSIVE: the criterion's PASS needs every valid run of the condition to meet the threshold, and for the affected runs nothing was measured. They are **not** counted as passed.

Every other item is PASS for A, B and C.

| Item | A | B | C |
|---|---|---|---|
| C1 No event lost | PASS | PASS | PASS |
| C2 Reconciliation balanced | PASS | PASS | PASS |
| C3 No server error, no exhaustion | INCONCLUSIVE: VM `oom_kill` part UNMEASURED in runs 8, 14, 1r | INCONCLUSIVE: UNMEASURED in runs 7, 9 | INCONCLUSIVE: UNMEASURED in runs 4, 6, 10 |
| C4 Readiness stays ready | PASS | PASS | PASS |
| C5 Host memory headroom (A1) | PASS | PASS | PASS |
| C6 WSL VM headroom | INCONCLUSIVE: UNMEASURED in runs 8, 14, 1r | INCONCLUSIVE: UNMEASURED in runs 7, 9 | INCONCLUSIVE: UNMEASURED in runs 4, 6, 10 |
| C7 Model really loaded | n/a | PASS | PASS |
| C8 Throughput | (reference) | **INCONCLUSIVE (noise > L)** | PASS |
| C9 Accept latency (p95) | (reference) | PASS | PASS |
| C10 Drain time | (reference) | PASS | PASS |
| C11 System stays responsive | PASS | PASS | PASS |

The measured parts of C3 (zero responses ≥ 500, zero 429, every container restart count 0 and `OOMKilled` false, zero error or critical log lines) passed in every valid run. Only the VM's own `oom_kill` counter is missing in the runs named.

Under the criterion's "What each outcome triggers": INCONCLUSIVE is reported with its reason (here: noise for C8 B, missing measurements for C3 and C6), and **the owner decides** whether to re-measure under a newly pre-registered procedure or to treat it as FAIL. The trigger "if it fails, ADR-0011 is revisited" applies to FAIL; the result is not FAIL.

## 2. What was run

The pre-registered order of section 7 was followed: 0 A (warm-up), 1 A, 2 A, 3 B, 4 C, 5 A, 6 C, 7 B, 8 A, 9 B, 10 C, 11 to 13 D, 14 A (closing control). Invalid runs were repeated once, appended in the order they occurred: 0r, 1r, 13r. Each run: 10,000 events, 4 clients, batches of 50, one worker in its container, rate limit raised to 1,000,000, a 120 s idle window before the load.

| Run | Condition | Outcome |
|---|---|---|
| 0 | A warm-up | **invalid**: a browser was opened during it (procedure edit note of 2026-12-24). Excluded from medians in any case |
| 1 | A | **invalid**: the antivirus used 135 CPU-seconds |
| 2 | A | valid; first run of the A/A pair |
| 3 | B | valid |
| 4 | C | valid. The first attempt did not start (pre-run check: a Windows Update worker was running); the driver waited and started it 2.5 minutes later |
| 5 | A | valid; second run of the A/A pair (run 1 invalid, so the pair is the first two valid A runs in sequence order: 2 and 5) |
| 6, 7, 8 | C, B, A | valid |
| 9 | B | valid. The first attempt did not start (Windows Update worker running); started 2.5 minutes later |
| 10, 11, 12 | C, D, D | valid |
| 13 | D | **invalid**: a Windows Update worker appeared during the run |
| 14 | A | valid; closing control |
| 0r | A warm-up | valid by its own checks; it is the warm-up, excluded from medians |
| 1r | A | valid |
| 13r | D | **invalid**: keyboard or mouse input during the run. A run is repeated only once, so D has two valid runs |

A run that did not start is not a run: the pre-run checks failed and nothing was measured. The two refusals are in the driver log (section 6) and listed here so that nothing is hidden.

## 3. Defect: the WSL VM sampler (cause unknown)

The script reads the VM's `/proc/meminfo` and `/proc/vmstat` through one long-running `wsl -d docker-desktop -e sh -c "while :; do …; sleep 1; done"` process per run, at 1 s. In most runs of 2026-12-25 that stream stopped after zero or one sample:

| VM samples | Runs |
|---|---|
| Full series (139 to 170 samples) | 0, 1, 2 (2026-12-24); 3, 5, 13r (2026-12-25) |
| 1 sample, taken before the load | 4, 8, 10, 11, 13, 14, 0r, 1r |
| 0 samples | 6, 7, 9, 12 |

- A single sample taken at the start of a run shows neither the lowest `MemAvailable` during the load nor an `oom_kill` delta, so those runs are UNMEASURED for C6 and for the VM part of C3, the same as runs with no sample.
- **Cause: unknown.** The same loop, run alone afterwards for 12 s, gave 12 samples. The other samplers produced series over the whole of every run: host counters, the 0.5 s memory guard, docker stats, readiness and heartbeat at their set rates. The GPU series (`nvidia-smi -lms 1000`) has fewer lines than seconds in the A runs and in run 13r (about 92 to 124 lines for runs of 135 to 165 s); no criterion item uses it.
- **No after-the-fact substitute.** The VM's `oom_kill` counter counts from VM start. At 16:32 the VM had been up for 444 s (it restarted at about 16:25, between the end of the main sequence and run 13r; the cause of the restart was not established), so the counter does not cover the earlier runs.
- **Related figures that were measured** (reported, not a substitute for C6): container memory from `docker stats` and the VM process's working set from the Windows side. In every run the VM process's working set peaked at 2,413 MB or less (run 3) against the 4 GB cap, and the full VM series that exist show `MemAvailable` never below 2,816 MiB.
- Recorded as a backlog row in the TBD register, target "Phase 3 planning". It was not fixed and nothing was re-run.

## 4. Figures

`avail.` is Windows available memory; `heartbeat late` is the largest lateness of a 1 s heartbeat; `UNMEASURED` marks the VM figures missing because of section 3. Medians use the valid judged runs only.

### Runs

| Output | Start | Cond. | Valid | events/s | p50 / p95 / p99 ms | drain s | host avail. low MB | VM samples | VM MemAvail low MiB | heartbeat late s | antivirus CPU-s | invalid reason |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `run-00-A` | 2026-12-24 21:33 | A | **no** | 3472.2 | 56.2 / 81.6 / 103.9 | 8.3 | 6289.0 | 139 | 2830.6 | 0.01 | 3.2 | browser opened during the run (procedure edit note, 2026-12-24) |
| `run-01-A` | 2026-12-24 22:00 | A | **no** | 2695.4 | 70.3 / 108.7 / 129.5 | 12.83 | 2372.0 | 145 | 2848.9 | 0.01 | 135.4 | antivirus used 135 CPU-seconds |
| `run-02-A` | 2026-12-24 22:05 | A | yes | 3215.4 | 59.4 / 87.1 / 93.1 | 9.06 | 4064.0 | 145 | 2836.3 | 0.0 | 12.3 |  |
| `run-03-B` | 2026-12-25 13:16 | B | yes | 3597.1 | 52.4 / 79.3 / 90.0 | 8.04 | 3470.0 | 142 | 2816.0 | 0.0 | 5.0 |  |
| `run-04-C` | 2026-12-25 13:38 | C | yes | 3472.2 | 53.8 / 81.9 / 95.0 | 8.55 | 4580.0 | 1 | UNMEASURED | 0.0 | 5.5 |  |
| `run-05-A` | 2026-12-25 13:43 | A | yes | 3558.7 | 54.0 / 81.8 / 91.5 | 8.3 | 5965.0 | 139 | 2855.3 | 0.0 | 2.3 |  |
| `run-06-C` | 2026-12-25 13:56 | C | yes | 3496.5 | 54.3 / 82.9 / 97.4 | 9.05 | 4475.0 | 0 | UNMEASURED | 0.0 | 5.3 |  |
| `run-07-B` | 2026-12-25 14:09 | B | yes | 3546.1 | 52.9 / 78.8 / 89.3 | 8.3 | 4549.0 | 0 | UNMEASURED | 0.0 | 4.0 |  |
| `run-08-A` | 2026-12-25 14:22 | A | yes | 3571.4 | 54.6 / 77.3 / 88.3 | 8.3 | 5203.0 | 1 | UNMEASURED | 0.02 | 3.4 |  |
| `run-09-B` | 2026-12-25 14:38 | B | yes | 3636.4 | 53.6 / 83.4 / 93.1 | 8.04 | 4600.0 | 0 | UNMEASURED | 0.0 | 4.2 |  |
| `run-10-C` | 2026-12-25 14:51 | C | yes | 3472.2 | 55.7 / 87.0 / 101.2 | 8.55 | 4489.0 | 1 | UNMEASURED | 0.0 | 5.2 |  |
| `run-11-D` | 2026-12-25 15:04 | D | yes | 1123.6 | 175.9 / 269.3 / 344.5 | 25.64 | 2364.0 | 1 | UNMEASURED | 0.0 | 7.1 |  |
| `run-12-D` | 2026-12-25 15:18 | D | yes | 1063.8 | 177.2 / 290.3 / 399.9 | 26.96 | 2432.0 | 0 | UNMEASURED | 0.0 | 7.0 |  |
| `run-13-D` | 2026-12-25 15:32 | D | **no** | 1057.1 | 185.9 / 297.0 / 348.5 | 26.42 | 2488.0 | 1 | UNMEASURED | 0.0 | 7.3 | a Windows Update worker appeared |
| `run-14-A` | 2026-12-25 15:46 | A | yes | 3533.6 | 53.7 / 84.9 / 91.0 | 8.31 | 5630.0 | 1 | UNMEASURED | 0.0 | 3.7 |  |
| `run-00r-A` | 2026-12-25 15:59 | A | yes | 3508.8 | 54.5 / 80.5 / 93.5 | 8.05 | 5565.0 | 1 | UNMEASURED | 0.0 | 3.1 |  |
| `run-01r-A` | 2026-12-25 16:12 | A | yes | 3125.0 | 60.0 / 92.6 / 104.1 | 8.05 | 5470.0 | 1 | UNMEASURED | 0.0 | 4.3 |  |
| `run-13r-D` | 2026-12-25 16:27 | D | **no** | 3174.6 | 61.5 / 93.5 / 98.2 | 22.29 | 2530.0 | 170 | 2825.2 | 0.0 | 8.0 | keyboard or mouse input during the run |

### Absolute items per run (valid judged runs; D informational)

| Output | Cond. | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C11 |
|---|---|---|---|---|---|---|---|---|---|
| `run-02-A` | A | PASS | PASS | PASS | PASS | PASS | PASS | n/a | PASS |
| `run-03-B` | B | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `run-04-C` | C | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | PASS | PASS |
| `run-05-A` | A | PASS | PASS | PASS | PASS | PASS | PASS | n/a | PASS |
| `run-06-C` | C | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | PASS | PASS |
| `run-07-B` | B | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | PASS | PASS |
| `run-08-A` | A | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | n/a | PASS |
| `run-09-B` | B | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | PASS | PASS |
| `run-10-C` | C | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | PASS | PASS |
| `run-11-D` | D | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | PASS | PASS |
| `run-12-D` | D | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | PASS | PASS |
| `run-14-A` | A | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | n/a | PASS |
| `run-01r-A` | A | PASS | PASS | UNMEASURED (VM oom_kill part) | PASS | PASS | UNMEASURED | n/a | PASS |

### Absolute items per condition

| Item | A | B | C | D (informational) |
|---|---|---|---|---|
| C1 | PASS | PASS | PASS | INCONCLUSIVE (fewer than 3 valid runs) |
| C2 | PASS | PASS | PASS | INCONCLUSIVE (fewer than 3 valid runs) |
| C3 | INCONCLUSIVE: UNMEASURED in run-08-A, run-14-A, run-01r-A | INCONCLUSIVE: UNMEASURED in run-07-B, run-09-B | INCONCLUSIVE: UNMEASURED in run-04-C, run-06-C, run-10-C | INCONCLUSIVE (fewer than 3 valid runs) |
| C4 | PASS | PASS | PASS | INCONCLUSIVE (fewer than 3 valid runs) |
| C5 | PASS | PASS | PASS | INCONCLUSIVE (fewer than 3 valid runs) |
| C6 | INCONCLUSIVE: UNMEASURED in run-08-A, run-14-A, run-01r-A | INCONCLUSIVE: UNMEASURED in run-07-B, run-09-B | INCONCLUSIVE: UNMEASURED in run-04-C, run-06-C, run-10-C | INCONCLUSIVE (fewer than 3 valid runs) |
| C7 | n/a | PASS | PASS | INCONCLUSIVE (fewer than 3 valid runs) |
| C11 | PASS | PASS | PASS | INCONCLUSIVE (fewer than 3 valid runs) |

### Noise

A/A pair: run-02-A, run-05-A; valid judged A runs: run-02-A, run-05-A, run-08-A, run-14-A, run-01r-A

| Figure | A values | paired | spread | noise |
|---|---|---|---|---|
| events/s | 3215.4, 3558.7, 3571.4, 3533.6, 3125.0 | 0.1014 | 0.1263 | **0.1263** |
| p95 ms | 87.1, 81.8, 77.3, 84.9, 92.6 | 0.0628 | 0.1802 | **0.1802** |
| drain s | 9.06, 8.3, 8.3, 8.31, 8.05 | 0.0876 | 0.1217 | **0.1217** |

### Relative items

| Item | Cond. | median A | median X | X range | d | L | noise | verdict |
|---|---|---|---|---|---|---|---|---|
| C8 | B | 3533.6 | 3597.1 | 3546.1 to 3636.4 | -0.0180 | 0.1 | 0.1263 | INCONCLUSIVE (noise > L) |
| C9 | B | 84.9 | 79.3 | 78.8 to 83.4 | -0.0660 | 0.2 | 0.1802 | PASS |
| C10 | B | 8.3 | 8.0 | 8.04 to 8.3 | -0.0313 | 0.25 | 0.1217 | PASS |
| C8 | C | 3533.6 | 3472.2 | 3472.2 to 3496.5 | +0.0174 | 0.2 | 0.1263 | PASS |
| C9 | C | 84.9 | 82.9 | 81.9 to 87.0 | -0.0236 | 0.5 | 0.1802 | PASS |
| C10 | C | 8.3 | 8.6 | 8.55 to 9.05 | +0.0301 | 0.5 | 0.1217 | PASS |
| C8 | D (informational) | 3533.6 | 1093.7 | 1063.8 to 1123.6 | +0.6905 | 0.2 | 0.1263 | INCONCLUSIVE (fewer than 3 valid runs) |
| C9 | D (informational) | 84.9 | 279.8 | 269.3 to 290.3 | +2.2956 | 0.5 | 0.1802 | INCONCLUSIVE (fewer than 3 valid runs) |
| C10 | D (informational) | 8.3 | 26.3 | 25.64 to 26.96 | +2.1687 | 0.5 | 0.1217 | INCONCLUSIVE (fewer than 3 valid runs) |

### Model placement and resources (B, C, D)

| Output | model | VRAM share | VRAM MiB steady | GPU util under load (median) | model load s | gen. requests | failed | tokens/s median | host CPU % under load (median) |
|---|---|---|---|---|---|---|---|---|---|
| `run-03-B` | qwen2.5:3b | 1.0 | 2143.0 | 0.0 | 3.57 | - | - | - | 17.6 |
| `run-04-C` | qwen2.5:3b | 1.0 | 2143.0 | 97.0 | 2.51 | 9 | 0 | 51.6 | 25.7 |
| `run-06-C` | qwen2.5:3b | 1.0 | 2143.0 | 97.0 | 2.56 | 9 | 0 | 51.5 | 30.7 |
| `run-07-B` | qwen2.5:3b | 1.0 | 2143.0 | 0.0 | 2.24 | - | - | - | 13.3 |
| `run-09-B` | qwen2.5:3b | 1.0 | 2143.0 | 0.0 | 2.54 | - | - | - | 14.5 |
| `run-10-C` | qwen2.5:3b | 1.0 | 2143.0 | 97.0 | 2.69 | 9 | 0 | 51.6 | 27.5 |
| `run-11-D` | qwen2.5:7b | 0.448 | 2279.0 | 27.0 | 7.35 | 4 | 0 | 6.9 | 73.6 |
| `run-12-D` | qwen2.5:7b | 0.448 | 2279.0 | 35.0 | 6.91 | 4 | 0 | 6.9 | 75.3 |
| `run-13-D` | qwen2.5:7b | 0.448 | 2279.0 | 29.5 | 6.97 | 4 | 0 | 6.9 | 76.2 |
| `run-13r-D` | qwen2.5:7b | None | 0.0 | 23.5 | 15.74 | 2 | 0 | 7.2 | 68.2 |

In run 13r the model-load request returned HTTP 500 after 15.7 s, so `/api/ps` listed no model after the load step (empty VRAM columns above). `qwen2.5:7b` was listed at the end of the run, with the same 0.448 GPU share as in runs 11 to 13. The run is invalid in any case (input during the run), and its throughput (3,174.6 events/s) is not comparable with runs 11 and 12: only 2 generation requests ran during its load window, against 4.

## 5. GPU and CPU split

- **`qwen2.5:3b` (B, C): entirely on the GPU.** `/api/ps` reports `size_vram` equal to `size` (GPU share 1.0, 2,143 MiB of VRAM) with a 4,096-token context in every B and C run. In C the GPU was busy (median 97 % utilisation under load) while the stack ran: generation at about 51.6 tokens/s, 9 requests per run, none failed, no reload (largest `load_duration` after the first request 0.006 s). Host CPU under load: median 13 to 18 % in B, 26 to 31 % in C. Ollama's own process stayed below 80 MB working set.
- **`qwen2.5:7b` (D): split between GPU and CPU.** `/api/ps` reports a GPU share of 0.448 (about 2.3 GB of 5.2 GB in VRAM); the rest runs on the CPU. Generation fell to about 6.9 tokens/s and host CPU under load rose to a median of 74 to 75 % in the valid runs.

## 6. Informational: `qwen2.5:7b` (condition D)

**Informational only. D never changes the verdict, and with two valid runs (11, 12) every D item is INCONCLUSIVE by the run-count rule.** What was observed:

- Every absolute check that was measured held in runs 11 and 12: 10,000 accepted and 10,000 rows, reconciliation balanced, no 5xx or 429, readiness always `ready`, host available memory at least 2,364 MB, heartbeat on time, no resource-exhaustion event. C6 and the VM part of C3 are UNMEASURED in both (section 3).
- Against the A medians, ingestion slowed substantially: median throughput 1,093.7 events/s (A: 3,533.6), about 69 % lower; median p95 latency 279.8 ms (A: 84.9 ms), about 3.3 times; median drain 26.3 s (A: 8.3 s), about 3.2 times. Had D been judged with C's tolerances, those figures would be far outside them.
- The likely mechanism is the CPU share of the model (section 5), which competes with the API and worker; this was not separately tested.

## 7. Deviations from the plan, all stated

- **When the runs were made.** The overnight driver of 2026-12-24 (procedure edit note) made no run: the laptop entered Modern Standby at about 23:15 after the builder turned the display off, the driver was suspended until 10:17, found its 06:30 deadline passed and stopped without starting Docker. Runs 3 to 14, 0r and 1r were made on 2026-12-25 from 13:16 by the same driver logic with a later deadline (23:59). The driver also held a Windows keep-awake request (display and system required) for its lifetime, released on exit; this changes no setting.
- **Run 13r** was made by a second, one-item driver after the main sequence, because the main driver repeated only runs 0 and 1. `sequence-end.json` was written by the main sequence before run 13r; the one-item driver wrote its own end record after 13r, `sequence-end-163234.json`. The VM had restarted between the two (section 3).
- **Throttling, power, antivirus.** No run showed CPU or GPU throttling; every run was on mains with the Balanced plan and an unchanged power mode; antivirus CPU-seconds were at most 12.3 in valid runs.
- **Commit charge** (reported, not judged, amendment A1) peaked at 81.8 to 99.9 % of a current commit limit between 19.0 and 32.6 GB; Windows grew the limit as needed. No resource-exhaustion event (ID 2004) in any run.
- **Nothing was re-run because of a number.** Every run made is listed, valid or not.

## 8. Commands

```text
uv run --locked python scripts/measure_p2_17.py --runs <N> --record-sequence <start|none> --no-cool-down   # one run, from the driver
uv run --locked python scripts/measure_p2_17.py --runs --repeat <N> --record-sequence none --no-cool-down   # repeat of invalid run N
uv run --locked python scripts/measure_p2_17.py --runs --record-sequence end                               # end-of-sequence record
```

The drivers that waited for a quiet machine and called these commands are outside the repository (procedure edit note of 2026-12-24); their logs are summarised in section 2. The figures and verdicts in sections 1 and 4 were computed from the run outputs with a small script outside the repository that applies the criterion's rules as written, with one addition: a run whose VM series has fewer than 30 samples is UNMEASURED for C6 and the VM part of C3 (every run has either at least 139 samples or at most 1).

## 9. Not verified

- Why the VM sampler stopped (section 3), and why the VM restarted at about 16:25.
- Why the 7b model-load request of run 13r returned HTTP 500.
- C6 and the VM `oom_kill` part of C3 in the runs listed in section 1.
- Whether the throughput noise of A (runs 2 and 1r were the slowest valid A runs) has a cause on the machine; no cause was identified.

## 10. Options for the owner (the builder decides none of them)

1. **Re-measure under a newly pre-registered procedure** with a fixed VM sampler (for example one short `wsl` call per sample instead of one long-running stream) and a decision on how A noise is handled for C8 B. The criterion of this run stays as it is.
2. **Treat the result as FAIL**, which under the gate text means ADR-0011 is revisited before Phase 3 starts.
3. **Another decision of the owner's own**, recorded with its reasoning (for example accepting the measured items as sufficient and recording C6 and C8 B as limitations).
