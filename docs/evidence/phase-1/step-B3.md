# Phase 1, step B3: settings and logging

- **Date:** 2026-12-20 (machine local date, +05:30)
- **Machine:** `home` (fingerprint: [environment.md](environment.md))
- **Branch:** `phase-1/foundation`

## Settings inventory

Written before the implementation (gate protocol rule 5). Decisions and rejected alternatives: ADR-0017, second addendum.

| Name | Type | Default | Rule | Source |
|---|---|---|---|---|
| `DRIFTWATCH_ENVIRONMENT` | string | `development` | `development`, `test` or `production` | Owner, B3 decision 1 |
| `DRIFTWATCH_CAPTURE_ALLOWLIST` | JSON list of project_ids | `[]` | Each entry matches the contract's `project_id` pattern; duplicates collapse; one bad entry fails startup; an empty string is invalid | Owner, B3 decision 1; ADR-0017 G5; ADR-0001 |
| `DRIFTWATCH_LOG_LEVEL` | string | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` | Owner, B3 decision 1 |
| `DRIFTWATCH_LOG_FORMAT` | string | `json` | `json` or `console` | Owner, B3 decision 1 |

Values are case-sensitive. The plan and docs/PRODUCT_REQUIREMENTS.md (F-02) name typed settings but list no further Phase 1 setting, so none was added.

## Pre-flight (before any change)

| Item | Result |
|---|---|
| Hardware matches the home laptop (Ryzen 5 8645HS, RTX 2050, 15.2 GB) | PASS |
| Branch `phase-1/foundation`, clean, `HEAD` = origin = `0314ae5` | PASS |
| `main` = `origin/main` = `4f9d513` | PASS |
| Contract 1.0 unreleased: the only tag, `phase-0-complete` at `bdfc136`, predates the schema | PASS |
| `poe check` before any change: 210 passed | PASS |
| `.gitignore` ignores `.env` and `.env.*` but not `.env.example` | PASS, no change needed |

Paths: the plan names `settings.py`, `logging.py` and `.env.example`. `log_config.py` and `test_log_config.py` replace the plan's logging names, as the owner instructed.

## TBD register

No open row covered settings or logging, so none was closed. One Phase 2 row was added: the nesting-depth cap together with the request body-size limit. "Redaction patterns" stays open for Phase 3.

## Implementation

- **Commits:** decisions `829480f`; the implementation is the commit that contains this section.
- **Kind:** `fixture`. Format, lint, type, build and line-ending results are static checks (ADR-0017 G8).

### What is and is not logged for an exception

| Logged | Not logged |
|---|---|
| Exception type; file, line and function of each frame; the same for causes and group members | Message, notes, local variables, source lines, `stack_info` |

Tests put separate canaries in the message, in a local variable and in a note. None appears, in either format, from structlog or from the standard library.

### `source_id` (owner answer on B2)

Checked through the validator with lengths 0, 1, 128 and 129 in `citations`, `retrieved_passages` and `documents`: 1 and 128 are valid; 0 and 129 give `invalid_value`. No contract file was changed.

### Failed runs during development

| Failure | Cause | Correction |
|---|---|---|
| First run of the new tests: 2 failed, 141 passed. An unprefixed `OTHER=1` in `.env` stopped startup; an unknown prefixed name gave the wrong reason | A fault in `settings.py`: by default the pydantic-settings `.env` source also returns names that are not settings | Source set to `only_existing`; the tests were not changed |
| ruff E501 in the same run | A 101-character docstring | Shortened |
| Found by a manual probe, not by a test: a malformed `.env` line (missing `=`, unclosed quote) was skipped with only a warning, so the default applied; `NAME:value` would have shown the value as part of the name | python-dotenv skips lines that it cannot parse | Both are now errors that show the setting name only; 5 tests added |

## Toward the gates

This step **closes no gate**. Rows quoted from docs/PHASE_GATES.md:

> P1-7: Typed settings validate on startup; **content capture defaults to off**

> P1-8: Structured logging carries correlation IDs and redacts secrets

> P1-9: Secrets are not committed or printed by tests

| Gate | Shown here (kind `fixture`) | Still open |
|---|---|---|
| P1-7 | Default-off test; every invalid value rejected from both sources; unknown names rejected | CI and Linux |
| P1-8 | Bound `request_id` and `trace_id` appear in structlog and standard-library records; canaries never appear | CI and Linux |
| P1-9 | `.env.example` holds defaults only, checked by a test | Secret scan (B4) |
| P1-2, P1-3 | Lint, types and build pass (static check). Unit 148 passed, contract 209 passed, 0 failed, 0 skipped | Clean wheel install (B5); CI |

## NOT RUN

CI and anything on Linux, including its case-sensitive environment names; a fresh clone; installation of the wheel; secret scan (gitleaks is not installed); integration tests (none exist).

## Known gaps

1. **Redaction knows keys, not content.** A secret inside a message string, or under another key, is logged. Value patterns are TBD (Phase 3).
2. **Token counts are redacted** in logs, because `input_tokens` contains `token`.
3. **Other output paths.** A library that attaches its own handler to its own logger, an uncaught exception printed by Python and `print` do not pass through this pipeline.
4. **Frame paths** are absolute, so a log with an exception shows local folder names.
5. **Any other `DRIFTWATCH_` variable** stops startup, including one injected by deployment tooling.
6. **A repeated name in `.env`:** the last one wins and the earlier one is not checked.

## Line endings before the change

```text
$ git ls-files --eol | grep json
i/lf    w/lf    attr/text=auto        	packages/core/src/driftwatch_core/contracts/errors/v1.json
i/lf    w/lf    attr/text=auto        	packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json
i/lf    w/lf    attr/text=auto        	tests/contract/fixtures/base_event.json
i/lf    w/lf    attr/text=auto        	tests/contract/fixtures/boundary.json
i/lf    w/lf    attr/text=auto        	tests/contract/fixtures/invalid.json
i/lf    w/lf    attr/text=auto        	tests/contract/fixtures/valid.json
```

## Recorded run

`poe check` before any change in this step: 210 passed, exit code 0. The output below was recorded after the implementation was staged and before it was committed. The throwaway copies were made from the staged tree (`git write-tree`), which is the tree that was then committed, so that this file could be part of the same commit. In proof (a) the remaining match for `"password"` is a code comment; that copy also held a `.env` with an invalid value, to show that the tests do not read it.

### Revision and staged implementation

```text
$ git rev-parse HEAD
829480fcc41a5c60213a1c55ce56fdd7f82e2307
[exit code 0]
```

```text
$ git diff --cached --stat
 .env.example                                    |  16 ++
 .gitattributes                                  |   2 +
 packages/core/src/driftwatch_core/log_config.py | 182 ++++++++++++++
 packages/core/src/driftwatch_core/settings.py   | 132 ++++++++++
 tests/unit/test_log_config.py                   | 314 ++++++++++++++++++++++++
 tests/unit/test_settings.py                     | 264 ++++++++++++++++++++
 6 files changed, 910 insertions(+)
