# P3-12 (proposed gate): VM memory re-measured with a working sampler and the chosen model

**DELEGATED criterion, owner review pending.** Written 2026-12-25, before any run. Not edited after the first measurement run. The approved P2-17 criterion ([P2-17-PROCEDURE.md](../phase-2/P2-17-PROCEDURE.md)) is not changed by this file.

## 1. Purpose

P2-17 was closed by risk acceptance with VM headroom unmeasured in 12 of 14 runs, because the sampler stopped. This procedure measures it with a sampler that proves it kept sampling.

## 2. The sampler and its self-check

- **Mechanism:** a helper container of the project's own image, started by the script, reads `/proc/meminfo` and `/proc/vmstat` once per second and prints one line with a sequence number. A container sees the VM's own values in these files. No `wsl.exe` stream is involved.
- **Self-check:** (a) the first sample must arrive within 10 s, or the run does not start; (b) during the run, 5 s without a new sample aborts it; (c) afterwards the sequence numbers must have no hole, no gap may exceed 5 s, and at least 95 % of the expected samples must exist.
- A run that fails the self-check is **invalid**. It never yields a memory figure.
- **Proof before use:** a unit test feeds the checker a stream that stops, one with a hole and one that never starts; each must fail. A live test kills the helper in mid-run; the run must be reported invalid.
- The helper's own memory (a few MiB) is part of the measured VM and is stated.

## 3. Conditions

Load, clients, batch size and rate limit are those of P2-17 section 4 (10,000 events, 4 clients, batches of 50, one worker), with a 60 s idle window first.

| Condition | Services | Model |
|---|---|---|
| **A** | core profile | none |
| **C** | core profile | chosen chat model generating back-to-back during the load (the fixed P2-17 prompt) |
| **R** | core and `sample` profiles | chosen chat and embedding models, answering the seeded questions back-to-back through the sample app during the load |

Order: A (warm-up, not judged), A, A, C, R, A, R, C, C, R, A. So A has 4 judged runs, C and R have 3. Cool-down 60 s between runs. The first two judged A runs are the A/A pair.

## 4. Guards, invalid runs, repeats

- Windows available memory below 1,024 MB aborts the run. That is a **FAIL**, not an invalid run.
- Invalid: sampler self-check failed; keyboard or mouse input; Windows Update worker; loss of mains power; a model of another session appears; the script itself fails.
- An invalid run is repeated once at the end. A valid run is never repeated. Every run is reported.
- Pre-run checks as in P2-17 section 5 step 1.

## 5. Pass criterion

Every valid run of A, C and R must meet the absolute items.

| Item | Threshold |
|---|---|
| V1 Sampler | self-check passed |
| V2 VM memory | lowest `MemAvailable` at least 400 MiB (P2-17 C6) |
| V3 No exhaustion | VM `oom_kill` change 0; no container restarted or killed for memory |
| V4 Host memory | lowest Windows available memory at least 1,536 MB (P2-17 C5) |
| V5 No event lost | 10,000 accepted, 10,000 rows, reconciliation balanced. In R the sample app's own events are counted in addition |
| V6 Models really used | the chosen models are resident at the end; every generation in C succeeded; in R at least 95 % of questions were answered |
| V7 Throughput | C: median at least 0.80 of A. R: reported, not judged |
| V8 Batch latency p95 | C: median at most 1.50 times A. R: reported, not judged |

Noise and the relative verdicts follow P2-17: noise = the larger of the A/A difference and the spread of A over its median; noise above the tolerance makes V7 or V8 INCONCLUSIVE.

**PASS:** every item passes in every condition. **FAIL:** any item fails. **INCONCLUSIVE:** nothing failed, but a condition has fewer than 3 valid runs or a relative item cannot be decided. INCONCLUSIVE is not a PASS and leaves the owner's condition open.

R is not judged on throughput because no document sets a target for the sample app beside the load.
