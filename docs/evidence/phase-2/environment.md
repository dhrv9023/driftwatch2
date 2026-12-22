# Phase 2 environment check: machine repair (prompt P2-0)

- **Evidence kind:** `fixture`, note "environment check" (no model was run; Stage 5 was not run).
- **Dates:** Stage 0 and the WSL download on 2026-12-21; the WSL install, restart and Stages 1 to 4 on 2026-12-22.
- **Machine:** `home`. Coarse facts only: Windows 11 Home (build 26300), about 15 GB RAM, 12 logical CPUs, firmware virtualization enabled. The 4 GB GPU is stated by the owner and was not checked.
- **Privacy:** no user name, host name, profile path, address or exact model appears here. Paths are described, not written. The installer folder is outside the repository.
- **Approvals:** the owner approved the Stage 0 plan, Stage 1 (download, commands, `.wslconfig`), the Docker download and install, Stage 3 (images and smoke tests) and Stage 4, each in chat, before the stage ran. Stage 5 was deferred by the owner.

## Stage 0: reconnaissance (read-only, 2026-12-21)

| Item | Result |
|---|---|
| Release tag | `phase-1-complete` was **absent** on origin at the start, so work stopped; the owner pushed it. It then pointed at `e0217c5`, the merge commit that is `main`. |
| WSL | not usable: features off, no program files, no distribution |
| Docker, Ollama | not present |
| winget | 1.30.320 |
| Git, uv | 2.56.1, 0.13.17 |
| Project Python | 3.14.11 through uv. The default `python` in the working shell also reported 3.14.11, not the 3.15.3 the owner expected; the reason was not checked. System Python was not changed. |
| Free disk | C: 187 GB, E: 43 GB, one 1 GB volume (before installs) |
| Ports 6379 and 5432 | free |

## Stage 1: WSL2 (2026-12-21 and 2026-12-22)

| Item | Result |
|---|---|
| Installer | `wsl.3.0.5.0.x64.msi` from the official `microsoft/WSL` release 3.0.5 (not a pre-release), 367,788,032 bytes |
| SHA-256 | `2313efc5873e3f8552f42e77f950fabd913c0289078fa89d2100f3421a525eaa`, equal to the digest published by the release |
| Signature | Valid, Microsoft Corporation |
| Install | the owner ran, in an administrator terminal: two `dism` commands (features `Microsoft-Windows-Subsystem-Linux` and `VirtualMachinePlatform`, `/norestart`) and `msiexec /i` on the MSI (`/norestart`), then restarted |
| Result after restart | both features on; WSL 3.0.5.0; kernel 6.18.58.1-1; default version 2; no pending reboot. **Pass.** |
| `.wslconfig` | created with the owner's approval: `memory=4GB`, `swap=2GB`. Reason: about 11 GB stay free for Windows on 15 GB RAM. |
| Check inside WSL | `wsl --system -e` is refused while no distribution is installed. Verified instead in Stage 2 (the engine reports about 4.1 GB). |

## Stage 2: Docker Desktop (2026-12-22)

| Item | Result |
|---|---|
| Installer | Docker Desktop 4.103.0, build 249122, from `desktop.docker.com`, 619,714,480 bytes |
| SHA-256 | `f4466956220afa71a3faaba6ee37b695dba9ec5e26f8e59081556f107dd9f81a`, equal to Docker's `checksums.txt` for the build |
| Signature | Valid, Docker Inc |
| Install | run by the owner in an administrator terminal, interactive, WSL 2 backend; the owner accepted the licence (personal use) |
| Versions | client and server 29.10.2; Compose v5.8.1; engine OS `Docker Desktop`, kernel 6.18.58.1-microsoft-standard-WSL2, `overlayfs` |
| Memory | engine sees 4,107,030,528 bytes, consistent with the 4 GB limit. **Pass.** |
| `hello-world` | ran in 6.2 s; the container and the image were removed |
| Disk | install about 3.95 GB (Program Files); data about 1.5 GB in the user profile; both on C: (180 GB free afterwards) |
| Windows 11 Home | Docker's requirements page lists only Enterprise, Pro and Education for the WSL 2 backend, and says Home runs Linux containers only. Docker Desktop installed and ran on Home without complaint. Treat as working here, not as vendor-supported. |
| Start at login | the owner turned it off. Docker's own settings file shows `AutoStart` false (checked on 2026-12-22). A leftover Windows startup entry named after Docker Desktop still exists and its Windows state could not be read clearly, so whether Windows starts it at the next sign-in is not verified. |

