# DriftWatch: Development Environment

- **Status:** Baseline v1.0 (Phase 0), approved by the project owner on 2026-12-18. The setup steps in section 6 have not been executed by Claude; nothing was installed. Read-only audits and the Docker measurements are recorded in docs/BASELINE_REPORT.md sections 8.1 to 8.3, and the ADR-0012 repository actions in section 8.4.
- **Date:** 2026-12-18 (first written 2026-12-14)
- **Model:** two machines plus hosted CI (ADR-0011, Accepted 2026-12-18; core-profile amendment).
- **Labels:** `VERIFIED` = observed by a command in this repository's audit (docs/BASELINE_REPORT.md). `STATED` = told to us by the owner, not checked. `UNVERIFIED` = not checked.

## 1. Machine roles

| Machine | Role | Runs |
|---|---|---|
| Office laptop | Authoring (code, docs, Git) | Editor, Git. Optional: Python for lint and unit tests, if company policy allows |
| Home laptop | Execution and validation | Compose stack, integration tests, live models, judge validation, benchmarks, load tests |
| GitHub-hosted CI | Automated checks | Lint, type checks, unit, contract, service-container integration, migrations, image builds. Never live inference |

## 2. Office laptop (VERIFIED, audit of 2026-12-14)

| Item | Found | Needed for | Status |
|---|---|---|---|
| OS | Windows 11 Business 10.0.26200, 64-bit | all | OK |
| Shells | Windows PowerShell 5.1 (`$PSVersionTable.PSVersion` = 5.1.26100.10248); GNU bash 5.3.20 (`bash --version`, x86_64-pc-cygwin, Git for Windows). Probed during Phase 0 remediation, recorded in BASELINE_REPORT.md section 8; office re-probe of all tools in section 8.1 | all | OK |
| CPU / RAM | Intel i5-6440HQ, 4 cores / 4 threads; 7.9 GB total, 0.8 GB free at probe | all | Too small for the Compose stack plus a model |
| GPU | Intel HD 530 (about 1 GB reported); no `nvidia-smi` | model runs | No CUDA; not used for models |
| Disk | C: 149 GiB (52.7 GiB free at 2026-12-18 re-probe); D: 82 GiB (82 GiB free) | images, models | Adequate for authoring |
| Long paths | enabled | Phase 1+ | OK |
| Git | 2.56.1.windows.2; `user.name`, `user.email`, `core.autocrlf` unset | Phase 1 | Usable; identity to be set by the owner |
| Python | **not installed** (the `python`/`python3` entries are the Microsoft Store stub; `py` missing) | Phase 1 (optional on this machine) | Optional blocker |
| Node / npm | not installed | Phase 10A | Not needed on this machine until then (and then optional) |
| Docker / Compose, WSL | not installed; hypervisor not active; firmware virtualization enabled | Phase 2+ | **Not required on this machine** (ADR-0011) |
| PostgreSQL tools, Redis, Ollama | not installed; ports 5432, 6379, 11434 not listening; no Ollama models | Phase 2-3 | **Not required on this machine** |
| `make`, `gh` | not installed | optional | Task runner chosen in Phase 1; `gh` optional |
| winget | present | setup | Available |

**Open policy question (UNVERIFIED):** whether company policy allows installing Python on this laptop. If not, the office laptop is edit-and-push only and CI provides feedback.

## 3. Home laptop (audit of 2026-12-18; evidence in BASELINE_REPORT.md section 8.2)

> 2026-12-19: the laptop was reset; current state is in docs/evidence/phase-1/environment.md; the figures in this section are historical.

Status words: `VERIFIED` = observed by a command in section 8.2; `UNVERIFIED` = not checked.

