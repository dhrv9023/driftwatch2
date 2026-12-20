# Phase 1, step B5: CI split, failing-CI proofs and fresh-clone proof

- **Date:** 2026-12-20 (machine local date, +05:30)
- **Machine:** `home` (fingerprint: [environment.md](environment.md))
- **Branch:** `phase-1/foundation`

## Pre-flight (before any change)

| Item | Result |
|---|---|
| Hardware matches the home laptop (Ryzen 5 8645HS, RTX 2050, 15.2 GB) | PASS |
| Branch `phase-1/foundation`, clean, `HEAD` = origin = `df449c8`; `main` = `4f9d513` | PASS |
| `poe check`: 362 passed | PASS |
| Latest run on the branch (`50632128565`) is green | PASS |
| Runs, jobs and steps readable from the public API without a token | PASS |
| Git identity is a GitHub no-reply address | **FAIL at first**, on two checks. PASS after the owner's instruction (ADR-0017, fourth addendum) |

## CI split and line-ending guard

Commits: decisions `a7b4d24`, workflow `3b8c160` (the base commit of both proof branches).

In job `checks`, the step `poe check` became "Format check", "Lint", "Type check" and "Unit and contract tests". The task `check` in `pyproject.toml` is unchanged and runs exactly `format-check`, `lint`, `types` and `test`, so CI runs the same checks. "Contract files are LF" was added before the locked sync. Nothing else in the workflow changed.

### Line-ending step, proven locally before the push

The step's script was read out of the committed `ci.yml` and run in a local clone.

```text
# unchanged copy
$ bash --noprofile --norc -eo pipefail ../eol.sh
i/lf    w/lf    attr/text eol=lf      	packages/core/src/driftwatch_core/contracts/errors/v1.json
i/lf    w/lf    attr/text eol=lf      	packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json
[exit code 0]
# one file converted to CRLF
$ sed -i 's/$/\r/' packages/core/src/driftwatch_core/contracts/errors/v1.json
[exit code 0]
$ bash --noprofile --norc -eo pipefail ../eol.sh
i/lf    w/crlf  attr/text eol=lf      	packages/core/src/driftwatch_core/contracts/errors/v1.json
i/lf    w/lf    attr/text eol=lf      	packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json
A contract file has CRLF line endings.
[exit code 1]
# restored
$ git checkout -q -- packages/core/src/driftwatch_core/contracts/errors/v1.json
[exit code 0]
$ bash --noprofile --norc -eo pipefail ../eol.sh
i/lf    w/lf    attr/text eol=lf      	packages/core/src/driftwatch_core/contracts/errors/v1.json
i/lf    w/lf    attr/text eol=lf      	packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json
[exit code 0]
```

The index case (`i/crlf`) was not provoked: `eol=lf` converts such a file when it is added.

## CI runs

Read from GitHub's public API without a credential. Job logs need a login and were not read. All runs were triggered by `push`; each push runs the whole workflow, also for a docs-only commit.

