# Phase 1, step B1: ADR-0017, workspace, toolchain

- **Date:** 2026-12-20 (machine local date, +05:30)
- **Machine:** `home` (fingerprint: [environment.md](environment.md))
- **Branch:** `phase-1/foundation`, from `main` at `4f9d513`
- **Revision checked:** `c0408a263200c8b923920fa3f53c0c5d285f4be8` (this file is committed afterwards)
- **Kind:** `fixture`. Format, lint, type, build and lock results are static checks (ADR-0017 G8).

## Pre-flight (before any change)

| Item | Result |
|---|---|
| Hardware matches the home laptop (Ryzen 5 8645HS, RTX 2050, 15.2 GB) | PASS |
| `main` clean and equal to `origin/main` (`4f9d513`) | PASS |
| Tag `phase-0-complete` (at `bdfc136`) | PASS |
| Git identity: both keys non-empty | PASS |
| Privacy scrub on `main` (committed directly by the owner as `4f9d513`) | PASS |

## Installs and checksums

The commands were run in PowerShell. No installer script was used.

| Item | Source | SHA-256 compared | Result |
|---|---|---|---|
| `uv-x86_64-pc-windows-msvc.zip` 0.13.17 | github.com/astral-sh/uv release `0.13.17` | `36f0b1614657755db8782842a627bc56f293a6275cfc5d14fa2d62b215646a55` | computed = published `.sha256` file = GitHub asset digest |
| `cpython-3.14.11+20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz` | github.com/astral-sh/python-build-standalone release `20261215` | `2f672c11688b2da2978d8cdad544ae6b8260e015a913f0890b57855da0d7a69d` | computed = published `SHA256SUMS` |

- uv: `Expand-Archive`, then the three executables copied to `%USERPROFILE%\.local\bin`, which was **added to the user PATH**.
- Python: `uv python install 3.14.11 --mirror <file URL of the folder holding the verified archive> --no-bin --no-registry`, so uv installed the file that was checked. Output: `Installed Python 3.14.11`. Location: `%USERPROFILE%\AppData\Roaming\uv\python\`.
- After installing, `python --version` outside the project venv was still `3.15.3`, and `py list` showed 3.15.3 and 3.12.10. No Python was removed.
- gitleaks 8.30.1: **not installed** (no B1 task needs it).

## PyPI verification (2026-12-20)

`uv` and `uv-build` 0.13.17, `ruff` 0.17.8, `mypy` 2.5.0, `pytest` 9.2.0, `poethepoet` 0.49.0, `jsonschema` 4.26.0, `pydantic` 2.14.4 (newest stable), `pydantic-settings` 2.16.4, `structlog` 26.1.0 and `types-jsonschema` 4.26.0.20261220 (newest) each exist and are not yanked (`https://pypi.org/pypi/<name>/<version>/json`). `types-jsonschema` has no `Python :: 3.14` classifier; it requires `>=3.10` and installed normally.

## Old virtual environment

`.venv` was confirmed ignored (`.gitignore:14`), listed only `pip 25.0.1`, and was deleted with `rm -rf .venv`.

## Commands before the recorded run

`uv lock`; `uv sync --locked --all-packages`; `uv run --locked poe check`; `uv build --all-packages`; all succeeded. That first `poe check` reported `31 files already formatted` because ruff also checked Markdown; `extend-exclude = ["*.md"]` was added before the commit.

A first attempt to run the documentation edit script hung on a stray shell `cat` waiting for input. The task was stopped before the script ran and the empty file it created outside the repository was removed.

## Toward the gates

This step **closes no gate**. It gives partial evidence only.

| Gate | Shown here | Still open |
|---|---|---|
| P1-1 clean install | Locked sync into a new `.venv` on `home` | Fresh clone with an empty cache, documented instructions, CI |
| P1-2 build, lint, types | Lint, types and build pass | Wheel install, import and schema check; CI |
| P1-3 unit tests | 1 passed, 0 failed, 0 skipped | The real unit tests |
| P1-10 pinning | ADR-0017, `.python-version`, `uv.lock`, stale lock fails | CI |

## NOT RUN

CI and anything on Linux; a clean install from a fresh clone; installing the built wheel; secret scan; contract and integration tests (none exist).

## Recorded run

In this output, `uv python find` returns the project `.venv` interpreter because one existed by then. User paths are redacted.

### Revision and versions

```text
$ git rev-parse HEAD
c0408a263200c8b923920fa3f53c0c5d285f4be8
[exit code 0]
```

```text
$ git status --porcelain
[exit code 0]
```

```text
$ uv --version
uv 0.13.17 (d5cdcc6f2 2026-12-16 x86_64-pc-windows-msvc)
[exit code 0]
```

```text
$ uv python find --managed-python 3.14.11
e:\driftwatch\driftwatch2\.venv\Scripts\python.exe
[exit code 0]
```

```text
$ uv run --locked python --version
Python 3.14.11
[exit code 0]
```

### Clean environment and locked sync

```text
$ rm -rf .venv
[exit code 0]
```

