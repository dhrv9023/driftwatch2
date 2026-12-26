# DriftWatch: Baseline Report (Phase 0)

- **Date:** 2026-12-14 (local time +05:30)
- **Status:** Baseline v1.0, approved by the project owner on 2026-12-18. Each section is a dated record; where a later section supersedes an earlier row it says so, and the earlier text is not rewritten.
- **Machine:** office laptop (see docs/DEVELOPMENT_ENVIRONMENT.md)
- **Mode:** read-only audit; nothing was created, edited, installed, pulled or committed during the audit. Phase 0 documentation was written afterwards (section 6).
- **Redaction:** the user profile path appears as `%USERPROFILE%`; the cloud-storage folder name and any email address are omitted.

## 1. Repository

*File names in sections 1 to 8.1 are as they were when recorded. `claude.md` and `docs/roadmap.md` were renamed to `CLAUDE.md` and `docs/ROADMAP.md` on 2026-12-18 (ADR-0012; section 8.4). Recorded command text and output were not edited.*

| Check | Command | Result |
|---|---|---|
| Git repository? | `git status` / `git rev-parse --show-toplevel` | `fatal: not a git repository (or any of the parent directories): .git` |
| Files at audit time | `find . -type f` and `Get-ChildItem -Recurse -File` | `claude.md`, `docs/roadmap.md` (only) |
| Source, manifests, tests, deployment files | directory listing | none |
| Secret-like files | `Get-ChildItem -Recurse -Force -Include .env*,*.pem,*.key` | none |
| `docs/ADR/` | `ls docs/ADR` | did not exist (created in Phase 0) |
| Line endings | byte count of CR and LF | `claude.md`: CR=19, LF=19 (CRLF); `docs/roadmap.md`: CR=0, LF=1128 (LF) |
| Sizes | `wc -l -c` | `claude.md` 19 lines / 1,121 bytes; `docs/roadmap.md` 1,128 lines / 51,172 bytes |

**SHA-256 at audit time (before any Phase 0 document was written):**

```
83FE02F811651A2968B922678E0437E22CA281D01FF851918AC8234778FD6962  claude.md
C1587CF437D7306282E83CA780A200FC40C22B1379D064AA688351F17963FBB9  roadmap.md
```

Branches, commits, uncommitted and untracked changes: **not applicable** (no repository).

## 2. Tests and builds

| Item | Result |
|---|---|
| Test command | none exists |
| Build command | none exists |
| Existing tests run | **NOT RUN: nothing to run** |
| Coverage, lint, type checks | **NOT RUN: no code, no configuration** |

No result in this report is a test result. Nothing is reported as passed.

## 3. Environment (office laptop)

| Probe | Command | Result |
|---|---|---|
| OS | `Get-CimInstance Win32_OperatingSystem` | Windows 11 Business, 10.0.26200, 64-bit |
| CPU | `Get-CimInstance Win32_Processor` | Intel i5-6440HQ, 4 cores / 4 logical |
| RAM | `Win32_OperatingSystem` | 7.9 GB total, 0.8 GB free at probe time |
| Disk | `Win32_LogicalDisk` | C: 149 GB (50 GB free); D: 82 GB (82 GB free) |
| GPU | `Win32_VideoController` | Intel HD 530, AdapterRAM about 1 GB; `nvidia-smi` not found |
| Hypervisor / virtualization | `Win32_ComputerSystem`, `Win32_Processor` | `HypervisorPresent=False`; `VirtualizationFirmwareEnabled=True` |
| Long paths | registry `LongPathsEnabled` | 1 |
| Git | `git --version` | `git version 2.56.1.windows.2`; `user.name` unset, `user.email` unset, `core.autocrlf` unset |
| Python | `python --version`, `python3 --version` | both: `Python was not found; run without arguments to install from the Microsoft Store, or disable this shortcut from Settings > Apps > Advanced app settings > App execution aliases.` The WindowsApps entries are the Store stub. `py` not found |
| pip, uv, poetry | `Get-Command` | not found |
| Node, npm, pnpm, yarn | `Get-Command` | not found |
| Docker, docker-compose | `Get-Command`; `C:\Program Files\Docker` | not found; directory absent |
| WSL | `wsl --status`, `wsl -l -v` | `The Windows Subsystem for Linux is not installed. You can install by running 'wsl.exe --install'.` |
| PostgreSQL tools | `psql`, `pg_isready`, `pg_dump`; `C:\Program Files\PostgreSQL` | not found; directory absent |
| Redis | `redis-server`, `redis-cli` | not found |
| Ollama | `Get-Command ollama`; install and `~\.ollama` directories; `Invoke-WebRequest http://127.0.0.1:11434/api/tags` | not found; directories absent; `Unable to connect to the remote server`; installed models: none |
| Listening ports | `Get-NetTCPConnection -State Listen` filtered to 11434, 6379, 5432, 9090, 3000, 8000, 4317, 4318, 16686 | none |
| `make`, `gh` | `Get-Command` | not found |
| winget | `Get-Command winget` | present |
| Cloud sync | environment variables; project path check | a cloud-sync folder is configured on drive D:; the project path is not under it |