## Stage 3: images (2026-12-22)

Pulled by digest. These are **proposed** values for the Phase 2 plan, not decisions.

| Image | Digest | On disk | Source |
|---|---|---|---|
| `redis` 8.12.2 | `sha256:f0f308ce3b9a22a57e11df9e8d7fdfc48daf4351c3ca3d2c017a2fb0e9df071a` | 225 MB | Docker Official Image; `latest` and `8` pointed to the same digest on 2026-12-22; no 9.x existed |
| `pgvector/pgvector` 0.8.7-pg19 | `sha256:89879f41d564f67b0c1462a491d16fcbc6de39ac10db17e7a4bba2138a5e0ba5` | 662 MB | the `pgvector` account on Docker Hub; not a Docker Official Image; publisher not independently verified |

The digests are multi-architecture manifest digests as listed by Docker Hub. No image signature was checked. Pull times were not recorded. Fallback: `0.8.7-pg18` (`sha256:38681dc6eaf55308e2a4c6de392d131652dcfac70e1263e35cd9b5ea3fe39782`), not run.

| Smoke test | Result |
|---|---|
| Redis, loopback only, `appendonly yes` | PING returned PONG; `CONFIG GET appendonly` was `yes`; one `XADD`; `XLEN` 1 before and 1 after a restart. Start 2.4 s, restart 2.6 s. **Pass.** |
| PostgreSQL 19.0, loopback only | password generated at run time, never printed or written; `CREATE EXTENSION vector` gave `vector` 0.8.7; a table with a `vector(3)` column took one row and a distance query returned it. Start 2.6 s. **Pass.** |
| Cleanup | 0 containers, 0 volumes, nothing listening on ports 6379 and 5432; both images kept on the owner's instruction |

The first PostgreSQL attempt failed before any container existed, because a script line used a method this PowerShell lacks. It was fixed and the test rerun in full. The result above is from the rerun.

## Stage 4: fresh clone of `main` (2026-12-22)

| Item | Result |
|---|---|
| Source | `main` on origin, commit `e0217c5`, a merge commit; `phase-1-complete` and `origin/main` both resolved to it |
| `uv sync --locked` | exit 0, 5 s |
| Format, lint, type check, tests | exit 0, 49 s; 13 files formatted, lint clean, no type issues in 13 source files, **993 passed**, 0 skipped (no mention of skips in the output) |
| Build | exit 0, 2 s |
| `verify-wheel` | exit 0, 6 s; wheel `driftwatch_core-0.1.0-py3-none-any.whl`, 17 error codes, schema valid |
| Cleanup | the temp clone folder was removed |

## Stage 5: Ollama and `qwen2.5:3b`

**Deferred to Phase 3** by the owner. Nothing was installed or downloaded.

## What changed on the machine

1. Windows features `Microsoft-Windows-Subsystem-Linux` and `VirtualMachinePlatform` turned on; one restart.
2. WSL 3.0.5.0 installed.
3. `.wslconfig` created (`memory=4GB`, `swap=2GB`).
4. Docker Desktop 4.103.0 installed (Program Files; data in the user profile), with its own `docker-desktop` WSL distribution.
5. Two images kept locally: Redis 8.12.2 and pgvector 0.8.7-pg19.
6. Installers (WSL and Docker) remain in a folder outside the repository.
7. A progress note was kept outside the repository and is not committed.

## Not verified

- The 4 GB GPU (owner-stated).
- Docker's support of Windows 11 Home (it works here; the vendor page does not list it).
- Image publishers and signatures; image pull times.
- Whether Windows still starts Docker Desktop at sign-in despite `AutoStart` being false (a leftover startup entry exists).
- Why the default `python` reported 3.14.11 instead of 3.15.3.
