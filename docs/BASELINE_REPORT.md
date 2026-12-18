# DriftWatch: Baseline Report (Phase 0)

- **Date:** 2026-12-14 (local time +05:30)
- **Machine:** office laptop (see docs/DEVELOPMENT_ENVIRONMENT.md)
- **Mode:** read-only audit; nothing was created, edited, installed, pulled or committed during the audit. Phase 0 documentation was written afterwards (section 6).
- **Redaction:** the user profile path appears as `%USERPROFILE%`; the employer's cloud-storage folder name and any email address are omitted.

## 1. Repository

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
| OneDrive | environment variables; project path check | a work OneDrive is configured on drive D:; the project path is not under it |

### Not verified in this audit

- Windows optional features (WSL, Virtual Machine Platform): not queried (may need elevation).
- Whether administrator rights are available.
- Company policy on installing Python, Docker or Ollama.
- Everything about the home laptop (RTX 2050 with 4 GB VRAM, 16 GB RAM, 512 GB SSD are the owner's statement).
- Ollama behaviour on the Intel iGPU.

## 4. Classification of existing material

| Item | Class | Evidence |
|---|---|---|
| `claude.md` | Preserve | Project rules; content unchanged |
| `docs/roadmap.md` | Preserve | Planning baseline; content unchanged by Phase 0 |
| Source code | none exists | listing |
| Rename to `CLAUDE.md` / `ROADMAP.md` | Repair, **pending** (ADR-0012) | case mismatch |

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

Documentation only, under `docs/`: PROJECT_STATUS.md, PRODUCT_REQUIREMENTS.md, ARCHITECTURE.md, PHASE_GATES.md, DEVELOPMENT_ENVIRONMENT.md, RISK_REGISTER.md, BASELINE_REPORT.md, and `docs/ADR/` (README plus ADR-0001 to ADR-0014).

## 7. Post-writing verification (run after all documents were written)

Command: `sha256sum claude.md docs/roadmap.md` (output upper-cased for comparison; file names omitted here because the case conversion mangled them)

```
83FE02F811651A2968B922678E0437E22CA281D01FF851918AC8234778FD6962   (claude.md)
C1587CF437D7306282E83CA780A200FC40C22B1379D064AA688351F17963FBB9   (docs/roadmap.md)
```

Both match the audit-time hashes in section 1: **the two pre-existing files are byte-identical.**

Command: `find . -type f | sort` shows 24 files: the two original files plus 22 new Markdown files under `docs/` (7 top-level documents, `docs/ADR/README.md` and 14 ADRs). No source, schema, configuration or manifest file exists. No `.git` directory exists.

Command: set comparison of feature IDs between PRODUCT_REQUIREMENTS.md (catalogue) and PHASE_GATES.md section 4 (mapping): **49 IDs in each, each appearing once, sets identical.**

This verifies consistency of the feature-to-phase table only. Whether each primary-phase assignment is the right one is a judgement for the owner to review.

## 8. Addendum after the independent audit and remediation (2026-12-14)

Sections 1-7 above are the record as written at the time and are not rewritten. This addendum records what changed afterwards.

| Item | Command | Result |
|---|---|---|
| Shell versions (closes audit defect D14) | `$PSVersionTable.PSVersion`; `bash --version` | Windows PowerShell 5.1.26100.10248; GNU bash 5.3.20(1), x86_64-pc-cygwin |
| Original files still unchanged | `Get-FileHash claude.md, docs\roadmap.md` (SHA-256) | `83FE02F8...6962` and `C1587CF4...FBB9`, equal to section 1 |
| Feature IDs after remediation | regex set comparison of PRODUCT_REQUIREMENTS.md and PHASE_GATES.md section 4 | **52 IDs in each (was 49), no difference.** F-45, F-46 and F-47 were added; F-48 and F-49 are unused |
| Gate IDs | regex over PHASE_GATES.md tables | 149 gate rows, no duplicate IDs |
| File count | `(Get-ChildItem -Recurse -File).Count` (hidden files excluded) | 25 files: 24 as in section 7 plus `docs/evidence/phase-0/completion-report.md`; all `.md` |
| Repository (new since section 1) | `git log`, `git status --short` | A repository now exists: branch `main`, one commit `50eae5e` "docs: Phase 0 baseline before remediation" (2026-12-14 15:46 +05:30), made by the owner, not by Claude. Section 1 ("not a git repository") was true at audit time. The remediation edits are uncommitted |

Memory figures vary between probes (free RAM was 0.8 GB at audit time and 1.2 GB at re-check); total RAM (7.9 GB) was identical. Sizes reported as "GB" in this report are binary (GiB).

### 8.1 Office-laptop re-probe (2026-12-18, read-only, nothing installed or pulled)

Machine: `office` (Dell Latitude E5470). The home laptop was not reachable, so every home item stays UNVERIFIED. Commands are the set in DEVELOPMENT_ENVIRONMENT.md section 5 plus the checks named below.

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