[exit code 0]
```

### poe check

```text
$ uv run --locked poe check
Poe => ruff format --check .
11 files already formatted
Poe => ruff check .
All checks passed!
Poe => mypy
Success: no issues found in 11 source files
Poe => pytest
============================= test session starts =============================
platform win32 -- Python 3.14.11, pytest-9.2.0, pluggy-1.7.0
rootdir: E:\driftwatch\driftwatch2
configfile: pyproject.toml
testpaths: tests
collected 357 items

tests\contract\test_error_registry.py ............                       [  3%]
tests\contract\test_event_contract.py .................................. [ 12%]
........................................................................ [ 33%]
........................................................................ [ 53%]
...................                                                      [ 58%]
tests\unit\test_log_config.py ....................................       [ 68%]
tests\unit\test_settings.py ............................................ [ 80%]
...................................................................      [ 99%]
tests\unit\test_smoke.py .                                               [100%]

============================= 357 passed in 2.18s =============================
[exit code 0]
```

### New tests alone

```text
$ uv run --locked pytest tests/unit/test_settings.py tests/unit/test_log_config.py -q
........................................................................ [ 48%]
........................................................................ [ 97%]
...                                                                      [100%]
147 passed in 1.25s
[exit code 0]
```

### Isolation from the real environment

```text
$ DRIFTWATCH_LOG_LEVEL=NOT_A_LEVEL DRIFTWATCH_TYPO=1 uv run --locked pytest -q
........................................................................ [ 20%]
........................................................................ [ 40%]
........................................................................ [ 60%]
........................................................................ [ 80%]
.....................................................................    [100%]
357 passed in 2.25s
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