### Not verified in this audit

- Windows optional features (WSL, Virtual Machine Platform): not queried (may need elevation).
- Whether administrator rights are available.
- Company policy on installing Python, Docker or Ollama.
- Everything about the home laptop (RTX 2050 with 4 GB VRAM, 16 GB RAM, 512 GB SSD are the owner's statement).
- Ollama behaviour on the Intel iGPU.

## 4. Classification of existing material

| Item | Class | Evidence |
|---|---|---|
| `claude.md` (now `CLAUDE.md`) | Preserve | Project rules; content unchanged |
| `docs/roadmap.md` (now `docs/ROADMAP.md`) | Preserve | Planning baseline; content unchanged by Phase 0 |
| Source code | none exists | listing |
| Rename to `CLAUDE.md` / `ROADMAP.md` | Repair, **done 2026-12-18** (ADR-0012; section 8.4) | case mismatch |

## 5. Findings that drove the amendments

Verified against `docs/roadmap.md` (line numbers from the file as it exists):

| Concern | Finding | Evidence lines |
|---|---|---|
| a. No live detectors | confirmed | 107, 484, 509, 674, 958-959 |
| b. Time-to-first-alert before alerts exist | confirmed | 708, Phase 9 header at 808, §7 table |
| c. ML scenarios need Phase 8 | confirmed | 691, 692, 694, §7 table |
| d. No Redis persistence or trim safety | confirmed | 343, 364-367; no occurrence of AOF/RDB/MAXLEN/MINID |
| e. No A/A, repeats or uncertainty in the gate | confirmed | 563, 611-618, 656 |
| f. No judge minimum accuracy | confirmed | 555, 611 |

Resolutions: ADR-0001 to ADR-0006 (docs/ADR/).

## 6. Phase 0 outputs created after the audit

Documentation only, under `docs/`: PROJECT_STATUS.md, PRODUCT_REQUIREMENTS.md, ARCHITECTURE.md, PHASE_GATES.md, DEVELOPMENT_ENVIRONMENT.md, RISK_REGISTER.md, BASELINE_REPORT.md, and `docs/ADR/` (README plus ADR-0001 to ADR-0014, as first written on 2026-12-14). Added on 2026-12-18: ADR-0015, ADR-0016, `docs/evidence/phase-0/completion-report.md`, and the two repository-hygiene files `.gitattributes` and `.gitignore` (ADR-0012).

## 7. Post-writing verification (run on 2026-12-14 after all documents were written; counts are as of that day)

Command: `sha256sum claude.md docs/roadmap.md` (output upper-cased for comparison; file names omitted here because the case conversion mangled them)

```
83FE02F811651A2968B922678E0437E22CA281D01FF851918AC8234778FD6962   (claude.md)
C1587CF437D7306282E83CA780A200FC40C22B1379D064AA688351F17963FBB9   (docs/roadmap.md)
```

Both match the audit-time hashes in section 1: **the two pre-existing files are byte-identical.**

Command: `find . -type f | sort` shows 24 files: the two original files plus 22 new Markdown files under `docs/` (7 top-level documents, `docs/ADR/README.md` and 14 ADRs). No source, schema, configuration or manifest file exists. No `.git` directory exists.

Command: set comparison of feature IDs between PRODUCT_REQUIREMENTS.md (catalogue) and PHASE_GATES.md section 4 (mapping): **49 IDs in each, each appearing once, sets identical.**

This verifies consistency of the feature-to-phase table only. Whether each primary-phase assignment is the right one is a judgement for the owner to review.

## 8. Addendum after the independent audit and remediation (2026-12-14; sub-sections 8.1 to 8.4 are dated 2026-12-18)

Sections 1-7 above are the record as written at the time and are not rewritten. This addendum records what changed afterwards.

| Item | Command | Result |
|---|---|---|
| Shell versions (closes audit defect D14) | `$PSVersionTable.PSVersion`; `bash --version` | Windows PowerShell 5.1.26100.10248; GNU bash 5.3.20(1), x86_64-pc-cygwin |
| Original files still unchanged | `Get-FileHash claude.md, docs\roadmap.md` (SHA-256) | `83FE02F8...6962` and `C1587CF4...FBB9`, equal to section 1 |
| Feature IDs after remediation | regex set comparison of PRODUCT_REQUIREMENTS.md and PHASE_GATES.md section 4 | **52 IDs in each (was 49), no difference.** F-45, F-46 and F-47 were added; F-48 and F-49 are unused |
| Gate IDs | regex over PHASE_GATES.md tables | 149 gate rows, no duplicate IDs (as of 2026-12-14; 152 on 2026-12-18, completion report section 14.5) |
| File count | `(Get-ChildItem -Recurse -File).Count` (hidden files excluded) | 25 files as of 2026-12-14: 24 as in section 7 plus `docs/evidence/phase-0/completion-report.md`; all `.md`. On 2026-12-18 the repository has 29 files: 27 `.md` plus `.gitattributes` and `.gitignore` (completion report section 14.5) |
| Repository (new since section 1) | `git log`, `git status --short` | As of 2026-12-14 a repository exists: branch `main`, one commit `50eae5e` "docs: Phase 0 baseline before remediation" (2026-12-14 15:46 +05:30), made by the owner, not by Claude. Section 1 ("not a git repository") was true at audit time. The remediation edits were uncommitted then; the owner committed them as `ca6046a` on 2026-12-18 (section 8.4) |

Memory figures vary between probes (free RAM was 0.8 GB at audit time and 1.2 GB at re-check); total RAM (7.9 GB) was identical. Sizes reported as "GB" in this report are binary (GiB).

### 8.1 Office-laptop re-probe (2026-12-18, read-only, nothing installed or pulled)

Machine: `office` (office laptop). The home laptop was not reachable, so every home item stays UNVERIFIED. Commands are the set in DEVELOPMENT_ENVIRONMENT.md section 5 plus the checks named below.

| Item | Command | Real result | Status |
|---|---|---|---|
| OS | `Win32_OperatingSystem` | Windows 11 Business 10.0.26200, 64-bit | PASS |
| CPU | `Win32_Processor` | i5-6440HQ, 4 cores, 4 threads | PASS (weak) |
| RAM | `Win32_OperatingSystem` | 7.9 GB total, 0.8 GB free | BLOCKED for stack plus model |
| Disk | `Win32_LogicalDisk` | C: 160,231,845,888 B (149 GiB), 56,554,586,112 B free (52.7 GiB); D: 88,577,404,928 B, 87,926,472,704 B free | PASS for stack, tight for models |
| GPU | `Win32_VideoController`; `nvidia-smi` | Intel HD Graphics 530, AdapterRAM 1073741824; `nvidia-smi` not recognised | BLOCKED (no NVIDIA, no CUDA) |
| Git | `git --version`; `git config --global` | 2.56.1.windows.2; `user.name`, `user.email`, `core.autocrlf` unset | PASS; identity unset |
| Python (B-3) | `python --version` | "Python was not found; run without arguments to install from the Microsoft Store"; `uv` absent | BLOCKED |
| Virtualization (B-4) | `Win32_ComputerSystem.HypervisorPresent`; `VirtualizationFirmwareEnabled` | False; True | BLOCKED (hypervisor off) |
| WSL (B-4) | `wsl --status` | "The Windows Subsystem for Linux is not installed" | BLOCKED |
| Docker (B-4) | `docker --version` | not recognised | BLOCKED |
| Ollama (B-5) | `ollama --version`; listening ports | not recognised; nothing on 11434 | BLOCKED |
| Node (B-6) | `Get-Command node, npm` | both absent | BLOCKED (needed only from Phase 10A) |
| Redis, PostgreSQL | `Get-Command redis-cli, psql`; ports 5432, 6379 | absent; not listening | BLOCKED |
| Long paths | registry `LongPathsEnabled` | 1 | PASS |
| B-2 home laptop | not run | not reachable from this machine | UNVERIFIED |

Not run: `docker compose version`, `ollama list` (executables absent); Docker Desktop licence and Docker-to-host-Ollama networking (need software that is not installed).

Conclusion: the planned stack plus a local model cannot run on this machine (about 0.8 GB free RAM, no NVIDIA GPU, no virtualization layer). Whether the home laptop can is not established; the stated 16 GB RAM and 4 GB VRAM make a small quantised model plus Compose tight but plausible, which is an estimate from stated figures, not a measurement.

### 8.2 Home-laptop probe (2026-12-18, read-only, nothing installed or pulled)

> 2026-12-19: the laptop was reset; current state is in docs/evidence/phase-1/environment.md; the figures in this section are historical.

Machine: `home` (home laptop). Commands are the set in DEVELOPMENT_ENVIRONMENT.md section 5 plus the checks named below. The probing shell was elevated (`IsInRole(Administrator)` = True). Browser, editor and chat apps were running during every probe, so memory figures are "typical working state", not an idle machine. Sizes marked GiB are binary. Nothing was written to the repository except this section and the home rows of DEVELOPMENT_ENVIRONMENT.md. The Docker daemon was **not** started by this audit. **Superseded in part by section 8.3:** the Docker daemon, Docker-to-host-Ollama and B-2 rows below record the state before Docker was started, and section 8.3 measured them; the disk figure (C: 28.3 GiB free) was superseded by section 8.3 (C: 25.6 GiB, 2026-12-18). The rows below are left as recorded.

| Item | Command | Real result | Status |
|---|---|---|---|
| OS | `Win32_OperatingSystem` | Windows 11 Home Single Language 10.0.26300, 64-bit | PASS |
| CPU | `Win32_Processor` | AMD Ryzen 5 8645HS, 6 cores, 12 threads; `VirtualizationFirmwareEnabled` True | PASS |
| RAM total / free | `Win32_OperatingSystem` | 15.2 GB total (15,973,788 KB); free 3.2 GB (3,361,576 KB) at first probe, 3.35 GB later, 3.41 GB after the model test | PASS (total matches the stated 16 GB); free is tight, see conclusion |
| Disk | `Win32_LogicalDisk` | C: 327,790,456,832 B (305.3 GiB), 30,427,082,752 B free (28.3 GiB); E: 182,031,396,864 B (169.5 GiB), 14,009,905,152 B free (13.0 GiB); Z: 1 GB, not relevant. Total free on C: and E: about 41 GiB | PASS for authoring; **tight** for images plus models (R-18). The stated "512 GB SSD" is consistent with C: + E:, not separately checked |
| GPU (NVIDIA) | `Win32_VideoController`; `nvidia-smi` | GeForce RTX 2050, driver 621.24, CUDA UMD 13.5; `memory.total` 4096 MiB, 8 MiB used, 3955 MiB free at idle (`AdapterRAM` 4293918720 is the 32-bit-clipped WMI value; `nvidia-smi` is the real figure) | PASS |
| GPU (integrated) | `Win32_VideoController` | AMD Radeon Graphics (Radeon 760M), `AdapterRAM` 536870912 | PASS (not used for models) |
| Git | `git --version`; `git config --global` | 2.56.1.windows.1; `user.name` set, `user.email` set (values not printed); `core.autocrlf` unset globally (the repository itself has `core.autocrlf=true`) | PASS |
| Python (B-3) | `python --version`; `Get-Command py, uv, pip` | Python 3.12.10; `py.exe` and `pip.exe` present; `uv` not found | PASS for Python; `uv` absent (lock tool is a Phase 1 decision) |
| Node / npm | `node --version`; `npm --version` | v24.21.0; 11.19.0 | PASS (needed only from Phase 10A) |
| psql, redis-cli, gh | `Get-Command` | all three not found | UNVERIFIED as a need: PostgreSQL and Redis are meant to run in containers (ADR-0008), `gh` is optional |
| winget | `Get-Command winget` | present | PASS |
| Long paths | registry `LongPathsEnabled` | 1 | PASS |
| Hypervisor | `Win32_ComputerSystem.HypervisorPresent` | True | PASS |
| Windows features | `Get-WindowsOptionalFeature` | `VirtualMachinePlatform` Enabled; `Microsoft-Windows-Subsystem-Linux` Enabled | PASS |
| WSL (B-4) | `wsl --status`; `wsl -l -v` | Default distribution Ubuntu, default version 2. Distros: `Ubuntu` Stopped, v2; `docker-desktop` Stopped, v2. `~\.wslconfig` contains only `autoMemoryReclaim=dropCache` (no memory or swap cap). `ext4.vhdx` for Ubuntu is 4.6 GB on C: | PASS (installed, v2); no memory cap is set |
| Docker CLI and Compose (B-4) | `docker --version`; `docker compose version` | Docker version 29.10.1, build c48360f; Docker Compose version v5.8.1; Docker Desktop is installed (`C:\Program Files\Docker\Docker\Docker Desktop.exe` exists), context `desktop-linux` | PASS |
| Docker daemon (B-4) | `docker info`; `Get-Service com.docker.service`; `Get-Process` | `docker info` Server section: "failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine ... The system cannot find the file specified". Service `com.docker.service` Stopped (Manual). No docker, vmmem or vmwp process | UNVERIFIED: installed but not running. Not started here, so `docker ps`, `docker images`, Compose and container memory were not measured (superseded by section 8.3: the daemon was started and measured) |
| Docker Desktop licence | not checkable by command | no output to cite | UNVERIFIED |
| Ollama install (B-5) | `ollama --version` | ollama version is 0.40.19 | PASS |
| Ollama server | `Get-NetTCPConnection -LocalPort 11434`; `Get-CimInstance Win32_Process` | Listening on `127.0.0.1:11434` only, owned by `ollama.exe serve`, started 08:30:24 by `ollama app.exe --hide --fast-startup` (autostart, not by this audit). No `OLLAMA_*` environment variable is set. My first `ollama list` ran before the server was up ("could not connect to a running Ollama instance", then hung past 120 s); re-run after startup succeeded | PASS |
| Ollama models | `ollama list`; `GET /api/tags` | One model: `qwen2.5:3b`, ID `357c53fb659c`, 1.9 GB (1,929,912,432 B), 3.1B parameters, Q4_K_M, context length 32768, capabilities completion and tools. `~\.ollama\models` totals 1.80 GB. No embedding model installed | PASS |
| Model load test | `POST /api/generate` (`num_predict` 8), then `ollama ps`, `nvidia-smi`, `Win32_OperatingSystem` | `ollama ps`: 2.2 GB, 100% GPU, context 4096. VRAM used 8 MiB to 2154 MiB (+2146 MiB, 1809 MiB free). Free RAM 3.25 GB to 2.71 GB (about 0.5 GB, noisy). Load time 3.22 s. Unloaded with `keep_alive 0`; VRAM back to 8 MiB, free RAM 3.41 GB. Only 2 tokens were generated, so no tokens-per-second figure is claimed | PASS for "one 3B Q4 model fits in 4 GB VRAM"; speed UNVERIFIED |
| Docker to host Ollama (R-06) | not run | Cannot be tested without a running daemon and a container image. Observed facts: Ollama binds `127.0.0.1` only, `OLLAMA_HOST` unset; Windows Firewall enabled on Domain, Private and Public; rules named "Docker Desktop Backend" (inbound allow, two) exist; no Ollama rule | UNVERIFIED (superseded by section 8.3, row 2: HTTP 200 from a container) |
| Listening ports | `Get-NetTCPConnection -State Listen` filtered to 11434, 6379, 5432, 9090, 3000, 8000, 4317, 4318, 16686 | only 11434 | PASS (no port conflicts for the planned stack) |
| Tests, builds | none exist in the repository | NOT RUN: nothing to run | not applicable |
| B-2 home laptop | this section | software state is now recorded | closed for software state; the Docker daemon, Docker-to-Ollama and licence items remained UNVERIFIED at this point (the first two were closed by section 8.3; licence applicability remains the owner's decision) |

#### Conclusion: can the planned stack plus one local model run here together? (as of section 8.2; superseded by the measurements and the conclusion of section 8.3)

**Model side: verified.** `qwen2.5:3b` (Q4_K_M) runs fully on the RTX 2050 using 2,146 MiB of the 4,096 MiB VRAM and about 0.5 GB of system RAM. A second small model (for example an embedding model) would probably fit in the remaining 1.8 GiB of VRAM; that is an estimate, nothing was loaded to test it.

**Stack side: not measured.** The Docker daemon is not running and this audit did not start it, so no container's memory was observed, and the docs contain no per-service budget. Any figure for the stack would be a guess.

**Numbers behind the judgement:**
- 15.2 GB RAM total, 3.2 to 3.4 GB free with a browser, editor and chat app open. About 12 GB is already in use before Docker starts.
- The model costs about 0.5 GB of RAM, leaving about 2.7 GB for Docker Desktop's WSL2 VM and every container. WSL has no memory cap, so by default it may take up to half of RAM (the documented default, not measured here) and compete with the host.
- Disk is the harder limit: 28.3 GiB free on C: at this probe (25.6 GiB at the later probe of section 8.3), 13.0 GiB on E:. The WSL and Docker virtual disks and `~\.ollama` are on C:. Each additional model costs a few GB, and the images for Redis, PostgreSQL with pgvector, Prometheus, Grafana, a trace backend and an OTel Collector are unmeasured.

**Verdict:** the minimal Phase 2 set (Redis, PostgreSQL, API, worker) plus the 3B model is **plausible** if the browser and editor are closed first, but **UNVERIFIED** until Docker is started and measured. The full v1 stack plus a model is **not shown to fit**, and with 2.7 GB of headroom it should not be assumed to.

**What would have to shrink if measurement confirms it:**
1. Run Compose by profile: core services always; the trace backend, Grafana, Prometheus and the web frontend only when needed (ADR-0008).
2. Set a WSL memory cap in `~\.wslconfig` (a value chosen from measurement in Phase 2).
3. Keep the live model at 3B-class Q4 or smaller. A model whose weights exceed the 1.8 GiB of spare VRAM would spill to CPU and system RAM, which is the scarcest resource here.
4. Free space on C: or move the Docker and WSL virtual disks and `~\.ollama` (via `OLLAMA_MODELS`) to E: before any further pull, and keep one model installed at a time.

Not done: `docker ps`, `docker images`, any container run, `docker compose` anything, Docker-to-host-Ollama connectivity, Docker Desktop licence check, tokens-per-second measurement.

### 8.3 Home-laptop Docker measurements (2026-12-18, authorised pulls only)

Machine: `home` (home laptop). Authorised for this step: pull `redis`, `pgvector/pgvector` and one small image for the network test; run and remove throwaway containers; edit docs only. No Compose file, source file, `.wslconfig` or Docker setting was changed. Docker Desktop was **started by this audit** (it was stopped at the start of section 8.2); the daemon came up within 5 s.

**Baseline contaminant, not mine:** when the daemon started, five containers named `supabase_*_<project>` (images `public.ecr.aws/supabase/...`, restart policy `unless-stopped`) restarted by themselves. They belong to another project, were left running, and are included in every VM and host figure below. Their `docker stats` total is about 250 MiB (db 94, kong 112, inbucket 21, auth 11, rest 11). Free-RAM figures are therefore lower than a clean Docker start would give.

**Images pulled** (pinned by tag; digests from `docker pull`):

| Image | Size (`docker images`) | Digest |
|---|---|---|
| `redis:8.12.2` | 259 MB | `sha256:e490f9a6ba3361161b216cfd6f2fc4126c6e41d63b4c3611fb36dd3f14757030` |
| `pgvector/pgvector:0.8.7-pg17` | 653 MB | `sha256:b513c48566e4777cd3370451400000c78eda6a08131d68f4c31d4a76f27bd8fd` |
| `curlimages/curl:8.24.0` | 36 MB | `sha256:7e4453d5b75226300a567e6b7b865d8c0da503d1550bbf5cd57849d69c8d9d4c` |

Tags were chosen from the Docker Hub tag list (metadata read only); they are the newest matching releases at the time, not a stability judgement. PostgreSQL 17 was chosen to match the major version of the existing Supabase image; ADR-0009 owns the real choice.

| # | Item | Command | Real result | Status |
|---|---|---|---|---|
| 1 | Daemon | `docker version` | Client 29.10.1; Server Docker Desktop 4.101.0, Engine 29.10.1, API 1.57, containerd v2.4.2, runc 1.5.3, linux/amd64 | PASS |
| 1 | Backend, resources | `docker info` | Docker Desktop on WSL2 (kernel 6.6.87.2-microsoft-standard-WSL2), storage driver overlayfs, cgroup v2, Docker Root Dir `/var/lib/docker` inside the VM, **12 CPUs, Total Memory 7.376 GiB** (no `.wslconfig` cap, so the default half of 15.2 GB applies) | PASS |
| 1 | Virtual disk locations | `Get-ChildItem -Filter *.vhdx` | `E:\DockerDesktopData\disk\docker_data.vhdx` 5.51 GB (the Docker images, containers, volumes); `E:\DockerDesktopData\main\ext4.vhdx` 0.09 GB; `%USERPROFILE%\AppData\Local\wsl\{cf1acf12-...}\ext4.vhdx` 4.56 GB (the Ubuntu distro). Docker data is on **E:**, Ubuntu is on **C:** | PASS |
| 2 | Docker to host Ollama | `docker run --rm curlimages/curl:8.24.0 -sS -m 10 -w "HTTP %{http_code}" http://host.docker.internal:11434/api/tags` with Ollama bound to `127.0.0.1` only (`Get-NetTCPConnection`) | **HTTP 200**, body listed `qwen2.5:3b` (digest `357c53fb...`). Exit 0. No `OLLAMA_HOST` change, no firewall rule was added | PASS |
| 2 | Control: bridge gateway | same, URL `http://172.17.0.1:11434/api/tags` | `curl: (7) Failed to connect to 172.17.0.1:11434 after 0 ms: Could not connect to server`, HTTP 000. Expected: loopback-only Ollama is not reachable on the bridge address. Not the supported path | PASS (control) |
| 3 | Redis + PostgreSQL idle | `docker run -d` both; `redis-cli ping`; `pg_isready`; 120 s idle; `docker stats --no-stream` | `PONG`; `/var/run/postgresql:5432 - accepting connections`. Memory: `dw-pg` 33.1 MiB, `dw-redis` 6.0 MiB (about 39 MiB for the two) | PASS |
| 4 | Disk | `docker system df`; `docker images` | Images 11 total, 2.998 GB (the three pulls add about 948 MB); containers 1.2 MB; one volume 70.7 MB (Supabase). After cleanup: containers 5 (Supabase only), volumes 1 | PASS |
| 5 | Licence | `docker desktop auth status` (account name and email not recorded here) | Signed in; Plan: `personal`; Organizations: none; Business Enforced: false. `settings-store.json` has `LicenseTermsVersion` 2 (terms accepted). The CLI shows a plan, not whether this usage qualifies for it | UNVERIFIED: whether personal-plan terms cover this use is the owner's decision |

#### Memory, three states, same two containers (`dw-redis`, `dw-pg`) running 2 minutes idle

State (a): browser, editor, chat open. State (b): Chrome fully quit (26 processes before, 0 after); Edge background (5 `msedge`, 12 WebView2 processes) and the editor still open, because closing the editor would end this session. (b) is therefore "browser closed, editor open", not the fully closed state requested. A first (b) attempt was discarded because Chrome was still running. Host free RAM is `Win32_OperatingSystem.FreePhysicalMemory`; VM is `vmmemWSL` working set (private bytes in brackets); total RAM 15.23 GB.

| State | Host free RAM | vmmemWSL working set | Containers (mine) | VRAM used |
|---|---|---|---|---|
| (a) apps open, no model | 1.99 GB | 2,148 MB (3,440) | pg 33 MiB, redis 6 MiB | 8 MiB |
| (a) `qwen2.5:3b` loaded | 0.89 GB | 2,161 MB (3,478) | unchanged | 2,154 MiB |
| (a) model unloaded | 1.62 GB | 2,170 MB (3,484) | unchanged | 8 MiB |
| (b) browser closed, no model | 3.30 GB | 3,315 MB (4,875) | pg 33.5 MiB, redis 6.2 MiB (08:55 sample) | 8 MiB |
| (b) `qwen2.5:3b` loaded | 1.90 GB | 3,305 MB (4,783) | not captured (my output filter dropped the stats block) | 2,154 MiB |
| (b) model unloaded | 2.58 GB | 3,334 MB (4,810) | not captured | 8 MiB |

Reading the numbers:
- The two containers cost about 39 MiB. The cost of Docker here is the **VM** (2.1 to 3.3 GB working set; one discarded sample showed 3.7 GB), not the containers. The VM is also carrying the Supabase containers, the Ubuntu distro and the page cache.
- The VM working set rose from about 2.1 GB (a) to about 3.3 GB (b) with the same containers; it grows with cache and is only reclaimed lazily (`autoMemoryReclaim=dropCache`). A peak of 3.7 GB was seen in a discarded sample. These are single samples, not a time series.
- Loading the 3B model took 1.1 GB (a) and 1.4 GB (b) of host free RAM, larger than the 0.5 GB seen in section 8.2. Free RAM moved for other reasons during these minutes, so treat 0.5 to 1.4 GB as the observed range.
- The model itself uses 2,146 MiB of VRAM (the load delta; 2,154 MiB in total with the 8 MiB idle) and 100% GPU; VRAM is not the constraint for a 3B model.

#### Conclusion for ADR-0011

**Core profile (Redis, PostgreSQL+pgvector, API, worker, plus the 3B model): fits, with thin margins.** Measured, with Redis and PostgreSQL running and the model loaded, host free RAM was **1.90 GB** with the browser closed and **0.89 GB** with the apps open. The API and worker are not built, so their cost is **not measured**. As an estimate only, a Python API and a worker are likely to add a few hundred MB between them, which the 1.9 GB state absorbs and the 0.9 GB state may not. The Supabase stack's roughly 250 MiB is already in these figures, so stopping it would give back that much.

**Full stack: not shown to fit.** Prometheus, Grafana, the trace backend, the OTel Collector, the sample app, the detector runner and the frontend are not built or pulled, so no number exists; this report does not invent a budget for them. What is measured is that the headroom with the model loaded is under 2 GB even with the browser closed, and that each added service draws on the same VM, which already holds 3.3 GB.

**What has to shrink for the full stack (proposals, none applied):**
1. Compose profiles (ADR-0008): the core services always; observability and frontend services only on demand.
2. A WSL memory cap. Proposed, **untested**: in `%USERPROFILE%\.wslconfig`, add `[wsl2]` and `memory=4GB`, keeping `autoMemoryReclaim=dropCache`. Basis: the VM peaked at 3.7 GB working set in one sample that was later discarded (the kept samples are 2.1 and 3.3 GB), and the default cap is 7.4 GiB, which lets it compete with the host. Re-measure after applying; the owner decides.
3. Stop other projects' containers (the `supabase_*_<project>` set) while working on DriftWatch, and close the browser during live-model runs. The browser alone was worth about 1.3 GB of free RAM here (1.99 to 3.30 GB).
4. Keep the model at 3B-class Q4 or smaller and load it only for runs that need it (`keep_alive`); with the model resident, free RAM is the limit, not VRAM.
5. Disk: Docker data is on E: (13.0 GiB free); Ubuntu and `~\.ollama` are on C: (25.6 GiB free at the last probe, 2026-12-18, down from 28.3 in section 8.2). The three pulls added about 948 MB. This is adequate for the core profile, tight once more images and models are added (R-18).

**ADR-0011 input:** the home laptop can host the core profile plus a 3B model today; it cannot yet be said to host the full v1 stack. Re-measure at the end of Phase 2 (core services built) and Phase 4 (observability added) before relying on the full set.

Not done: any measurement of API, worker, Prometheus, Grafana, trace backend or OTel Collector (not built); a state (b) with the editor closed; a time series longer than 2 minutes; tokens-per-second.

#### Cleanup commands run

```
docker run --rm ... curlimages/curl:8.24.0 ...        (both network tests, auto-removed)
docker rm -f -v dw-redis dw-pg
docker ps -a --format "{{.Names}}"                    (verified only supabase_* remain)
docker desktop stop                                   (Docker Desktop was started by this audit; WSL distros back to Stopped)
```

Left in place on purpose: the three pulled images (about 948 MB, needed by Phase 2), the `supabase_*_<project>` containers, volume and images (not mine).

### 8.4 Repository hygiene, ADR-0012 actions (2026-12-18, machine `home`)

Executed on the owner's explicit instruction; nothing was committed or pushed. Names in sections 1 to 8.1 above are as recorded then.

| Step | Command | Real result |
|---|---|---|
| State before | `git status --short`; `git ls-files` | Only the two edited docs were modified. Tracked: `claude.md` and `docs/roadmap.md` (lowercase) |
| Commits | `git log --format="%h %ad %s"` | `ca6046a` "docs: Phase 0 remediation (D1-D21, re-audit fixes N1-N6, office re-probe)" (2026-12-18) and `50eae5e` "docs: Phase 0 baseline before remediation" (2026-12-14) |
| Line endings | `git ls-files --eol claude.md docs/roadmap.md` | index `i/lf`, working tree `w/crlf` for both (`core.autocrlf` is `true` in this repository's effective config) |
| Case-only renames | `git mv claude.md claude.md.tmp`; `git mv claude.md.tmp CLAUDE.md`; `git mv docs/roadmap.md docs/roadmap.md.tmp`; `git mv docs/roadmap.md.tmp docs/ROADMAP.md` | exit 0. `git status --short`: `R  claude.md -> CLAUDE.md` and `R  docs/roadmap.md -> docs/ROADMAP.md`. `git ls-files` lists `CLAUDE.md` and `docs/ROADMAP.md` |
| Content unchanged (disk) | `sha256sum CLAUDE.md docs/ROADMAP.md` | `CLAUDE.md`: `83fe02f8...6962`, **equal** to the section 1 value. `docs/ROADMAP.md`: `979399ee...2e9c`, **not equal** to the section 1 value `C1587CF4...FBB9` |
| Content unchanged (committed) | `git cat-file -p :CLAUDE.md \| sha256sum`; `git cat-file -p :docs/ROADMAP.md \| sha256sum`; the same for `HEAD:claude.md`, `HEAD:docs/roadmap.md` | `5581892c...eec4` and `c1587cf4...fbb9` for both the index and `HEAD`. `c1587cf4...fbb9` **equals** the section 1 value for the roadmap |
| Rename shown as pure rename | `git diff --cached -M --stat` | `claude.md => CLAUDE.md` 0 changes; `docs/{roadmap.md => ROADMAP.md}` 0 changes; 2 files changed, 0 insertions, 0 deletions |
| New files | created `.gitattributes` (`* text=auto`, with two comment lines) and `.gitignore` (secrets, Python, Node, logs, editor and OS entries) | both new files, not committed (on 2026-12-18 `git status --short` shows them as ` A`, intent-to-add, `git add -N`). `git check-ignore -v .env foo.pem` matched `.gitignore` lines 2 and 5. `git status --short` showed no new modification to any tracked file after `.gitattributes` was added |
| Not done | | commit, push, GitHub remote, Git identity |

**Why the roadmap's on-disk hash differs from section 1:** the audit recorded the file as LF on disk (CR=0). The current checkout stores it as CRLF (`w/crlf`) because of `core.autocrlf=true`. The committed content, which is what the repository records, has the section 1 hash. The file was not edited; only its line-ending form on disk differs. `claude.md` was CRLF at the audit and still is, so its on-disk hash is unchanged.

`.gitattributes` and `.gitignore` contents were chosen by Claude and are minimal; they are not specified by ADR-0012 and are for the owner to review.

### 8.5 Re-measurement with the observability profile, gate P4-11 (2026-12-26, machine `home`)

Procedure and criterion: [OBSERVABILITY-MEASUREMENT.md](phase-4/OBSERVABILITY-MEASUREMENT.md), committed before the first run. Command: `uv run --frozen python scripts/measure_p4_11.py`. All 14 runs, three of them invalid and repeated: [results.md](evidence/phase-4/results.md); raw samples: [p4-11](evidence/phase-4/p4-11/).

Real output of the script (valid judged runs; the lowest available memory of the worst run, medians for the rest):

| Condition | Valid runs | VM memory | Windows memory | Events/s | Batch p95 |
|---|---|---|---|---|---|
| A: core profile | 4 | 2,831 MiB | 3,824 MB | 3,533 | 77.0 ms |
| O: A plus Prometheus, Grafana, Collector, Jaeger | 3 | 2,596 MiB | 4,163 MB | 3,437 (0.973 of A) | 80.1 ms (1.041) |
| M: O plus `qwen2.5:1.5b` generating | 3 | 2,576 MiB | 3,501 MB | 3,242 (0.918 of A) | 85.3 ms (1.109) |

Noise of A: 0.029 for throughput, 0.040 for p95. No event was lost, nothing ran out of memory, no alert fired. **Verdict: PASS by a criterion set under delegation; owner review pending, gate not closed.** Note, 2026-12-26: the owner accepted the criterion and closed P4-11.

This answers the open point of section 8.3 for the services that exist now: the core profile, the observability services and a 1.5B model fit together on this laptop, **with an idle desktop, no browser and a load of seconds**. The frontend and the detector runner do not exist yet.