| Item | Found | Needed for | Status |
|---|---|---|---|
| OS / shell | Windows 11 Home Single Language 10.0.26300, 64-bit; Windows PowerShell and bash both used for probes | all | VERIFIED |
| CPU | AMD Ryzen 5 8645HS, 6 cores / 12 threads; virtualization enabled in firmware; hypervisor present | all | VERIFIED |
| GPU | NVIDIA GeForce RTX 2050, 4096 MiB VRAM (3955 MiB free at idle), driver 621.24; AMD Radeon 760M iGPU also present | local models | VERIFIED. One `qwen2.5:3b` Q4_K_M model: 2154 MiB of VRAM in use in total (a load delta of 2146 MiB over the 8 MiB idle), 100% on GPU |
| RAM | 15.2 GB total. With Docker running, Redis + PostgreSQL idle and the Supabase containers: free 1.99 GB (apps open) or 3.30 GB (browser closed, editor open); with the 3B model loaded 0.89 GB or 1.90 GB. The WSL VM held 2.1 to 3.3 GB (3.7 GB appeared once, in a sample that was discarded); the two containers only about 39 MiB | Compose + model | VERIFIED figures (section 8.3); **tight**. API, worker and observability services are not built, so their cost is UNVERIFIED. Compose profiles needed (R-02) |
| Storage | C: 305.3 GiB, 25.6 GiB free (latest probe, 2026-12-18, BASELINE_REPORT.md section 8.3; 28.3 GiB at the earlier probe of section 8.2); E: 169.5 GiB, 13.0 GiB free | images, models | VERIFIED; **free space is the tight resource** (about 38.6 GiB across C: and E: at the latest probe; R-18) |
| Git | 2.56.1.windows.1; `user.name` and `user.email` set; `core.autocrlf` unset globally | Phase 1 | VERIFIED |
| Python | 3.12.10, `py` and `pip` present; `uv` not found | Phase 1 | VERIFIED; lock tool not chosen (Phase 1) |
| Node / npm | v24.21.0 / 11.19.0 | Phase 10A | VERIFIED |
| WSL | installed, default v2; distros `Ubuntu` and `docker-desktop`, both Stopped; `VirtualMachinePlatform` and WSL features Enabled; `.wslconfig` sets no memory cap | Phase 2 | VERIFIED |
| Docker | Docker 29.10.1, Compose v5.8.1, Docker Desktop 4.101.0 on WSL2; daemon started and run in section 8.3 (stopped again afterwards). VM limit 7.376 GiB (no `.wslconfig` cap), 12 CPUs. Docker data: `E:\DockerDesktopData\disk\docker_data.vhdx`; Ubuntu distro on C:. Pulled and kept: `redis:8.12.2`, `pgvector/pgvector:0.8.7-pg17`, `curlimages/curl:8.24.0` (about 948 MB). A Supabase stack (`supabase_*_<project>`, another project) restarts with the daemon | Phase 2 | VERIFIED (section 8.3). Licence: plan `personal`, no organisation; whether that covers this use is UNVERIFIED (owner decision) |
| Ollama | 0.40.19, server on `127.0.0.1:11434` only, `OLLAMA_HOST` unset; one model `qwen2.5:3b` (1.9 GB, Q4_K_M); no embedding model | Phase 3 | VERIFIED |
| Docker to host Ollama | From a container, `http://host.docker.internal:11434/api/tags` returned HTTP 200 with Ollama bound to `127.0.0.1` only; no `OLLAMA_HOST` change and no firewall rule needed. `172.17.0.1` (bridge gateway) fails, so use `host.docker.internal` | Phase 3 (R-06) | VERIFIED on Windows Docker Desktop. Linux CI is not expected to run Ollama and is not covered |
| PostgreSQL tools, Redis CLI, `gh` | `psql`, `redis-cli`, `gh` not found | Phase 2 (optional; services run in containers) | VERIFIED absent |

**Section 5 audit on the home laptop: done (2026-12-18).** Phase 1 verification (clean install) can happen here or in CI.

## 4. Requirements by phase