```text
$ uv sync --locked --all-packages
Using CPython 3.14.11
Creating virtual environment at: .venv
Resolved 29 packages in 1ms
warning: Failed to hardlink files; falling back to full copy. This may lead to degraded performance.
         If the cache and target directories are on different filesystems, hardlinking may not be supported.
         If this is intentional, set `export UV_LINK_MODE=copy` or use `--link-mode=copy` to suppress this warning.
Installed 29 packages in 1.59s
 + annotated-types==0.8.0
 + ast-serialize==0.13.1
 + attrs==26.1.0
 + colorama==0.4.6
 + driftwatch-core==0.1.0 (from file:///E:/driftwatch/driftwatch2/packages/core)
 + iniconfig==2.3.1
 + jsonschema==4.26.0
 + jsonschema-specifications==2025.9.1
 + librt==0.17.0
 + mypy==2.5.0
 + mypy-extensions==1.2.0
 + packaging==26.4
 + pathspec==1.1.1
 + pluggy==1.7.0
 + poethepoet==0.49.0
 + pydantic==2.14.4
 + pydantic-core==2.50.5
 + pydantic-settings==2.16.4
 + pygments==2.21.0
 + pytest==9.2.0
 + python-dotenv==1.2.4
 + pyyaml==6.0.5
 + referencing==0.37.0
 + rpds-py==2026.9.1
 + ruff==0.17.8
 + structlog==26.1.0
 + types-jsonschema==4.26.0.20261220
 + typing-extensions==4.16.0
 + typing-inspection==0.4.5
[exit code 0]
```

### poe check

```text
$ uv run --locked poe check
Poe => ruff format --check .
2 files already formatted
Poe => ruff check .
All checks passed!
Poe => mypy
Success: no issues found in 2 source files
Poe => pytest
============================= test session starts =============================
platform win32 -- Python 3.14.11, pytest-9.2.0, pluggy-1.7.0
rootdir: E:\driftwatch\driftwatch2
configfile: pyproject.toml
testpaths: tests
collected 1 item

tests\unit\test_smoke.py .                                               [100%]

============================== 1 passed in 0.05s ==============================
[exit code 0]
```

### Build

```text
$ uv build --all-packages
[driftwatch-core] Building source distribution...
[driftwatch-core] Building wheel from source distribution...
Successfully built dist\driftwatch_core-0.1.0.tar.gz
Successfully built dist\driftwatch_core-0.1.0-py3-none-any.whl
[exit code 0]
```

### Stale lock fails (throwaway copy of HEAD)

```text
$ rm -rf '$HOME/AppData/Local/Temp/claude/s/634636118218/scratchpad/stale-lock-copy' && mkdir -p '$HOME/AppData/Local/Temp/claude/s/634636118218/scratchpad/stale-lock-copy' && git archive HEAD | tar -x -C '$HOME/AppData/Local/Temp/claude/s/634636118218/scratchpad/stale-lock-copy'
[exit code 0]
```

```text
$ sed -i 's/structlog==26.1.0/structlog==25.5.0/' packages/core/pyproject.toml && grep -n structlog packages/core/pyproject.toml
11:    "structlog==25.5.0",
[exit code 0]
```

```text
$ uv sync --locked --all-packages
Using CPython 3.14.11
Creating virtual environment at: .venv
Resolved 29 packages in 446ms
error: The lockfile at `uv.lock` needs to be updated, but `--locked` was provided.
  cause: Requirements for `driftwatch-core==0.1.0` changed from `structlog==26.1` to `structlog==25.5`

hint: To update the lockfile, run `uv lock`.
[exit code 1]
```

```text
$ sed -i 's/structlog==25.5.0/structlog==26.1.0/' packages/core/pyproject.toml && grep -n structlog packages/core/pyproject.toml
11:    "structlog==26.1.0",
[exit code 0]
```

```text
$ uv sync --locked --all-packages
Resolved 29 packages in 1ms
   Building driftwatch-core @ file:///C:/Users/<user>/AppData/Local/Temp/claude/s/634636118218/scratchpad/stale-lock-copy/packages/core
      Built driftwatch-core @ file:///C:/Users/<user>/AppData/Local/Temp/claude/s/634636118218/scratchpad/stale-lock-copy/packages/core
Prepared 1 package in 29ms
Installed 29 packages in 546ms
 + annotated-types==0.8.0
 + ast-serialize==0.13.1
 + attrs==26.1.0
 + colorama==0.4.6
 + driftwatch-core==0.1.0 (from file:///C:/Users/<user>/AppData/Local/Temp/claude/s/634636118218/scratchpad/stale-lock-copy/packages/core)
 + iniconfig==2.3.1
 + jsonschema==4.26.0
 + jsonschema-specifications==2025.9.1
 + librt==0.17.0
 + mypy==2.5.0
 + mypy-extensions==1.2.0
 + packaging==26.4
 + pathspec==1.1.1
 + pluggy==1.7.0
 + poethepoet==0.49.0
 + pydantic==2.14.4
 + pydantic-core==2.50.5
 + pydantic-settings==2.16.4
 + pygments==2.21.0
 + pytest==9.2.0
 + python-dotenv==1.2.4
 + pyyaml==6.0.5
 + referencing==0.37.0
 + rpds-py==2026.9.1
 + ruff==0.17.8
 + structlog==26.1.0
 + types-jsonschema==4.26.0.20261220
 + typing-extensions==4.16.0
 + typing-inspection==0.4.5
[exit code 0]
```

```text
$ git status --porcelain
[exit code 0]
```

