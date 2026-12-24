# P2-17: home-machine re-measurement of the core profile, procedure and pass criterion

- **Gate:** P2-17 (docs/PHASE_GATES.md, Phase 2). Text, quoted: "Home-machine re-measurement of the core profile (ADR-0011 amendment): Redis, PostgreSQL, API and worker, with and without `qwen2.5:3b` loaded (the model installed on the home laptop, VERIFIED 2026-12-18; the Phase 3 model choice of P3-11 is not needed for this gate), using the procedure of BASELINE_REPORT.md section 8.3 written before the run. The pass criterion is `TBD (Phase 2)` and is recorded before the measurement. If it fails, ADR-0011 is revisited before Phase 3 starts."
- **Written:** 2026-12-24, before any measurement run. No P2-17 run has been made when this file is first committed. Every output file under `docs/evidence/phase-2/p2-17/outputs/` must carry a time later than that commit.
- **Status of the criterion:** **APPROVED BY OWNER on 2026-12-24**; item C5 amended the same day before the first measurement run (amendment A1, under the owner's delegation). It is **not edited after the first measurement run**.
- **Machine:** `home`. Coarse facts only: Windows 11 Home, about 15 GB RAM, 6 cores and 12 threads, a 4 GB NVIDIA GPU (plus an integrated GPU that Ollama does not use), Docker Desktop on WSL2 with `.wslconfig` `memory=4GB`, `swap=2GB` (ADR-0018 D28, applied on 2026-12-22). The limit is recorded and **not changed** during this gate.
- **Model runtime:** Ollama 0.40.25, installed by the owner (installer checksum not verified, installed by the owner), serving on 127.0.0.1:11434 only. Models: `qwen2.5:3b` (Q4_K_M, 3.1B parameters, 1.80 GB, digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`, pulled on 2026-12-24 with the owner's approval; Ollama checked the SHA-256 of each layer during the pull) and `qwen2.5:7b` (Q4_K_M, 7.6B, 4.36 GB, digest `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`, installed by the owner).
- **Evidence kinds:** `fixture` for condition A (no model), `live-model` for B, C and D. Every output names its kind in its header.

## 1. What this gate is for

ADR-0011's amendment of 2026-12-18 says the home laptop "can host the core profile plus a 3B model today" on evidence that had **no API and no worker** (they were not built), single samples, and no WSL memory cap. Phase 2 built the API and the worker, and ADR-0018 D28 applied a 4 GB WSL cap. P2-17 checks whether the claim still holds with the real core profile under the Phase 2 load, with the model resident and with the model working.

## 2. Relation to BASELINE_REPORT section 8.3

The gate requires the procedure of BASELINE_REPORT.md section 8.3. Each step of 8.3 is listed below with what this procedure does with it. Nothing in 8.3 is weakened without being said here.

| 8.3 step | Here | Kept, extended or narrowed |
|---|---|---|
| Row 1: record the daemon, backend and resources (`docker version`, `docker info`, disk image locations) | Recorded once at the start of the sequence and once at the end (`docker version`, `docker info` CPU and memory lines, `docker system df`) | **kept** |
| Row 2: Docker to host Ollama (`host.docker.internal:11434`, HTTP 200) | Run once at the start, from a throwaway container of the project's own app image (`python -c` with `urllib`), so no extra image is pulled. Ollama stays bound to 127.0.0.1 | **kept** (different client image, same check) |
| Row 3: Redis and PostgreSQL idle for 120 s, then `docker stats` | Every run has a 120 s idle window after the stack is ready (and after the model is loaded, in B, C and D). Container memory is sampled through that window, not once | **extended**: the API and the worker are included, and a time series replaces the single sample |
| Row 4: disk (`docker system df`) | Start and end of the sequence | **kept** |
| Row 5: licence | Not repeated: it is not a measurement, and whether the `personal` plan covers this use remains the owner's decision | **not repeated** (not a resource figure) |
| Memory table: host free RAM, `vmmemWSL` working set (private bytes), container memory, VRAM, in the states "no model", "model loaded", "model unloaded" | All of these are sampled every second through each run. The "unloaded" state is the next condition-A run | **extended** (time series, peaks and steady values, plus commit charge, paging, Ollama process memory, GPU split, CPU, throttling) |
| Memory states (a) "apps open" and (b) "browser closed" | **Only state (b)** is measured, made stricter: the browser closed, other projects' containers stopped, chat and media apps closed. The code editor stays open, because this session runs inside it (the same limit as 8.3 had). | **narrowed** to the operating state that ADR-0011 amendment decision 4 sets for live-model runs ("browser closed, other projects' containers stopped, optional profiles off"). State (a) is not a supported state for live-model runs and is not judged |
| "Host free RAM" = `FreePhysicalMemory` | Both are recorded: Windows **available** memory (`\Memory\Available MBytes`: free plus standby, which Windows can hand out at once) and **free** memory (`\Memory\Free & Zero Page List Bytes`, the 8.3 figure). The criterion uses **available** | **extended**. Note: the ADR-0011 figures (1.90 GB and 0.89 GB) are *free*, not *available*, so they are lower than an available figure for the same moment. They are not compared directly |
| Cleanup commands | `docker compose down --volumes --remove-orphans` after every run; at the end a check that no container or volume of this procedure is left; the model unloaded with `keep_alive: 0` | **kept** |

## 3. Conditions

All conditions run the **core profile from the repository's `docker-compose.yml` unchanged**: `redis`, `postgres`, the one-shot `migrate`, `api` and **one** `worker`, all in containers, on loopback ports.

| Condition | Model state | Judged? | Evidence kind |
|---|---|---|---|
| **A** | No model loaded (`/api/ps` empty before the run starts) | yes (reference) | `fixture` |
| **B** | `qwen2.5:3b` loaded before the idle window and kept resident with `keep_alive: "30m"`, **idle** (no request) for the whole run | yes | `live-model` |
| **C** | Same as B, and from the moment the first batch is sent until the stream has drained, one client thread sends generation requests back-to-back (the fixed prompt below) | yes | `live-model` |
| **D** | Same as C with `qwen2.5:7b` | **no, informational only**. It never counts towards PASS or FAIL unless the owner says so in writing | `live-model` |

**How the model is loaded (B, C, D):** `POST http://127.0.0.1:11434/api/generate` with `{"model": "<model>", "keep_alive": "30m", "options": {"num_ctx": 4096}}` and no prompt. Ollama loads the model and returns without generating. `num_ctx` is fixed at 4096 (the context observed in BASELINE_REPORT section 8.2) and the generation requests use the same value, so a generation request never reloads the model with a different context size. Every B, C and D run loads the model in its own setup and unloads it at its end (`keep_alive: 0`). So every run starts with no model loaded, and the load time is measured in each one.

**The fixed generation request (C, D):** `POST /api/generate` with
`{"model": "<model>", "prompt": "Count from 1 to 20, separated by commas.", "stream": false, "keep_alive": "30m", "options": {"num_ctx": 4096, "num_predict": 64, "temperature": 0, "seed": 42}}`.
This is the **only prompt sent to any model** in this procedure. From each response the script keeps only `prompt_eval_count`, `prompt_eval_duration`, `eval_count`, `eval_duration`, `load_duration` and `total_duration`, and from them the tokens per second. The `response` text is dropped as soon as the reply has been parsed. It is never written, logged or printed.

**GPU and CPU split:** read from `GET /api/ps` (`size` and `size_vram`; GPU share = `size_vram / size`) after the load and again at the end of the run. It is recorded per run. The 3B and 7B splits are different conditions and are reported separately.

## 4. Workload

The Phase 2 load proof (`docs/evidence/phase-2/outputs/scenarios.json`, scenario `11_load_1_worker`, produced by `tests/integration/test_scenarios.py::test_s11_load_run`), repeated in every run:

| Parameter | Value | Same as Phase 2? |
|---|---|---|
| Events per run | 10,000 | yes |
| Concurrent clients | 4 threads, each sending its share of the batches back-to-back | yes |
| Batch size | 50 events per `POST /v1/events/batch` (NDJSON), 200 batches | yes |
| Event | the same fields `build_event` produces for the Phase 2 proof: a fresh UUID4 `event_id`, `schema_version` `1.0`, `event_type` `request`, `occurred_at` now, `project_id` `sample-rag`, `request_id` `req-p2-17`, `environment` `development`, `operation` `chat.answer`, `status` `success`. No content field, so content capture is irrelevant | yes (`request_id` value differs) |
| Workers | **1** (the Compose default) | yes, as `11_load_1_worker` |
| Rate limit | `DW_RATE_LIMIT_EVENTS_PER_SECOND=1000000` for the run, through the environment that Compose reads. The compose file and the settings default (500) are not changed | yes (`Stack(rate_limit=1_000_000)`) |
| Redis policy | the Compose defaults: `appendfsync always` (ADR-0018 D9), `DRIFTWATCH_REDIS_FSYNC_WAIT=off`, `maxmemory 768mb`, `noeviction` | yes |
| Retries | on a 429 or 503 the sender waits `Retry-After` (default 1 s) and retries, at most 10 attempts per batch, like the SDK's `max_attempts=10` in the proof. Every attempt and its status is counted | equivalent |

**Why this rate limit:** with the default 500 events per second the 10,000 events would take at least 20 s, and the throughput figure would measure the limiter instead of the stack. The Phase 2 load proof raised it for the same reason. It applies only to the containers of this run.

**Differences from the Phase 2 proof, and why:**
1. **The worker runs in its container**, not as a process on the Windows host (the proof's `WorkerProcess`). P2-17 measures the core profile as ADR-0011 defines it (the default Compose profile), and a host worker's memory would land on Windows instead of in the WSL VM, which would put the cost in the wrong place.
2. **Only the 1-worker scenario is repeated.** The 2-worker variant would need `--scale worker=2`, which the compose file refuses because the worker publishes a fixed metrics port. Changing the compose file is out of scope for this gate.
3. **The sender is the measurement script itself** (standard library `urllib`), not the SDK over `httpx`. The wire requests are the same. Its latencies are therefore **not directly comparable** with `scenarios.json`. The verdict compares B and C with A inside this procedure only.

## 5. One run, step by step

Each run gets a fresh stack and leaves nothing behind.

1. **Pre-run checks.** The script refuses to start a run if any of these fails, and records "not started" with the reason. That is not a run and not a result, and the sequence pauses for the owner:
   on mains power; the Windows power plan and power mode equal those recorded at the start of the sequence; no browser process; no Windows Update worker process (`TiWorker`, `TrustedInstaller`, `MoUsoCoreWorker`); no container running except this procedure's; `/api/ps` empty (no model loaded by anyone).
2. **Background record:** process counts by category (browser, editor, Docker/WSL, Ollama, antivirus, indexing, sync, chat/media; counts only, no names of personal apps), antivirus CPU-seconds, Windows available and free memory, GPU temperature.
3. **Samplers start** (they run until step 10):
   - `typeperf` (built into Windows), every 1 s: `\Memory\Available MBytes`, `\Memory\Free & Zero Page List Bytes`, `\Memory\Committed Bytes`, `\Memory\Commit Limit`, `\Memory\Pages/sec`, `\Paging File(_Total)\% Usage`, `\Processor(_Total)\% Processor Time`, `\Processor Information(_Total)\% Processor Performance`, `\Thermal Zone Information(*)\% Passive Limit`, `\Process(vmmemWSL)\Working Set`, `\Process(vmmemWSL)\Private Bytes`, `\Process(ollama*)\Working Set`, `\Process(ollama*)\Private Bytes`. The computer name that `typeperf` puts in column headers is replaced with a generic label before the file is saved.
   - `nvidia-smi --query-gpu=` memory used, GPU utilisation, temperature, SM clock and the thermal-slowdown flags, every 1 s (numbers only, not the GPU name).
   - The WSL VM from inside, every 1 s: `MemTotal`, `MemAvailable`, `SwapTotal`, `SwapFree` from `/proc/meminfo` and `oom_kill` from `/proc/vmstat` of the `docker-desktop` distribution.
   - `docker stats --no-stream` for this run's containers, as often as it returns (about every 2 s): memory and CPU per container.
   - `/readyz` every 1 s.
   - A heartbeat thread that sleeps 0.5 s and records how late it wakes. That measures whether the system stayed responsive.
4. **Stack up:** `docker compose --project-name <random> up --detach --wait --no-build` with throwaway passwords and a throwaway token made at run time (Python `secrets`), passed only through the environment of the Compose process, never printed or written. Ports are free loopback ports.
5. **Model (B, C, D only):** load as in section 3, record the load time and `/api/ps`.
6. **Idle window: 120 s** with nothing sent (section 8.3 row 3). The **steady** figures are the median of the last 60 s of this window.
7. **Load:** the 4 senders send the 10,000 events. In C and D the generation thread starts with the first batch.
8. **Drain:** wait until the Redis stream length is 0 (read with a plain RESP `XLEN` over the loopback socket every 0.25 s), at most 300 s, as in the Phase 2 proof. In C and D the generation thread stops when the drain ends (it finishes the request in hand).
9. **Reconcile:** `uv run python scripts/reconcile.py` (an existing project tool, unchanged), pointed at this run's loopback ports through the environment. It prints counts only. Then `SELECT count(*) FROM request_observations` through `psql` in the container, `docker inspect` for each container's restart count and `OOMKilled`, and the number of API and worker log lines at level `error` or `critical` (**counts only**; the log text is not saved).
10. **Model out, samplers stop:** `/api/ps` again (split at the end), then unload with `keep_alive: 0` (B, C, D).
11. **Stack down:** `docker compose down --volumes --remove-orphans --timeout 5`. Check that no container or volume of this project name is left.
12. **Cool-down:** at least 120 s with nothing running, and in any case until the GPU temperature is within 5 °C of its reading at the start of the sequence, for at most 10 minutes. The cool-down length is recorded.

**Peak** figures are taken over the whole run, from step 4 to the end of step 8 (lowest available memory, highest working sets, commit charge, VRAM, container memory). **Steady** figures come from step 6.

## 6. What is measured per run (all saved)

| Group | Figures |
|---|---|
| Ingestion | accepted events per second (10,000 / time from the first send to the last response); latency per batch including retries, p50, p95, p99 (the percentile function of `tests/integration/proof.py`); HTTP status counts per attempt; retries; time from the last accept to an empty stream (**drain time**); worker lag is not measured (it needs a database query of every row; out of scope) |
| Correctness | client-accepted count; rows in `request_observations`; the reconcile output (`accepted`, `in_stream`, `pending`, `persisted`, `duplicates_ignored`, `dead_lettered`, `balanced`); container restarts and `OOMKilled`; VM `oom_kill` delta; error-level log line counts |
| Readiness | every `/readyz` state seen from the end of step 4 to the end of step 8 |
| Host memory | Windows available and free memory (steady, lowest); commit charge and commit limit (steady, peak); pages per second (steady, peak); paging-file use |
| WSL VM | `vmmemWSL` working set and private bytes (steady, peak); inside the VM `MemAvailable` (steady, lowest) and swap used (peak) |
| Containers | memory and CPU per container (steady, peak) |
| Model | Ollama process memory (steady, peak); VRAM used (steady, peak); `/api/ps` size, `size_vram`, GPU share, at load and at the end; load time; in C and D the number of generation requests, tokens generated, median tokens per second |
| CPU and heat | total CPU % (steady, peak, median during load); `% Processor Performance`; thermal-zone `% Passive Limit` (lowest); GPU temperature (peak) and thermal-slowdown flags |
| Responsiveness | heartbeat: largest late wake-up |
| Background | category counts at start and end; antivirus CPU-seconds during the run; whether a Windows Update worker appeared |

**Throttling** is detected in two ways. The CPU counts as throttled if the thermal-zone `% Passive Limit` falls below 100 in any sample. The GPU counts as throttled if `nvidia-smi` reports a hardware or software thermal slowdown in any sample. If the passive-limit counter does not exist on this machine, CPU throttling is reported as **not detectable by this method** (not as "no throttling").

## 7. Repetitions and order (pre-registered)

15 runs, in this order. The whole sequence happens in one sitting, on mains power, with the same power plan and mode.

| # | Condition | Note |
|---|---|---|
| 0 | A | **warm-up**: reported in full, excluded from medians (warms image and file caches) |
| 1 | A | A/A pair, first |
| 2 | A | A/A pair, second |
| 3 | B | |
| 4 | C | |
| 5 | A | |
| 6 | C | |
| 7 | B | |
| 8 | A | |
| 9 | B | |
| 10 | C | |
| 11 | D | informational |
| 12 | D | informational |
| 13 | D | informational |
| 14 | A | closing control: shows drift over the sequence; counts as an A run |

So A has 5 judged runs (1, 2, 5, 8, 14), B has 3 (3, 7, 9), C has 3 (4, 6, 10) and D has 3. For every figure the results report **every run, the median and the range (min to max)**, never only the best run.

**Run-to-run noise.** For each figure that is judged relative to A:
`noise = max(|A1 − A2| / mean(A1, A2), (max(A) − min(A)) / median(A))`,
where A1 and A2 are the A/A pair and A is the set of valid judged A runs. This is the larger of the paired noise and the spread of all A runs, which is deliberately conservative.

## 8. Abort guards, invalid runs and repeats (safety, not criteria)

| Event | Action | What it means for the verdict |
|---|---|---|
| Windows available memory below **1,024 MB** in any sample | **Abort the run at once**: stop the senders and the generation thread, unload the model, stack down. Record it | Not invalid: it is a **result**. It counts as a FAIL of item C5 (host headroom) for that condition, and it is **not repeated** |
| Heartbeat more than **10 s** late (system unresponsive) | Abort as above | A result: FAIL of item C11 (responsiveness) for that condition, not repeated |
| Model load fails, or Ollama stops answering, in B, C or D | Record it, finish or abort the run as possible | A result: FAIL of item C7 for B or C (informational for D), not repeated |
| Throttling detected (section 6) | Finish the run, mark it **invalid** | Repeated once, see below |
| A Windows Update worker appears, the antivirus uses more than 60 CPU-seconds during the run, power leaves mains, the power plan or mode changes, or the owner reports using the machine during the run | Mark the run **invalid** | Repeated once, see below |
| A failure of the procedure itself (a script crash, Docker not answering before the stack is up) | Mark the run **invalid**, keep its output | Repeated once, see below |

**Repeat rule:** an invalid run is repeated **once**, appended to the end of the sequence in the order the invalid runs occurred, and its output is kept next to the repeat. If the repeat is also invalid, the condition may have fewer than 3 valid runs, which makes every relative item for that condition INCONCLUSIVE. A valid run is **never** repeated, whatever its numbers. If an abort or invalid run happens in the A/A pair, the pair is formed from the next two valid A runs in sequence order. This substitution is stated in the results.

## 9. Tools and outputs

- **Script:** `scripts/measure_p2_17.py`, standard library only. It calls `docker`, `typeperf`, `nvidia-smi`, `wsl`, `powershell` (for the pre-run checks and process counts) and `uv run python scripts/reconcile.py` as subprocesses, and Ollama's HTTP API on 127.0.0.1. Its header says that it is a measurement tool for P2-17. It changes no application code, compose file, migration, setting default or test.
- **Dry mode:** `--dry-run` runs one shortened condition-A run (1,000 events, 10 s idle, no model) to show the script works before the sequence. Its output is saved under `outputs/dry-run/`, labelled "dry run, not a measurement", and is not used in the verdict.
- **Outputs**, under `docs/evidence/phase-2/p2-17/outputs/`: per run `run-NN-<condition>.json` (summary and every figure in section 6, with `evidence_kind`, `machine: home`, condition, run number, start and end time, validity and reason) and the raw sampler files (`run-NN-<condition>-typeperf.csv`, `-gpu.csv`, `-vm.csv`, `-docker.jsonl`, `-readyz.jsonl`, and for C and D `-gen.jsonl` with timings and token counts only). Also `sequence.json` (versions, power plan, `docker info` lines, `docker system df` before and after, the Docker-to-Ollama check).
- **Results:** `docs/evidence/phase-2/p2-17/results.md`. The gate's evidence column asks for "new BASELINE_REPORT.md section, labelled `home`, with commands and real output". A short dated section 8.5 in BASELINE_REPORT.md that points to the results, the commands and the outputs is proposed for Stage 3, **subject to the owner's approval** (BASELINE_REPORT is an approved baseline document).
- **Privacy:** no secret, address other than loopback, user or host name, absolute path, serial number or exact laptop model in any output. Generic labels replace project and user names. No model output text.

## 10. Who decides what

The builder runs the procedure and reports PASS, FAIL or INCONCLUSIVE against the approved criterion, item by item. The builder does **not** close the gate, does not edit ADR-0011 and does not pick a remedy. If the result is FAIL or INCONCLUSIVE, the results list options for the owner.

---

## PASS CRITERION (proposed, to be approved by the owner before any run)

Status: **APPROVED BY OWNER, 2026-12-24**, before any measurement run; item C5 **amended on 2026-12-24 before the first measurement run** (amendment A1 below, a builder decision under the owner's delegation). Frozen from the first measurement run onwards.

### Where the numbers come from

- **ADR-0011 amendment, 2026-12-18:** the promise is qualitative ("can host the core profile plus a 3B model"). The figures it cites are host *free* RAM of 1.90 GB (browser closed, model loaded) and 0.89 GB (apps open), and BASELINE_REPORT 8.3 says the 0.9 GB state "may not" absorb the API and worker. Decision 4 sets the operating state for live-model runs. Decision 5 sets this gate. **The ADR states no throughput, latency or headroom number.**
- **BASELINE_REPORT section 8.3:** procedure, metrics and states (section 2 above). No numeric threshold.
- **ADR-0018 D16 and the Phase 2 load proof:** zero loss and balanced reconciliation are the established Phase 2 standard (`rows == accepted == 10,000`).
- **docs/phase-2/api.md:** the readiness states, and `ready` as the normal one.
- **This prompt (P2-17):** the 1 GB abort floor and the required coverage of the criterion.
- Everything else below is **the builder's own judgement**, marked as such, with its reasoning.

### Items

Items C1 to C7 and C11 apply to **every valid run of A, B and C, one by one** (one bad run is enough to fail the item for its condition). Items C8 to C10 compare the **median of B and of C with the median of A**. D is reported against the same items, labelled informational, and never changes the verdict.

| Item | Threshold | Source or reasoning |
|---|---|---|
| **C1 No event lost** | client-accepted = 10,000; rows in `request_observations` = 10,000; `dead_lettered` = 0; stream empty within 300 s of the last accept | Phase 2 load proof assertion and its 300 s drain limit; ADR-0018 D16 |
| **C2 Reconciliation balanced** | `scripts/reconcile.py` exits 0 (`balanced: true`, `in_stream` 0, `pending` 0) | ADR-0018 D16 |
| **C3 No server error, no exhaustion** | zero responses with status ≥ 500 on any attempt, of any code; zero 429; every container restart count 0 and `OOMKilled` false; VM `oom_kill` delta 0; zero API or worker log lines at `error` or `critical` | Gate and prompt: "no 5xx caused by resource exhaustion". **Own judgement:** stricter than the wording. With the rate limit raised and 10,000 events far below the 100,000-entry and 768 MB guards, no 5xx or 429 is expected at all, so every one fails the item instead of being sorted by cause after the fact |
| **C4 Readiness stays ready** | every `/readyz` sample from "stack up" to "drained" is `ready` (no `degraded`, no `not_ready`, no timeout over 5 s) | api.md readiness table; prompt |
| **C5 Host memory headroom** (amended 2026-12-24 before the first measurement run, see amendment A1) | lowest Windows **available** memory ≥ **1,536 MB** in every sample; **no Windows resource-exhaustion event** (System log, source `Microsoft-Windows-Resource-Exhaustion-Detector`, event ID 2004) between the start and the end of the run; no abort on the 1,024 MB guard. Commit charge and commit limit are reported, not judged | **Own judgement.** 1.5 GB is the abort floor (1 GB, from the prompt) plus 0.5 GB because 1-second samples can miss shorter dips. It sits between the two ADR-0011 states (0.89 GB judged unsafe, 1.90 GB judged a thin fit), although those were *free*, not *available*, figures. Event 2004 is what Windows logs when commit charge approaches the limit and the system is low on virtual memory |
| **C6 WSL VM headroom** | lowest VM `MemAvailable` ≥ **400 MiB** (10 % of the 4 GB cap); no OOM (as C3) | **Own judgement.** durability.md sizes Redis at 768 MB "to stay inside the 4 GB WSL limit with PostgreSQL beside it". 10 % spare shows that this still holds with the API, the worker and the load. The swap used is reported, not judged |
| **C7 Model really loaded (B, C)** | load succeeds; `/api/ps` lists `qwen2.5:3b` after the load and at the end of the run; in C every generation request succeeds and no request after the first has `load_duration` over 1 s (no reload) | Gate: "with `qwen2.5:3b` loaded". The 1 s reload threshold is **own judgement** (a warm request's `load_duration` is a few milliseconds, and a reload of 1.8 GB takes seconds; 8.2 measured 3.2 s) |
| **C8 Throughput** | median accepted events per second: **B ≥ 0.90 × A**; **C ≥ 0.80 × A** | **Own judgement.** No document sets a throughput target (the Phase 2 load run is "not a benchmark"). B is an idle resident model, so it should cost almost nothing: 10 %. C is a model working beside the stack, which Phase 3 live runs will do, so it is allowed 20 % |
| **C9 Accept latency** | median over runs of the per-run **p95** batch latency: **B ≤ 1.20 × A**; **C ≤ 1.50 × A**. p50 and p99 are reported, not judged | **Own judgement**, the same reasoning as C8. p99 of 200 batches is about the second-worst batch, too noisy to judge on |
| **C10 Drain time** | median drain time: **B ≤ 1.25 × A**; **C ≤ 1.50 × A** | **Own judgement.** The worker's catch-up is where a CPU-hungry model shows first. It is looser than throughput for B because it is a single short interval per run |
| **C11 System stays responsive** | the heartbeat is never more than **2 s** late; no abort on the 10 s guard | **Own judgement.** 2 s is a stall a person at the keyboard would notice. The 10 s abort is the safety guard |

### Verdict rules per item

- **Absolute items (C1 to C7, C11):** PASS for a condition if every valid run of that condition meets the threshold. FAIL if any valid run, or any run aborted by a guard, misses it. INCONCLUSIVE if the condition has fewer than 3 valid runs and none failed.
- **Relative items (C8 to C10),** with tolerance L (for example 0.10 for B throughput) and the noise of section 7. The degradation d is `1 − median(X)/median(A)` for throughput and `median(X)/median(A) − 1` for latency and drain.
  - If the noise is greater than L, the item is **INCONCLUSIVE**: A cannot be measured more finely than the tolerance it is judged by.
  - Otherwise **PASS** if d ≤ L, **FAIL** if d > L + noise, and **INCONCLUSIVE** if L < d ≤ L + noise.
  - Fewer than 3 valid runs in X, or fewer than 3 valid judged A runs: INCONCLUSIVE.
- **Overall:** **PASS** if every item is PASS for both B and C (and A meets C1 to C6 and C11). **FAIL** if any item is FAIL. Otherwise **INCONCLUSIVE**.

### What each outcome triggers

- **PASS:** reported as PASS. The **owner** closes P2-17 (or not). ADR-0011 stands.
- **FAIL:** per the gate text, **ADR-0011 is revisited before Phase 3 starts** (a further amendment or a superseding ADR). The results name the failed items and list options. The builder decides nothing.
- **INCONCLUSIVE:** reported with the reason (noise or missing runs). The owner decides whether to re-measure under a newly pre-registered procedure or to treat it as FAIL. This document does not decide that.

### Approval record

- **2026-12-24: APPROVED BY OWNER**, in chat, in answer to "Approve the criterion as written, or list the items you want changed." Answer: "approved". No item was changed. The same answer covered the Stage 2 prerequisites listed with the question: starting Docker Desktop for the sequence, building the app image if it is missing, the owner closing the browser, chat and media apps and stopping other containers, and a short dated BASELINE_REPORT.md section 8.5 that points to the results.

### Amendment A1 (2026-12-24, after the dry run, before the first measurement run): item C5

- **Original text of C5, as approved:** "lowest Windows **available** memory ≥ **1,536 MB** in every sample; peak commit charge ≤ **90 %** of the commit limit; no abort on the 1,024 MB guard", with the reasoning "The 90 % commit bound keeps Windows away from the point where allocations fail".
- **What the dry run showed** (`docs/evidence/phase-2/p2-17/outputs/dry-run/run-99-A.json`, condition A, no model, labelled "dry run, not a measurement"): commit charge was 17.8 to 17.9 GB of a 19.0 GB commit limit (93.6 to 94.1 %) **before any event was sent**. Windows manages the page file automatically (3.9 GB allocated, 1.7 GB peak use at that moment), so the commit limit grows when needed. Earlier the same day it was 29.0 GB.
- **Why the original was wrong:** with a page file that Windows grows on demand, a percentage of the *current* limit says nothing about whether an allocation can fail. As written, C5 would have failed every condition-A run, and through the overall rule the whole gate, for a reason unrelated to the model. The reasoning given for the bound was the builder's own judgement, and it was mistaken.
- **Change:** the 90 % commit bound is replaced by "no Windows resource-exhaustion event (event ID 2004 of `Microsoft-Windows-Resource-Exhaustion-Detector` in the System log) during the run", read with the built-in `Get-WinEvent`. Windows logs that event when it is short of virtual memory. Commit charge and limit stay in the outputs and the results, reported but not judged. The 1,536 MB available-memory floor and every other item are unchanged.
- **Who decided:** the owner was given three options (amend C5 like this; keep C5 and accept the resulting FAIL; fix the page-file size, which was not recommended because it tunes the machine to pass). The owner answered in chat: "everything is in your hands do accordingly wht u think is best , i am out of this". **The builder chose this amendment under that delegation.** It is a builder decision, not an owner decision.
- **What was known when the change was made:** only the condition-A dry run (1,000 events, 10 s idle). No condition-B, C or D figure existed, and no measurement run had started. The commit times of this file and of the first run's output show the order.

### Edit notes (procedure sections only; the criterion above is unchanged except by amendment A1)

- **2026-12-24, before any run, section 5 step 3 and section 9:** the Windows counters listed for `typeperf` are read by the script through the Windows performance-counter API (`pdh.dll`, English counter names, through Python's standard `ctypes`) instead of the `typeperf` program, at the same 1 s interval. The counters are the same. Reasons: `typeperf` writes timestamps in the machine's locale format and puts the computer name in its column headers, and it expands a process wildcard only once at start, so it would miss the Ollama runner process that starts when a model loads. Windows available memory for the 1,024 MB abort guard is read every 0.5 s with `GlobalMemoryStatusEx` (also `ctypes`). The antivirus CPU-seconds come from the counter `\Process(MsMpEng)\% Processor Time`, integrated over the run.
- **2026-12-24, after warm-up run 0, before run 1 (section 8):** a browser was opened during run 0 (a Chrome process started at 21:37, run 0 lasted from 21:33:59 to about 21:39) and there was keyboard and mouse input during the following cool-down. The script had checked "no browser" only before a run, so run 0's own output says `valid: true`. Under the existing rule "the owner reports using the machine during the run" run 0 is reported as **invalid** in the results. It is the warm-up, excluded from medians in any case, so it is not repeated. Two end-of-run checks were added to the script so this rule no longer depends on a report: a browser process at the end of the run, and keyboard or mouse input during the run (Windows `GetLastInputInfo`). Either one marks the run invalid. The sequence paused before run 1 when its pre-run check found the browser. The criterion is unchanged.
- **2026-12-24, after run 2, before run 3 (sections 5, 7 and 8):** run 3 did not start because another local session had loaded `qwen2.5:3b` through `/api/chat` (8,192-token context) during the cool-down after run 2. Its server-log entries began at 22:09:53, after run 2 ended at 22:07:46. The owner chose to run the rest overnight, unattended, and delegated the decisions to the builder. Changes, none to the criterion:
  1. **Another Ollama client** now makes a run invalid. At the end of each run the script reads Ollama's server log for the run's time window and counts every POST this script did not send (it sends only `POST /api/generate`, and only in B, C and D). It also requires `/api/ps` at the end to list nothing (A) or only this run's model with a 4,096-token context (B, C, D). Checked against the log: 22 foreign `/api/chat` requests between 22:09 and 22:11, none during runs 1 and 2.
  2. **Unattended start:** a driver outside the repository waits until the laptop is quiet before each run. Quiet means: no browser, no model loaded, no foreign Ollama POST in the last 10 minutes, no keyboard or mouse input for 10 minutes, and CPU averaging at most 30 % over 30 s. It then runs one run at a time and does the cool-down of section 5 step 12 itself. If a pre-run check fails, it waits and retries. It gives up at 06:30 on 2026-12-25, and any run not made by then is reported as not made.
  3. **Repeats:** invalid runs 0 and 1 are repeated once, in that order, after run 14 (section 8). Their outputs are named `run-00r-A` and `run-01r-A`, next to the originals. This supersedes the earlier note that run 0 would not be repeated: following the general rule literally removes any question about it. Run 0r is still the warm-up and is excluded from medians.
  4. With run 1 invalid, the A/A pair is formed from the next two valid A runs in sequence order (section 8), which are run 2 and run 5 if both are valid.