```text
$ uv run --locked python -m zipfile -l dist/driftwatch_core-*.whl | grep -E 'settings|log_config|json'
driftwatch_core/contracts/errors/v1.json       1980-01-01 00:00:00         4430
driftwatch_core/contracts/events/1.0/event.schema.json 1980-01-01 00:00:00         6446
driftwatch_core/log_config.py                  1980-01-01 00:00:00         6818
driftwatch_core/settings.py                    1980-01-01 00:00:00         5088
[exit code 0]
```

### Line endings after the change

```text
$ git ls-files --eol -- '*.json'
i/lf    w/lf    attr/text eol=lf      	packages/core/src/driftwatch_core/contracts/errors/v1.json
i/lf    w/lf    attr/text eol=lf      	packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json
i/lf    w/lf    attr/text eol=lf      	tests/contract/fixtures/base_event.json
i/lf    w/lf    attr/text eol=lf      	tests/contract/fixtures/boundary.json
i/lf    w/lf    attr/text eol=lf      	tests/contract/fixtures/invalid.json
i/lf    w/lf    attr/text eol=lf      	tests/contract/fixtures/valid.json
[exit code 0]
```

```text
$ git diff --cached --stat -- '*.json'
[exit code 0]
```

```text
$ git status --porcelain
A  .env.example
M  .gitattributes
 M docs/PROJECT_STATUS.md
A  packages/core/src/driftwatch_core/log_config.py
A  packages/core/src/driftwatch_core/settings.py
A  tests/unit/test_log_config.py
A  tests/unit/test_settings.py
[exit code 0]
```

### Dependencies unchanged

```text
$ git diff --cached --stat -- pyproject.toml packages/core/pyproject.toml uv.lock
[exit code 0]
```

### Deliberate failure (a): one denylist key removed (throwaway copy)

```text
$ printf 'DRIFTWATCH_LOG_LEVEL=NOT_A_LEVEL\n' > .env && uv run --locked pytest -q
Using CPython 3.14.11
Creating virtual environment at: .venv
   Building driftwatch-core @ file:///%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b3-a/packages/core
      Built driftwatch-core @ file:///%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b3-a/packages/core
Installed 29 packages in 1.02s
........................................................................ [ 20%]
........................................................................ [ 40%]
........................................................................ [ 60%]
........................................................................ [ 80%]
.....................................................................    [100%]
357 passed in 3.44s
[exit code 0]
```

```text
$ sed -i '/^    "password",$/d' packages/core/src/driftwatch_core/log_config.py && grep -c '"password"' packages/core/src/driftwatch_core/log_config.py
1
[exit code 0]
```

```text
$ uv run --locked pytest tests/unit -q --tb=no
..F....F......FF.......F.F.............................................. [ 48%]
........................................................................ [ 97%]
....                                                                     [100%]
=========================== short test summary info ===========================
FAILED tests/unit/test_log_config.py::test_console_format - AssertionError: a...
FAILED tests/unit/test_log_config.py::test_the_denylist_is_the_approved_one
FAILED tests/unit/test_log_config.py::test_denied_keys_are_redacted_at_any_depth[password]
FAILED tests/unit/test_log_config.py::test_denied_keys_are_redacted_at_any_depth[DB_PASSWORD]
FAILED tests/unit/test_log_config.py::test_bound_and_context_values_are_redacted
FAILED tests/unit/test_log_config.py::test_the_caller_s_data_is_not_modified
6 failed, 142 passed in 1.34s
[exit code 1]
```

