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
| Repository visibility | GitHub reported **public**, while the decision at that time was private. The owner later decided public for now (see "After the push") |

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

## Implementation

- **Commits:** decisions `8be5bea`; the implementation is the commit that contains this section.
- **Kind:** `fixture`. Format, lint, type, build, secret-scan and documentation results are static checks (ADR-0017 G8).

### CI result when this section was written: NOT RUN

The result read later is under "After the push".

Neither commit had been pushed when this was written. The owner decided that the repository is private, but GitHub reported it as public, so the push waits for the owner. No workflow run exists.

Checked without CI: the YAML parses (PyYAML, already installed as a dependency of poethepoet); the triggers, permissions, runners, time limits and pinned commits match the design; the three `secret-scan` steps were run in Git Bash on Windows and passed, and with a wrong checksum the download step failed with exit code 1. The Linux branch of that step has not been run.

### Failed runs during development

| Failure | Cause | Correction |
|---|---|---|
| Installing gitleaks: `unzip: command not found` | Git Bash has no `unzip` | The `tar.exe` of Windows is used, here and in the workflow |
| First `poe check`: 1 collection error in `test_contract_docs.py` | The new table parser did not stop at the blank line after the table | The parser ends at the blank line; no assertion changed |

### Scope notes

- CONTRIBUTING.md also documents the readiness states (D12) and migrations (D9), because P1-11 and P1-12 name that file.
- `scripts/` was added to the mypy paths. Ruff rules S603 and S607 are off for that folder only, because the script starts `uv` with fixed arguments.
- Author emails in the Git history are not secrets and are not in scope for the scan.

## Toward the gates

This step **closes no gate**. Rows quoted from docs/PHASE_GATES.md. All evidence has kind `fixture` and machine `home`.

| Gate | Shown here | Still open |
|---|---|---|
| P1-1: "Clean install works from the documented instructions on the home machine and in CI" | Instructions exist in README.md | Fresh clone (B5); CI |
| P1-2: "Backend builds; lint and type checks pass." | All pass; the wheel installs and imports in a clean environment (G4) | CI |
| P1-3: "Unit tests pass, with counts reported" | Unit 148 passed, contract 214 passed, 0 failed, 0 skipped | CI |
| P1-4: "CI fails when a deliberately broken unit test is introduced, and when a lint violation is introduced" | The workflow exists | Both failing runs (B5) |
| P1-6: "The contract format is language-neutral and versioned (`schema_version`)", with a documented error-code list | docs/CONTRACT.md, compared with the schema and the registry by a test | CI |
| P1-9: "Secrets are not committed or printed by tests" | 11 commits and the working tree scanned: 0 findings. A fake token is found | Scan in CI and on a fresh clone |
| P1-10: "Python version, package manager and lockfile are chosen and pinned" | The workflow pins uv, both actions, the runners and gitleaks | CI |
| P1-11: "Health/readiness conventions are documented in an engineering guide" | CONTRIBUTING.md | Owner's review |
| P1-12: "Migration discipline and local environment conventions are documented" | CONTRIBUTING.md | Owner's review |

## NOT RUN

CI on either runner; anything on Linux; a fresh clone; the two deliberately failing CI branches (B5); integration tests (none exist).

## Known gaps

1. The commits of the pinned actions are updated by hand.
2. The scan cannot read the commit that adds this file until that commit exists. CI scans it.
3. `poe verify-wheel` needs the package index or a filled uv cache.
4. `poe verify-wheel` checks the wheel that is in `dist/`. After a code change, build first.

## Recorded run

The output below was recorded after the implementation was staged and before it was committed. The throwaway copies were made from the staged tree. Two sentences of README.md about CI were reworded afterwards; code and tests did not change.

### Revision and staged implementation

```text
$ git rev-parse HEAD
8be5bea21b481f1b049fd98d193b9bed079c9e78
[exit code 0]
```

```text
$ git diff --cached --stat
 .github/workflows/ci.yml             | 105 ++++++++++++++++++++++++
 CONTRIBUTING.md                      |  98 +++++++++++++++++++++++
 README.md                            |  89 +++++++++++++++++++++
 docs/CONTRACT.md                     | 151 +++++++++++++++++++++++++++++++++++
 docs/PROJECT_STATUS.md               |   6 +-
 pyproject.toml                       |   6 +-
 scripts/verify_wheel.py              |  91 +++++++++++++++++++++
 tests/contract/test_contract_docs.py | 121 ++++++++++++++++++++++++++++
 8 files changed, 663 insertions(+), 4 deletions(-)
[exit code 0]
```

### poe check, build and wheel check

```text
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
rootdir: E:\driftwatch\driftwatch2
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

============================= 362 passed in 2.36s =============================
[exit code 0]
```

