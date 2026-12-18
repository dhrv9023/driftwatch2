# DriftWatch: Development Environment

- **Status:** Draft for project-owner approval (Phase 0). **No step in this file has been executed.** Nothing was installed.
- **Date:** 2026-12-14
- **Model:** two machines plus hosted CI (ADR-0011, Proposed).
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
| Docker / Compose, WSL | not installed; hypervisor not active; firmware virtualization enabled | Phase 2+ | **Not required on this machine** (ADR-0011, Proposed) |
| PostgreSQL tools, Redis, Ollama | not installed; ports 5432, 6379, 11434 not listening; no Ollama models | Phase 2-3 | **Not required on this machine** |
| `make`, `gh` | not installed | optional | Task runner chosen in Phase 1; `gh` optional |
| winget | present | setup | Available |

**Open policy question (UNVERIFIED):** whether company policy allows installing Python on this laptop. If not, the office laptop is edit-and-push only and CI provides feedback.

## 3. Home laptop (STATED, UNVERIFIED)

| Item | Stated | Needed for | Status |
|---|---|---|---|
| OS / shell | not stated | all | UNVERIFIED |
| GPU | NVIDIA RTX 2050, 4 GB VRAM | local models | UNVERIFIED; limits model size and quantization (selection by measurement in Phase 3) |
| RAM | 16 GB | Compose + model | UNVERIFIED; expect to need Compose profiles (RISK_REGISTER R-02) |
| Storage | 512 GB SSD | images, models | UNVERIFIED; free space unknown |
| Git, Python, uv, Node, Docker, WSL, Ollama, PostgreSQL tools, Redis | not stated | Phases 1-10A | **UNVERIFIED; treat as blockers until audited** |

**Required before Phase 2 starts:** run the read-only audit (section 5) on the home laptop and add its results here. Phase 1 verification (clean install) also happens there or in CI.

## 4. Requirements by phase

| Needed from | Item | Machine | Version |
|---|---|---|---|
| Phase 1 | Git with identity, GitHub repository (created by the owner) | office, home | existing 2.56.1 on office; home UNVERIFIED |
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
3. Owner decides ADR-0012 (Proposed) actions (`git init` is already done by the owner; remaining: case-only renames, `.gitattributes`, `.gitignore`).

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
1. Install Ollama for Windows (owner approval required; Claude pulls no models without it).
2. Choose models by measurement of memory, tokens per second and structured-output reliability; record their tags and digests.
3. **Docker-to-host-Ollama networking** (UNVERIFIED): containers reach the host through `host.docker.internal`; whether Ollama needs to listen beyond loopback (`OLLAMA_HOST`) and whether a Windows Firewall rule is needed must be tested on a clean setup. Document the exact working configuration in this file. Linux CI uses a different mechanism (for example an extra-hosts mapping) and is not expected to run Ollama.
4. Optional: an Ollama container profile if the NVIDIA container runtime works on this machine (UNVERIFIED).

### 6.5 Home laptop, Phase 10A (Node)
Install the Node version pinned in Phase 10A; add its lockfile; add frontend CI checks (ADR-0013, Proposed; if rejected, this moves to Phase 1).

### 6.6 Hosted CI
Workflows are created in Phase 1 and extended per phase. Repository visibility determines Actions billing treatment (roadmap line 1018); confirm current limits before relying on hosted minutes (UNVERIFIED).

## 7. Setup blockers

| ID | Blocker | Blocks | Owner action |
|---|---|---|---|
| B-1 | A local repository now exists (branch `main`, one owner-made commit); Git identity, GitHub remote and the ADR-0012 renames and files are not done | Phase 1 | Decide ADR-0012 (Proposed); create GitHub repo; set identity |
| B-2 | Home laptop software state unknown | Phase 1 onward | Run section 5 and share output |
| B-3 | Python not installed on any audited machine (home UNVERIFIED) | Phase 1 | Install on home (and office if policy allows) |
| B-4 | Docker, WSL2 and virtualization features not confirmed on home | Phase 2 | Confirm admin rights and licence terms; install |
| B-5 | Ollama and models absent (office verified; home UNVERIFIED) | Phase 3 | Approve installation and model pulls |
| B-6 | Node absent | Phase 10A | Install then |

## 8. Cross-machine rules

- Every result states its machine and kind (ADR-0011, Proposed).
- Lockfiles and pinned image tags are the contract between machines.
- Performance numbers are valid only for the machine that produced them and must publish its hardware.
- No secrets, tokens or `.env` contents appear in this file, logs or evidence.