### Deliberate failure (b): the configuration error includes the value (throwaway copy)

```text
$ uv run --locked pytest tests/unit -q
Using CPython 3.14.11
Creating virtual environment at: .venv
   Building driftwatch-core @ file:///%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b3-b/packages/core
      Built driftwatch-core @ file:///%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b3-b/packages/core
Installed 29 packages in 998ms
........................................................................ [ 48%]
........................................................................ [ 97%]
....                                                                     [100%]
148 passed in 2.91s
[exit code 0]
```

```text
$ sed -i -e 's/detail\["msg"\])/detail["msg"] + repr(detail["input"]))/' -e 's/include_input=False/include_input=True/' packages/core/src/driftwatch_core/settings.py && grep -nE 'detail\[|include_input' packages/core/src/driftwatch_core/settings.py
96:            (f"{ENV_PREFIX}{detail['loc'][0]}".upper(), detail["msg"] + repr(detail["input"]))
98:                include_url=False, include_context=False, include_input=True
[exit code 0]
```

```text
$ uv run --locked pytest tests/unit -q --tb=no
........................................................................ [ 48%]
...................................................FFFF.FFFF.FFFF.FFFF.. [ 97%]
....                                                                     [100%]
=========================== short test summary info ===========================
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[{}-DRIFTWATCH_ENVIRONMENT]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[{}-DRIFTWATCH_CAPTURE_ALLOWLIST]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[{}-DRIFTWATCH_LOG_LEVEL]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[{}-DRIFTWATCH_LOG_FORMAT]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[["{}!"]-DRIFTWATCH_ENVIRONMENT]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[["{}!"]-DRIFTWATCH_CAPTURE_ALLOWLIST]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[["{}!"]-DRIFTWATCH_LOG_LEVEL]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[["{}!"]-DRIFTWATCH_LOG_FORMAT]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[["{}-DRIFTWATCH_ENVIRONMENT]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[["{}-DRIFTWATCH_CAPTURE_ALLOWLIST]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[["{}-DRIFTWATCH_LOG_LEVEL]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[["{}-DRIFTWATCH_LOG_FORMAT]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[{{"{}": 1}}-DRIFTWATCH_ENVIRONMENT]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[{{"{}": 1}}-DRIFTWATCH_CAPTURE_ALLOWLIST]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[{{"{}": 1}}-DRIFTWATCH_LOG_LEVEL]
FAILED tests/unit/test_settings.py::test_an_error_never_contains_the_value[{{"{}": 1}}-DRIFTWATCH_LOG_FORMAT]
16 failed, 132 passed in 1.49s
[exit code 1]
```

### Real tree unchanged and passing

```text
$ git diff --stat -- packages tests .env.example .gitattributes
[exit code 0]
```

```text
$ test "$(git write-tree)" = 98c5a868ac6b7de7af31e7904843aceaa3f47aee && echo 'staged tree unchanged'
staged tree unchanged
[exit code 0]
```

```text
$ uv run --locked pytest -q
........................................................................ [ 20%]
........................................................................ [ 40%]
........................................................................ [ 60%]
........................................................................ [ 80%]
.....................................................................    [100%]
357 passed in 2.20s
[exit code 0]
```

## Correction note (added 2026-12-20, after the independent audit)

The "Recorded run" section says that the staged tree (`98c5a868…`) "is the tree that was then committed". That is wrong. The tree of the commit, `880e389`, is `3c0316b5…`. A committed tree that contains this file cannot be the tree that this file names. The text above is left as written. The recorded results were not re-run for this note.