| Needed from | Item | Machine | Version |
|---|---|---|---|
| Phase 1 | Git with identity, GitHub repository (created by the owner) | office, home | existing 2.56.1 on office; home 2.56.1 (VERIFIED 2026-12-18) |
| Phase 1 | Python and a dependency/lock tool | home (office optional), CI | **TBD (Phase 1), pinned then** |
| Phase 2 | Docker Desktop (WSL2 backend) or an approved alternative, Compose | home | TBD (Phase 2) |
| Phase 2 | PostgreSQL client tools (optional; can run in the container) | home | TBD |
| Phase 3 | Ollama and chosen models, current NVIDIA driver | home | models chosen by measurement (Phase 3) |
| Phase 4 | Prometheus, Grafana images | home (containers) | pinned in Phase 4 |
| Phase 10A | Node and package manager | home, CI | TBD (Phase 10A) |
| Phase 11A | Load-testing tool (Locust or equivalent) | home | TBD (Phase 11A) |

No versions are fixed in Phase 0. Each phase pins what it introduces (CLAUDE.md).

## 5. Read-only audit command set (to run on the home laptop)

These commands only read state. Run them in PowerShell and paste the outputs into this file (do not paste secrets).

```powershell
Get-CimInstance Win32_OperatingSystem | Select Caption,Version,BuildNumber,OSArchitecture
Get-CimInstance Win32_Processor | Select Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_VideoController | Select Name,AdapterRAM,DriverVersion
$o = Get-CimInstance Win32_OperatingSystem; "{0:N1} GB total, {1:N1} GB free" -f ($o.TotalVisibleMemorySize/1MB),($o.FreePhysicalMemory/1MB)
Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | Select DeviceID,Size,FreeSpace
foreach($c in 'git','python','uv','node','npm','docker','psql','redis-cli','ollama','nvidia-smi','wsl','gh'){ "$c : " + [bool](Get-Command $c -ErrorAction SilentlyContinue) }
git --version; python --version; docker --version; docker compose version; ollama --version; ollama list; nvidia-smi
wsl --status
```

Commands for tools that are absent will fail; record the real error text, do not guess.

## 6. Setup steps (NOT EXECUTED; each needs the owner's approval when its phase begins)

### 6.1 Both machines, before Phase 1
1. Owner sets Git identity (`user.name`, `user.email`) on each machine. Claude does not set it.
2. Owner creates the GitHub repository (visibility TBD) and adds the remote.
3. ADR-0012 (Accepted 2026-12-18): `git init` (owner), the case-only renames, `.gitattributes` and `.gitignore` are done and uncommitted (BASELINE_REPORT.md section 8.4). Items 1 and 2 above remain the owner's.

### 6.2 Home laptop, Phase 1
1. Run section 5 and record results.
2. Install Python (version chosen in Phase 1) and the chosen lock tool. Prefer `winget search` to find the package, then pin the version recorded in the Phase 1 ADR.
3. Verify with `python --version` and the tool's version command; record in the Phase 1 evidence.

### 6.3 Home laptop, Phase 2 (Docker)
1. Confirm that virtualization is enabled in firmware and that the required Windows features (WSL, Virtual Machine Platform) can be enabled. Enabling them needs administrator rights and a restart. **UNVERIFIED** whether the home laptop's policy and edition allow it.
2. Install Docker Desktop with the WSL2 backend, or record why an alternative is used. Check the Docker Desktop licence terms for your usage (UNVERIFIED).
3. Limit WSL2 memory so Docker does not starve the host (setting and value TBD, Phase 2, from measurement).
4. Verify: `docker --version`, `docker compose version`, and run only a pinned `hello-world`-class test if the owner approves pulling images.
5. If Docker Desktop cannot be used, fall back to WSL-native Redis and PostgreSQL for development and keep Compose verified in CI. This weakens Phase 2 and 11A evidence and must be recorded as a limitation.