| Commit | Branch | Run | Conclusion | Wall time | `checks` linux / windows | `secret-scan` linux / windows |
|---|---|---|---|---|---|---|
| `a7b4d24` | `phase-1/foundation` | [50634392824](https://github.com/dhrv9023/driftwatch2/actions/runs/50634392824) | success | 34 s | 15 s / 31 s | 6 s / 14 s |
| `3b8c160` | `phase-1/foundation` | [50634465465](https://github.com/dhrv9023/driftwatch2/actions/runs/50634465465) | success | 37 s | 15 s / 33 s | 6 s / 15 s |
| `60ac600` | `ci-proof/broken-test` | [50634698000](https://github.com/dhrv9023/driftwatch2/actions/runs/50634698000) | **failure** | 37 s | 15 s / 34 s (failed) | 4 s / 18 s (passed) |
| `1329bf9` | `ci-proof/lint-violation` | [50634698309](https://github.com/dhrv9023/driftwatch2/actions/runs/50634698309) | **failure** | 21 s | 7 s / 16 s (failed) | 6 s / 17 s (passed) |

The job durations of these four runs add up to 252 s. How GitHub rounds or bills them was not checked.

### Step conclusions of job `checks` (identical on Linux and Windows)

| Step | `3b8c160` | broken test | lint violation |
|---|---|---|---|
| Set up job, checkout, setup-uv | success | success | success |
| Contract files are LF | success | success | success |
| Locked sync | success | success | success |
| Format check | success | success | success |
| Lint | success | success | **failure** |
| Type check | success | success | skipped |
| Unit and contract tests | success | **failure** | skipped |
| Build wheel | success | skipped | skipped |
| Verify wheel | success | skipped | skipped |
| Post setup-uv | success | skipped | skipped |
| Post checkout, complete job | success | success | success |

Every step of every `secret-scan` job in these three runs concluded `success`.

The success of "Contract files are LF" on `windows-2025` answers what B4 could not observe: that checkout has no CRLF in the two contract files.

## Failing-CI proofs (gate P1-4)

Each branch has one commit on top of `3b8c160`. Neither is merged, has a pull request or is contained in `phase-1/foundation`. Both commits use the no-reply identity.

### `ci-proof/broken-test` (`60ac600`)

Adds `tests/unit/test_ci_proof_broken.py`. Local run in a throwaway copy, before the push:

```text
$ uv run --locked poe check
Poe => ruff format --check .
14 files already formatted
Poe => ruff check .
All checks passed!
Poe => mypy
Success: no issues found in 14 source files
Poe => pytest
======================== 1 failed, 362 passed in 2.46s ========================
Error: Sequence aborted after failed subtask 'test'
[exit code 1]
```

### `ci-proof/lint-violation` (`1329bf9`)

Adds `tests/unit/ci_proof_lint_violation.py`, with an unused import (ruff F401). It is not a test module, so pytest does not collect it. Local runs before the push:

```text
$ uv run --locked poe check

Found 1 error.
[*] 1 fixable with `--fix`.
Error: Sequence aborted after failed subtask 'lint'
[exit code 1]
$ uv run --locked poe lint
Poe => ruff check .
F401 [*] `os` imported but unused
 --> tests\unit\ci_proof_lint_violation.py:3:8
  |
1 | """Deliberate CI proof for gate P1-4: the unused import below must fail lint. Never merge."""
2 |
3 | import os
  |        ^^
help: Remove unused import: `os`
  |
2 |
  - import os
  |

Found 1 error.
[*] 1 fixable with `--fix`.
[exit code 1]
$ uv run --locked poe format-check
Poe => ruff format --check .
14 files already formatted
[exit code 0]
$ uv run --locked poe types
Poe => mypy
Success: no issues found in 14 source files
[exit code 0]
$ uv run --locked poe test
...................................................................      [ 99%]
tests\unit\test_smoke.py .                                               [100%]

============================= 362 passed in 2.06s =============================
[exit code 0]
```

## Fresh-clone proof (gate P1-1)

A new temporary folder outside the repository; anonymous HTTPS clone of `phase-1/foundation` at `3b8c160`; `UV_CACHE_DIR` and `UV_PYTHON_INSTALL_DIR` pointed inside that folder and were empty. No `UV_` variable was set before. `<temp>` replaces the folder path.

```text
$ uv --version
uv 0.13.17 (d5cdcc6f2 2026-12-16 x86_64-pc-windows-msvc)
[exit code 0, 0.1 s]

$ git -c credential.helper= clone -q --branch phase-1/foundation https://github.com/dhrv9023/driftwatch2.git clone
[exit code 0, 1.6 s]

$ git rev-parse HEAD
3b8c160fbdec043582928f12de2eaa413b30266b
[exit code 0, 0.1 s]

$ uv sync --locked --all-packages
Downloading cpython-3.14.11-windows-x86_64-none (download) (22.7MiB)
 Downloaded cpython-3.14.11-windows-x86_64-none (download)
Using CPython 3.14.11
Creating virtual environment at: .venv
Resolved 29 packages in 1ms
   Building driftwatch-core @ file:///<temp>/clone/packages/core
      Built driftwatch-core @ file:///<temp>/clone/packages/core
Downloading pydantic-core (2.2MiB)
Downloading pygments (1.2MiB)
Downloading mypy (11.5MiB)
Downloading ruff (10.0MiB)
Downloading ast-serialize (1.1MiB)
 Downloaded ast-serialize
 Downloaded pygments
 Downloaded pydantic-core
 Downloaded ruff
 Downloaded mypy
Prepared 29 packages in 9.96s
Installed 29 packages in 688ms
 + annotated-types==0.8.0
 + ast-serialize==0.13.1
 + attrs==26.1.0
 + colorama==0.4.6
 + driftwatch-core==0.1.0 (from file:///<temp>/clone/packages/core)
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
[exit code 0, 19.0 s]

$ uv run --locked poe check
Poe => ruff format --check .
13 files already formatted
Poe => ruff check .
All checks passed!
Poe => mypy
Success: no issues found in 13 source files
Poe => pytest
============================= test session starts =============================
platform win32 -- Python 3.14.11, pytest-9.2.0, pluggy-1.7.0
rootdir: <temp>\clone
configfile: pyproject.toml
testpaths: tests
collected 362 items

tests\contract\test_contract_docs.py .....                               [  1%]
tests\contract\test_error_registry.py ............                       [  4%]
tests\contract\test_event_contract.py .................................. [ 14%]
........................................................................ [ 33%]
........................................................................ [ 53%]
...................                                                      [ 59%]
tests\unit\test_log_config.py ....................................       [ 69%]
tests\unit\test_settings.py ............................................ [ 81%]
...................................................................      [ 99%]
tests\unit\test_smoke.py .                                               [100%]

============================= 362 passed in 3.65s =============================
[exit code 0, 14.7 s]

$ uv build --all-packages
[driftwatch-core] Building source distribution...
[driftwatch-core] Building wheel from source distribution...
Successfully built dist\driftwatch_core-0.1.0.tar.gz
Successfully built dist\driftwatch_core-0.1.0-py3-none-any.whl
[exit code 0, 0.1 s]

$ uv run --locked poe verify-wheel
Poe => python scripts/verify_wheel.py
imported: driftwatch_core.errors, driftwatch_core.events, driftwatch_core.log_config, driftwatch_core.settings, driftwatch_core.validation
contract files: event schema valid, 17 error codes
verify-wheel: driftwatch_core-0.1.0-py3-none-any.whl passed
[exit code 0, 3.7 s]

$ uv run --locked poe build
Poe => uv build --all-packages
[driftwatch-core] Building source distribution...
[driftwatch-core] Building wheel from source distribution...
Successfully built dist\driftwatch_core-0.1.0.tar.gz
Successfully built dist\driftwatch_core-0.1.0-py3-none-any.whl
[exit code 0, 0.5 s]

$ uv run --locked python try_it.py
missing_field /environment
missing_field /event_id
missing_field /event_type
missing_field /occurred_at
missing_field /operation
missing_field /project_id
missing_field /request_id
missing_field /status
[exit code 0, 0.5 s]

$ git status --porcelain
[exit code 0, 0.1 s]

$ gitleaks git --redact  and  gitleaks dir --redact  (run at the same time)
7:34PM INF 17 commits scanned.
7:34PM INF scanned ~662487 bytes (662.49 KB) in 301ms
7:34PM INF no leaks found
[git scan exit code 0]
7:34PM INF scanned ~30059816 bytes (30.06 MB) in 948ms
7:34PM INF no leaks found
[dir scan exit code 0]
```

| Check | Result |
|---|---|
| Python and all packages downloaded again | Yes: `cpython-3.14.11` and 29 packages; the sync took 19.0 s |
| Documented commands worked unchanged | Yes. No mirror and no workaround |
| Tests | 362 passed, 0 failed, 0 skipped |
| `git status` afterwards | Clean |
| Secret scan of the clone | 17 commits (all branches, including the two proof branches), 0 findings; directory scan 0 findings |
| Files written outside the temporary folder | 0 changed files in `%APPDATA%\uv`, `%LOCALAPPDATA%\uv` and `~/.local`; `HKCU\Software\Python` unchanged. Other locations were not checked |
| Project `.venv` | `pyvenv.cfg` hash and folder times unchanged |
| System default Python | `py list` unchanged (default 3.15.3); with only the saved PATH, `python` is 3.15.3 |
| Temporary folder | Deleted and verified gone |

In the snapshot taken by the proof script, `python --version` printed 3.14.11 because that shell had the project `.venv` on its PATH. It was the same before and after.

The owner's note says that B1 needed a download mirror. B1 used a local mirror so that uv installed the checksum-verified archive, not because the default download had failed (step-B1.md).

### Limits of this proof

1. Git, uv 0.13.17 and gitleaks were already installed. Installing them by following the documents is **NOT RUN**.
2. **Documentation gap:** README.md gives no clone command or repository address; it starts at "Run them in the repository folder". Not changed in this step.
3. Same laptop and same user account.
4. Linux is covered only by CI, whose `checks` job starts from a fresh checkout. A local Linux or WSL run is **NOT RUN**.

## Phase 1 gate matrix

"Supported" means that evidence exists for the criterion. **No gate is closed**; closing is the owner's decision at Phase 1 closeout.

| ID | Gate text (verbatim from docs/PHASE_GATES.md) | State | Evidence | Kind | Still open |
|---|---|---|---|---|---|
| P1-1 | Clean install works from the documented instructions on the home machine and in CI | supported | Fresh-clone proof above; step-B4.md wheel check; run 50634465465 | fixture | Installing the tools from the documents NOT RUN; README.md lacks the clone command; owner's closeout |
| P1-2 | Backend builds; lint and type checks pass. The frontend build is deferred to Phase 10A (ADR-0013, Accepted 2026-12-18, which replaces the roadmap's Phase 1 frontend build and CI check 7) | supported | step-B4.md; run 50634465465 (format, lint, types, build, clean wheel install) | fixture (static check) | Owner's closeout |
| P1-3 | Unit tests pass, with counts reported | supported | Fresh clone: 362 passed (148 unit, 214 contract by B4 counts); run 50634465465: test step success | fixture | Test counts from CI not read (need the job log) |
| P1-4 | CI fails when a deliberately broken unit test is introduced, and when a lint violation is introduced | supported | Runs 50634698000 (test) and 50634698309 (lint), each on both systems | fixture | Owner's closeout; the proof branches stay until the owner removes them |
| P1-5 | Invalid event payloads are rejected by schema tests (missing required field, wrong type, unknown schema version, oversized attributes, content fields without capture setting) | supported | step-B2.md; tests/contract; run 50634465465 | fixture | Owner's closeout |
| P1-6 | The contract format is language-neutral and versioned (`schema_version`). **The documented, versioned error-code list is part of the API contract and is finalised in this phase. A "stable error code" is an entry in that list; a code is not renamed or reused within a contract version, and dead-letter reasons use these codes. This is the only definition of the term** | supported | Schema, v1.json, docs/CONTRACT.md and its test; step-B2.md, step-B4.md; run 50634465465 | fixture | Owner's closeout. Use of the codes as dead-letter reasons is Phase 2 |
| P1-7 | Typed settings validate on startup; **content capture defaults to off** | supported | step-B3.md; tests/unit/test_settings.py; run 50634465465 | fixture | Owner's closeout |
| P1-8 | Structured logging carries correlation IDs and redacts secrets | supported | step-B3.md; tests/unit/test_log_config.py; run 50634465465 | fixture | **Required remediation:** absolute file paths in logged traceback frames |
| P1-9 | Secrets are not committed or printed by tests | supported | Fresh clone: 17 commits and the directory, 0 findings; scan jobs green; step-B4.md canary | fixture (static check) | Commit count scanned in CI not read |
| P1-10 | Python version, package manager and lockfile are chosen and pinned | supported | ADR-0017, .python-version, uv.lock; step-B1.md stale-lock failure; fresh clone | fixture (static check) | Owner's closeout |
| P1-11 | Health/readiness conventions are documented in an engineering guide (`CONTRIBUTING.md` or equivalent). **Readiness has three states: *ready* (every dependency works); *degraded* (the service still performs its accept function, but a dependency that the accept path does not need is down, for example PostgreSQL for the ingestion API, ADR-0009 item 4); *not ready* (the service cannot perform its accept function, for example Redis unavailable). The HTTP status mapping of the three states is `TBD (Phase 1)`. This is the only definition of "degraded"** | open | CONTRIBUTING.md, "Health and readiness"; ADR-0017 D12 | fixture (static check) | Owner's review of the section |
| P1-12 | Migration discipline and local environment conventions are documented | open | CONTRIBUTING.md, "Database migrations" and "Local environment"; ADR-0017 D9 | fixture (static check) | Owner's review of the section |

Also not done for Phase 1: independent validation (prompt C), remediation (prompt D) and closeout (prompt E).