```text
$ uv run --locked pytest tests/contract/test_contract_docs.py -v
============================= test session starts =============================
platform win32 -- Python 3.14.11, pytest-9.2.0, pluggy-1.7.0 -- E:\driftwatch\driftwatch2\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: E:\driftwatch\driftwatch2
configfile: pyproject.toml
collecting ... collected 5 items

tests/contract/test_contract_docs.py::test_error_table_matches_the_registry PASSED [ 20%]
tests/contract/test_contract_docs.py::test_field_table_matches_the_schema PASSED [ 40%]
tests/contract/test_contract_docs.py::test_field_rules_state_the_values_and_lengths_of_the_schema PASSED [ 60%]
tests/contract/test_contract_docs.py::test_attribute_limits_match_the_schema PASSED [ 80%]
tests/contract/test_contract_docs.py::test_failure_table_names_every_active_code_and_no_other PASSED [100%]

============================== 5 passed in 0.15s ==============================
[exit code 0]
```

```text
$ uv build --all-packages
[driftwatch-core] Building source distribution...
[driftwatch-core] Building wheel from source distribution...
Successfully built dist\driftwatch_core-0.1.0.tar.gz
Successfully built dist\driftwatch_core-0.1.0-py3-none-any.whl
[exit code 0]
```

```text
$ uv run --locked poe verify-wheel
Poe => python scripts/verify_wheel.py
imported: driftwatch_core.errors, driftwatch_core.events, driftwatch_core.log_config, driftwatch_core.settings, driftwatch_core.validation
contract files: event schema valid, 17 error codes
verify-wheel: driftwatch_core-0.1.0-py3-none-any.whl passed
[exit code 0]
```

### Secret scan of this repository

```text
$ gitleaks version
8.30.1
[exit code 0]
```

```text
$ git rev-list --all --count
11
[exit code 0]
```

```text
$ gitleaks git --redact --no-banner --no-color .
6:55PM INF 11 commits scanned.
6:55PM INF scanned ~608622 bytes (608.62 KB) in 362ms
6:55PM INF no leaks found
[exit code 0]
```

```text
$ gitleaks dir --redact --no-banner --no-color .
6:55PM INF scanned ~30281940 bytes (30.28 MB) in 971ms
6:55PM INF no leaks found
[exit code 0]
```

### Dependencies unchanged

```text
$ git diff --stat 880e389 -- uv.lock packages/core/pyproject.toml
[exit code 0]
```

### Deliberate failure (a): a contract file is excluded from the wheel (throwaway copy)

```text
$ uv run --quiet --locked poe build && uv run --locked poe verify-wheel
Poe => uv build --all-packages
[driftwatch-core] Building source distribution...
[driftwatch-core] Building wheel from source distribution...
Successfully built dist\driftwatch_core-0.1.0.tar.gz
Successfully built dist\driftwatch_core-0.1.0-py3-none-any.whl
Poe => python scripts/verify_wheel.py
imported: driftwatch_core.errors, driftwatch_core.events, driftwatch_core.log_config, driftwatch_core.settings, driftwatch_core.validation
contract files: event schema valid, 17 error codes
verify-wheel: driftwatch_core-0.1.0-py3-none-any.whl passed
[exit code 0]
```

```text
$ printf '\n[tool.uv.build-backend]\nwheel-exclude = ["v1.json"]\n' >> packages/core/pyproject.toml && tail -n 2 packages/core/pyproject.toml
[tool.uv.build-backend]
wheel-exclude = ["v1.json"]
[exit code 0]
```

```text
$ uv build --quiet --all-packages && uv run --locked poe verify-wheel
   Building driftwatch-core @ file:///%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b4-a/packages/core
      Built driftwatch-core @ file:///%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b4-a/packages/core
Uninstalled 1 package in 3ms
Installed 1 package in 10ms
Poe => python scripts/verify_wheel.py
contract file missing from the wheel: contracts/errors/v1.json
verify-wheel: FAILED at: python.exe -I verify_wheel.py (exit code 1)
[exit code 1]
```

### Deliberate failure (b): one error-code row is edited (throwaway copy)

```text
$ uv run --quiet --locked pytest tests/contract/test_contract_docs.py -q
.....                                                                    [100%]
5 passed in 0.97s
[exit code 0]
```

```text
$ sed -i 's/^| `rate_limited` | 429 | yes/| `rate_limited` | 429 | no/' docs/CONTRACT.md && grep -n '^| .rate_limited' docs/CONTRACT.md
122:| `rate_limited` | 429 | no | api | reserved | 2 | The rate limit was exceeded |
[exit code 0]
```