### 6.4 Home laptop, Phase 3 (Ollama and models)
1. Ollama for Windows is installed on the home laptop (0.40.19, VERIFIED 2026-12-18). Installing anything further, or pulling a model, needs owner approval; Claude pulls no models without it.
2. Choose models by measurement of memory, tokens per second and structured-output reliability; record their tags and digests.
3. **Docker-to-host-Ollama networking** (VERIFIED 2026-12-18 on Windows Docker Desktop, BASELINE_REPORT.md section 8.3): a container reaching `http://host.docker.internal:11434/api/tags` got HTTP 200 while Ollama listened on `127.0.0.1` only, with `OLLAMA_HOST` unset and no firewall rule added. The bridge-gateway address `172.17.0.1` failed, so `host.docker.internal` is the working configuration. Linux CI uses a different mechanism (for example an extra-hosts mapping), is not covered by this result, and is not expected to run Ollama.
4. Optional: an Ollama container profile if the NVIDIA container runtime works on this machine (UNVERIFIED).

### 6.5 Home laptop, Phase 10A (Node)
Install the Node version pinned in Phase 10A; add its lockfile; add frontend CI checks (ADR-0013, Accepted 2026-12-18).

### 6.6 Hosted CI
Workflows are created in Phase 1 and extended per phase. Repository visibility determines Actions billing treatment (roadmap line 1018); confirm current limits before relying on hosted minutes (UNVERIFIED).

## 7. Setup blockers

| ID | Blocker | Blocks | Owner action |
|---|---|---|---|
| B-1 | A local repository exists on branch `main` (commits `50eae5e`, `ca6046a`). The ADR-0012 renames, `.gitattributes` and `.gitignore` were done 2026-12-18 and are uncommitted. Still open: the GitHub repository and remote; Git identity on the office laptop (unset at the 2026-12-18 office re-probe; set on home) | Phase 1 | Owner: create the GitHub repository and remote; set the office identity; commit when ready |
| B-2 | Home laptop software state unknown | Phase 1 onward | **Closed (2026-12-18, BASELINE_REPORT.md sections 8.2 and 8.3).** Docker daemon, Docker-to-host-Ollama and core-profile memory are now measured. Still UNVERIFIED: whether the `personal` Docker plan covers this use (owner decision); cost of services not yet built |
| B-3 | Python not installed on the office machine (home: Python 3.12.10 present, VERIFIED 2026-12-18) | Phase 1 | Home: none. Office: install only if company policy allows (optional) |
| B-4 | Home: Docker, Compose, WSL2, virtualization and a running daemon VERIFIED 2026-12-18 (section 8.3); licence plan is `personal`, applicability UNVERIFIED | Phase 2 | Owner confirms Docker licence terms; decides the proposed WSL memory cap (BASELINE_REPORT.md section 8.3) |
| B-5 | Ollama and models absent on office; home has Ollama 0.40.19 and `qwen2.5:3b` (VERIFIED 2026-12-18) | Phase 3 | Home: nothing to install; owner approves any further model pull (choice by measurement in Phase 3). Office: not required (ADR-0011) |
| B-6 | Node absent | Phase 10A | Install then |

## 8. Cross-machine rules

- Every result states its machine and kind (ADR-0011).
- Lockfiles and pinned image tags are the contract between machines.
- Performance numbers are valid only for the machine that produced them and must publish its hardware.
- No secrets, tokens or `.env` contents appear in this file, logs or evidence.

## Note added 2026-12-22: the laptop reset invalidated the Phase 0 software baseline

The home laptop was reset on or before 2026-12-19. The software state recorded in sections 3 and 6 and in docs/BASELINE_REPORT.md sections 8.2 and 8.3 (Docker, Compose, WSL, Ollama and their versions) no longer describes it. The machine was repaired for Phase 2 and re-checked in [docs/evidence/phase-2/environment.md](evidence/phase-2/environment.md): WSL 3.0.5.0, Docker Desktop 4.103.0 with Compose v5.8.1, and two images kept locally. Ollama was not reinstalled (deferred to Phase 3). The text above is left as written.
