# Phase 1, step B4: CI, secret scan, wheel check and documentation

- **Date:** 2026-12-20 (machine local date, +05:30)
- **Machine:** `home` (fingerprint: [environment.md](environment.md))
- **Branch:** `phase-1/foundation`

## Pre-flight (before any change)

| Item | Result |
|---|---|
| Hardware matches the home laptop (Ryzen 5 8645HS, RTX 2050, 15.2 GB) | PASS |
| Branch `phase-1/foundation`, clean, `HEAD` = origin = `880e389`; `main` = `origin/main` = `4f9d513` | PASS |
| `poe check` before any change: 357 passed | PASS |
| GitHub CLI installed | **No** |
| github.com and the gitleaks release page reachable | PASS |
| No `.github` directory | PASS |
| Repository is private, as the owner decided | **No: GitHub reports it as public** |

Paths: the plan names `.github/workflows/ci.yml`, `README.md` and `CONTRIBUTING.md`. It names no script; `scripts/verify_wheel.py` is the owner's path. `docs/CONTRACT.md` is used, as the owner's tasks name it, instead of the plan's `contracts/README.md`.

## Verification facts (2026-12-20)

### Actions

`git ls-remote --tags` against the upstream repositories:

```text
3d3c42e5aac5ba805825da76410c181273ba90b1	refs/tags/v7.0.1
36300bab3f61b84e19f32b6bd26b7897f3c7e951	refs/tags/v10.4.2
```

| Action | Equal to the candidate | Official release | Inputs read at that commit |
|---|---|---|---|
| `actions/checkout` v7.0.1 | Yes | Published 2026-07-20; not a draft or pre-release | `fetch-depth` (0 = all history), `persist-credentials` (default true) |
| `astral-sh/setup-uv` v10.4.2 | Yes | Published 2026-12-03; not a draft or pre-release | `version`, `enable-cache` (default `auto`) |

### Runner labels

Source: the table "Available Images" in the README of actions/runner-images. `ubuntu-26.04` is listed for x64, without a beta mark, and is also what `ubuntu-latest` means. `windows-2025` is listed for Windows Server 2025. The fallback `ubuntu-24.04` is not needed.

### gitleaks 8.30.1

| Asset | SHA-256 in the vendor's `gitleaks_8.30.1_checksums.txt` | Equal to the plan |
|---|---|---|
| `gitleaks_8.30.1_linux_x64.tar.gz` | `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb` | Yes |
| `gitleaks_8.30.1_windows_x64.zip` | `d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e` | Yes |

The Windows file was downloaded, matched this checksum, and `gitleaks.exe` was copied to `%USERPROFILE%\.local\bin`. PATH did not change. `gitleaks version` prints `8.30.1`.