```text
$ uv run --locked pytest tests/contract/test_contract_docs.py -q --tb=no
F....                                                                    [100%]
=========================== short test summary info ===========================
FAILED tests/contract/test_contract_docs.py::test_error_table_matches_the_registry
1 failed, 4 passed in 0.41s
[exit code 1]
```

### Deliberate failure (c): gitleaks finds a fake token (throwaway repository)

```text
$ bash '%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/canary.sh' '%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b4-canary'
6:55PM INF 1 commits scanned.
6:55PM INF scanned ~51 bytes (51 bytes) in 325ms
6:55PM WRN leaks found: 1
gitleaks git exit code: 1
6:55PM INF scanned ~52 bytes (52 bytes) in 13.5ms
6:55PM WRN leaks found: 1
gitleaks dir exit code: 1
throwaway repository deleted
[exit code 0]
```

### Real tree unchanged and passing

```text
$ git diff --stat
[exit code 0]
```

```text
$ test "$(git write-tree)" = 06d894990604d253856105cce9999cf350b341c5 && echo 'staged tree unchanged'
staged tree unchanged
[exit code 0]
```

```text
$ uv run --locked pytest -q
........................................................................ [ 19%]
........................................................................ [ 39%]
........................................................................ [ 59%]
........................................................................ [ 79%]
........................................................................ [ 99%]
..                                                                       [100%]
362 passed in 2.30s
[exit code 0]
```

## After the push (2026-12-20)

### Decision and push

The owner decided that the repository stays public for now. Before the push, the 18 files added or changed in B3 and B4 were checked: 0 email addresses, user names, host names and token-like strings. 5 lines matched the pattern for a local absolute path: 4 real ones (the project folder, with no user name; 3 in this file, 1 in step-B3.md, which was already public) and 1 regular expression. The step stopped and reported this. Both commits were then found on origin at `d380b16`; the assistant did not push them. `main` stayed at `4f9d513`.

### Run

Read from GitHub's public API without a credential. Run `50631940101`, workflow `ci`, event `push`, commit `d380b16`, attempt 1: **success**, from 13:34:38Z to 13:35:13Z (35 s).
<https://github.com/dhrv9023/driftwatch2/actions/runs/50631940101>

| Job | Runner | Conclusion | Duration |
|---|---|---|---|
| `checks (linux)` | `ubuntu-26.04` | success | 15 s |
| `checks (windows)` | `windows-2025` | success | 31 s |
| `secret-scan (linux)` | `ubuntu-26.04` | success | 5 s |
| `secret-scan (windows)` | `windows-2025` | success | 16 s |

Every step of every job concluded `success`; no job failed and there were no annotations. **Job logs could not be read** (HTTP 403 without a login), so test counts, tool versions and scanned-commit counts from CI are NOT READ.

### The three open questions

| Question | Answer | Basis |
|---|---|---|
| Did the Windows checkout keep the JSON files LF, and did the format check pass? | The format check passed, as part of the successful `poe check` step. Line endings on the runner were **not observed** | Step conclusion. A local clone with `core.autocrlf=true` gave `w/lf` for all 6 JSON files and `w/crlf` for README.md |
| Did Linux show a case-sensitivity or path failure? | No step failed on Linux, including tests, build and wheel check | Step conclusions |
| How long did a run take, and how many commits did the scan cover? | 35 s. The number of commits was **not read**; 12 are reachable from the remote branches and tags | Run timestamps; `git rev-list --count --remotes=origin --tags` locally |

### Gate rows after CI

No gate is closed.

| Gate | Now also shown | Still open |
|---|---|---|
| P1-1 | Fresh checkout, locked sync, checks and wheel check succeeded on both runners | Fresh clone following the documented instructions (B5) |
| P1-2 | Lint, types, build and clean wheel install succeeded on both | Owner's closeout |
| P1-3 | The test step succeeded on both | Counts from CI (in the logs) |
| P1-4 | A passing baseline exists | The two failing runs (B5) |
| P1-5, P1-6, P1-7, P1-8 | Their tests ran in the successful `poe check` on both | Owner's closeout |
| P1-9 | Both scan jobs succeeded | Commit count from the log; fresh clone (B5) |
| P1-10 | The locked sync succeeded with the pinned uv | Owner's closeout |
| P1-11, P1-12 | Nothing: CI does not review documents | Owner's review |

### Known gap added

Evidence files show the project folder path in pytest output (step-B2.md to step-B4.md). Later evidence replaces it with `<repo>`.

## Correction note (added 2026-12-20, after the independent audit)

"Known gap added" above names step-B2.md to step-B4.md as the files that show the project folder path. step-B1.md shows it too. The text above is left as written.
