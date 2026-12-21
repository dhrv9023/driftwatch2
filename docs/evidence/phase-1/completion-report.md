# DriftWatch: Phase 1 Completion Report

- **Format:** roadmap section 5; evidence fields of PHASE_GATES section 1.1.
- **Date (UTC):** 2026-12-21.
- **Audited head:** `f98de1a665aa7d0765c185b14263ff1b36dbb593`, branch `phase-1/foundation`. The commit that adds this report changes documents and saved outputs only.
- **Machines:** `home` for every local command ([environment.md](environment.md)); `ci` for the run results read from GitHub's public API.
- **Kind:** `fixture`; format, lint, type, build, scan, repository and documentation checks are static checks (ADR-0017 G8). There is no `stub` or `live-model` result.
- **Author:** Claude, which also wrote the code. **This is not an independent validation.**
- **Gates:** none is closed. Closing them is the owner's decision.

## 1. Verdict

**PASS WITH LIMITATIONS (proposed by the author; not a gate closure).**

Ten gates have supporting evidence and two (P1-11, P1-12) wait for the owner's review. The last remediation (N1 to N6) has not been audited by anyone, and the limits of section 9 remain.

## 2. Scope implemented

A uv workspace with one package, `driftwatch-core`: the versioned event contract and error-code registry, a Python validator and typed views, typed settings, structured logging with redaction, unit and contract tests, a wheel check, a CI workflow for Linux and Windows with a secret scan, and the related documents.

## 3. Files added and changed

Against `main` (`4f9d513`): 43 files, 11010 insertions, 23 deletions. The full list, and the list for this step (against `6acb5c2`: 7 files), are in [outputs/git-history.txt](outputs/git-history.txt). This report and `outputs/` are added on top.

| Area | Paths |
|---|---|
| Package | `packages/core/` |
| Tests | `tests/unit/`, `tests/contract/` |
| Tooling and CI | `pyproject.toml`, `uv.lock`, `.python-version`, `.env.example`, `.gitattributes`, `scripts/verify_wheel.py`, `.github/workflows/ci.yml` |
| Documents | `README.md`, `CONTRIBUTING.md`, `docs/` |

## 4. Architecture decisions and deviations since the plan

The approved plan is not in the repository. Decisions and deviations are in [ADR-0017](../../ADR/0017-phase-1-engineering-decisions.md):

| Where | Subject |
|---|---|
| D1 to D13, G1 to G8 | Toolchain, contract, settings, logging, CI, layout and the scope of Phase 1 |
| Addendum (first) | Error codes and contract rules |
| Second | Settings and logging |
| Third; note of 2026-12-20 | CI, secret scan; repository visibility, deviations and history |
| Fourth | CI split, failing-CI proofs, fresh clone |
| Fifth | Remediation of the independent audit |
| Sixth | `source_id` characters and follow-ups |
| Seventh | F11 closed by owner attestation |
| Eighth | Findings of the closing self-audit (N1 to N11 and three mutations) |

Deferred out of Phase 1: domain types for evaluations, alerts and release decisions (G3); the integration test harness (fifth addendum).

Deviations in the last step:

1. In console format a caller's field `stack` is renamed to `stack_field`, as `exception` is to `exception_field`. N5 named `exception` only; `stack` had the same fault.
2. The first test written for the `site-packages/` marker (N6) did not fail when the marker was removed. Inside a virtual environment the `platstdlib` folder already contains `site-packages`, so the path shortens the same way. It was replaced by a test with a package outside the environment. This is also why the self-audit's mutation survived.
3. The outputs were captured twice. The first capture's byte-order-mark probe used an invalid setting value; the whole capture was repeated with the probe corrected.

## 5. Exact commands executed

The command log. Each output file holds the command, its exit code, the UTC time, the revision and the real output. The capture ran in a fresh clone in a new folder outside any user profile, with its own uv cache, Python installation and temporary folder. One mechanical substitution was applied by the capture script, stated in each file header: **every occurrence of the capture folder path (either slash, any case) is written as `<capture>`.** No file was edited by hand.

`kill_proofs.py`, `encoding_rule.py` and `ci_fetch.py` are capture scripts, saved as `outputs/*.py.txt`. Long commands are cut here; the output files hold them in full.

| Item | Command | Exit | UTC | Revision | Output |
|---|---|---|---|---|---|
| E01 | `git clone https://github.com/dhrv9023/driftwatch2.git` | 0 | 2026-12-21T14:16:32Z | `4f9d513` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E02 | `git switch phase-1/foundation` | 0 | 2026-12-21T14:16:34Z | `f98de1a` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E03 | `git status --short --branch` | 0 | 2026-12-21T14:16:34Z | `f98de1a` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E04 | `uv --version` | 0 | 2026-12-21T14:16:36Z | `f98de1a` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E05 | `uv sync --locked --all-packages` | 0 | 2026-12-21T14:16:36Z | `f98de1a` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E06 | `uv run --locked poe check` | 0 | 2026-12-21T14:16:59Z | `f98de1a` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E07 | `uv run --locked poe build` | 0 | 2026-12-21T14:17:19Z | `f98de1a` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E08 | `uv run --locked poe verify-wheel` | 0 | 2026-12-21T14:17:19Z | `f98de1a` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E09 | `git status --short` | 0 | 2026-12-21T14:17:23Z | `f98de1a` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E10 | `uv run --locked poe format-check` | 0 | 2026-12-21T14:17:23Z | `f98de1a` | [outputs/format-check.txt](outputs/format-check.txt) |
| E11 | `uv run --locked poe lint` | 0 | 2026-12-21T14:17:23Z | `f98de1a` | [outputs/lint.txt](outputs/lint.txt) |
| E12 | `uv run --locked poe types` | 0 | 2026-12-21T14:17:24Z | `f98de1a` | [outputs/type-check.txt](outputs/type-check.txt) |
| E13 | `uv run --locked poe test` | 0 | 2026-12-21T14:17:24Z | `f98de1a` | [outputs/tests.txt](outputs/tests.txt) |
| E14 | `uv run --locked pytest tests/contract -q` | 0 | 2026-12-21T14:17:33Z | `f98de1a` | [outputs/tests.txt](outputs/tests.txt) |
| E15 | `uv run --locked pytest tests/unit -q` | 0 | 2026-12-21T14:17:40Z | `f98de1a` | [outputs/tests.txt](outputs/tests.txt) |
| E16 | `uv run --locked pytest tests/contract/test_event_contract.py -q` | 0 | 2026-12-21T14:17:41Z | `f98de1a` | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E17 | `uv run --locked pytest tests/contract/test_error_registry.py tests/contract/test_contra...` | 0 | 2026-12-21T14:17:48Z | `f98de1a` | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E18 | `uv run --locked pytest tests/unit/test_settings.py -q` | 0 | 2026-12-21T14:17:50Z | `f98de1a` | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E19 | `uv run --locked pytest tests/unit/test_log_config.py -q` | 0 | 2026-12-21T14:17:51Z | `f98de1a` | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E20 | `uv build --all-packages` | 0 | 2026-12-21T14:17:53Z | `f98de1a` | [outputs/build.txt](outputs/build.txt) |
| E21 | `uv run --locked poe verify-wheel` | 0 | 2026-12-21T14:17:53Z | `f98de1a` | [outputs/verify-wheel.txt](outputs/verify-wheel.txt) |
| E22 | `gitleaks version` | 0 | 2026-12-21T14:16:34Z | `f98de1a` | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E23 | `git rev-list --all --count` | 0 | 2026-12-21T14:16:35Z | `f98de1a` | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E24 | `gitleaks git --redact --no-banner --no-color .` | 0 | 2026-12-21T14:16:35Z | `f98de1a` | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E25 | `gitleaks dir --redact --no-banner --no-color .` | 0 | 2026-12-21T14:16:35Z | `f98de1a` | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E26 | `git show HEAD:.python-version` | 0 | 2026-12-21T14:17:54Z | `f98de1a` | [outputs/static.txt](outputs/static.txt) |
| E27 | `uv lock --check` | 0 | 2026-12-21T14:17:54Z | `f98de1a` | [outputs/static.txt](outputs/static.txt) |
| E28 | `git grep -n -E python\|uv_build\|required-version\|== HEAD -- pyproject.toml packages/core...` | 0 | 2026-12-21T14:17:54Z | `f98de1a` | [outputs/static.txt](outputs/static.txt) |
| E29 | `git ls-files --eol -- packages/core/src/driftwatch_core/contracts` | 0 | 2026-12-21T14:17:54Z | `f98de1a` | [outputs/static.txt](outputs/static.txt) |
| E30 | `git show HEAD:.env.example` | 0 | 2026-12-21T14:17:54Z | `f98de1a` | [outputs/static.txt](outputs/static.txt) |
| E31 | `git grep -n -E "^#{2,3} \|ready\|degraded\|503" HEAD -- CONTRIBUTING.md` | 0 | 2026-12-21T14:17:54Z | `f98de1a` | [outputs/static.txt](outputs/static.txt) |
| E32 | `uv sync --locked --all-packages -q` | 0 | 2026-12-21T14:17:55Z | `f98de1a` | [outputs/kill-proofs.txt](outputs/kill-proofs.txt) |
| E33 | `uv run --locked python <capture>\kill_proofs.py <capture>\killcopy` | 0 | 2026-12-21T14:17:55Z | `f98de1a` | [outputs/kill-proofs.txt](outputs/kill-proofs.txt) |
| E34 | `uv run --locked python <capture>\encoding_rule.py <capture>\killcopy` | 0 | 2026-12-21T14:18:31Z | `f98de1a` | [outputs/encoding-rule.txt](outputs/encoding-rule.txt) |
| E35 | `git log --oneline 4f9d513..HEAD` | 0 | 2026-12-21T14:17:55Z | `f98de1a` | [outputs/git-history.txt](outputs/git-history.txt) |
| E36 | `git diff --stat 4f9d513..HEAD` | 0 | 2026-12-21T14:17:55Z | `f98de1a` | [outputs/git-history.txt](outputs/git-history.txt) |
| E37 | `git diff --stat 6acb5c2..HEAD` | 0 | 2026-12-21T14:17:55Z | `f98de1a` | [outputs/git-history.txt](outputs/git-history.txt) |
| E38 | `python -I -B ci_fetch.py.txt ci-runs.json 6acb5c2853ab2a926d03c395d3f25f209dd627a6 466e...` | 0 | 2026-12-21T14:19:33Z | `f98de1a` | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |
| E39 | `python -I -B ci_fetch.py.txt ci-proof-runs.json 60ac600f7b2b0151035ff92aa9dd2d425ca7473...` | 0 | 2026-12-21T14:19:38Z | `f98de1a` | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

## 6. Test results with counts

At `f98de1a`, on `home`: **914 passed, 0 failed, 0 skipped** (522 contract, 392 unit). See [outputs/tests.txt](outputs/tests.txt).

| Revision | Contract | Unit | Total |
|---|---|---|---|
| `6acb5c2` and `466ee23` | 522 | 256 | 778 |
| `f98de1a` | 522 | 392 | 914 |

CI test counts are unread.

## 7. Build, type and lint results

At `f98de1a`, all exit 0: format check (13 files), lint ("All checks passed!"), mypy strict (13 source files, no issues), `uv build --all-packages` (sdist and wheel), `verify-wheel` (imports, schema and 17 error codes from the installed wheel).

CI, from [outputs/ci-runs.json](outputs/ci-runs.json): runs 50654345640 (`6acb5c2`), 50817260278 (`466ee23`) and 50818707448 (`f98de1a`), each `success` with both `checks` and both `secret-scan` jobs. The run for the commit that adds this report is not recorded in it.

## 8. Manual validation performed

- The README's "Getting the code" and "Set up" commands, run in order on a fresh clone ([outputs/fresh-clone.txt](outputs/fresh-clone.txt)). Run by the capture script, not typed by a person.
- Reading of the diff of this step before commit.
- A search of the new files and lines for personal data: email addresses, user, host and author names, user-profile or home paths, local project paths, token-like strings. No screenshot or recording exists.

## 9. Known gaps, risks and accepted limits

Known gaps:

1. **The byte-order-mark rule of the `.env` cross-check is untested.** With `utf-8` in place of `utf-8-sig` in `_unparsed_names`, all 914 tests pass, and a `.env` file with a byte order mark and an unparsable first line then loads silently with the default ([outputs/encoding-rule.txt](outputs/encoding-rule.txt)). The code at head refuses that file. Not fixed: `settings.py` and its tests were outside this step's authorisation.
2. The step files `step-B*.md` and `step-D.md` do not follow section 1.1 in full (N7). They are not rewritten.
3. `step-B2.md` to `step-B4.md` hold local project folder paths, and earlier commit messages and authors carry email-shaped text. History clean-up is deferred by owner decision (TBD register).
4. Linux is covered only by CI. The `office` machine was not used.

Accepted or recorded limits of logging and the contract:

- Redaction knows key names only. Text inside a message string, `(name, value)` pair lists and JSON held in a string are not recognised.
- Matching on parts over-redacts some names, for example `fields_name`; accepted as failing safe.
- A subclass of a number type that defines its own text form is formatted with it.
- A `str` subclass used as a field value is not recognised.
- Individual strings have no length limit. The 100-entry cap does not apply to top-level keyword fields; the budget of 10,000 values does (N11).
- An exception raised by an unusual caller object during formatting, other than a format or conversion error, is not caught.
- `print`, third-party handlers and uncaught exceptions bypass the redacting pipeline.
- An installed package has no project root, so its caller's files are logged by file name only.
- The `source_id` blocklist cannot exclude every look-alike blank character; other identifier fields accept the characters it refuses.

## 10. Closing self-audit: findings and outcomes

| ID | Outcome | Commit | Proof |
|---|---|---|---|
| N1 numbers as arguments | FIXED | `f98de1a` | kill proof |
| N2 `str` subclass argument, no test | FIXED (test) | `f98de1a` | kill proof |
| N3 camelCase and run-together names | FIXED | `f98de1a` | kill proof |
| N4 `_logger` through `extra=` | FIXED | `f98de1a` | kill proof |
| N5 caller field `exception` | FIXED | `f98de1a` | kill proof |
| N6 depth, frame cap, `site-packages` | FIXED (tests) | `f98de1a` | kill proof for each |
| N7 evidence format | RECORDED | `466ee23` | this report |
| N8 gate-matrix pointer | FIXED | `466ee23` | PROJECT_STATUS.md |
| N9 scope of the F11 attestation | RECORDED | `466ee23` | ADR-0017 eighth addendum |
| N10 handlers that bypass redaction | RECORDED | `466ee23` | TBD register |
| N11 top-level fields uncapped | RECORDED, accepted | `466ee23` | ADR-0017 eighth addendum |
| Mutation (a): event cleaning removed | untested behaviour; test added | `f98de1a` | kill proof |
| Mutation (b): `show_locals=True` | untested behaviour; test added | `f98de1a` | kill proof |
| Mutation (c): BOM rule of the settings source | redundant with python-dotenv; code kept | - | [outputs/encoding-rule.txt](outputs/encoding-rule.txt) |

The kill proofs, with the failing test names, are in [outputs/kill-proofs.txt](outputs/kill-proofs.txt).

## 11. NOT RUN

| Item | Reason |
|---|---|
| Reading CI job logs, so CI test counts and CI commit counts | No log was supplied; only the public API's run and job data was read |
| Linux, other than through CI | No Linux machine |
| Owner review of P1-11 and P1-12 | The owner's to do |
| Independent audit of this step's changes | Not yet done |
| Installing Git and uv from their official pages | Both were already installed |
| The `office` machine | Not used in Phase 1 |
| Any `stub` or `live-model` run | Phase 1 has no model or service |
| CI run for the commit that adds this report | It runs after the push; reported in conversation, not here |

## 12. TBD-register rows for later phases, from Phase 1 work

PHASE_GATES section 6. Phase 2: string size limits for content fields; JSON nesting-depth cap; exception hook for uncaught exceptions; integration test harness; cap on the number of validation errors; cap on log string length; exceptions from unusual caller objects; `print` and third-party handlers; one character policy for identifier-like fields. Phase 4: whether logs show token counts. Before the repository is linked from a resume or application, and no later than Phase 11A: history clean-up.

## 13. Gate matrix

"Supported" means that evidence exists. **No gate is closed.**

| ID | State | Evidence items | Still open |
|---|---|---|---|
| P1-1 | supported | E01, E02, E05, E06, E07, E08, E38 | Installing Git and uv from their official pages NOT RUN. The home machine already had both. Linux only through CI. |
| P1-2 | supported | E10, E11, E12, E20, E21, E38 | Owner's closeout. Frontend deferred (ADR-0013). |
| P1-3 | supported | E13, E14, E15, E38 | CI test counts not read (job logs not read). Owner's closeout. |
| P1-4 | supported | E39 | The two proof runs are from step B5, at `60ac600` and `1329bf9`, not at the audited head. The failed step is read from the job data; job logs not read. |
| P1-5 | supported | E16 | Owner's closeout. |
| P1-6 | supported | E17, E16, E29 | The approved plan's text is not in the repository; F11 was closed by owner attestation (ADR-0017, seventh addendum, clarified by the eighth). Contract 1.0 is unreleased until the Phase 1 tag. |
| P1-7 | supported | E18, E34 | One byte-order-mark rule is untested (known gap 1). Owner's closeout. |
| P1-8 | supported | E19, E33 | The accepted limits of section 9. The fixes of this step have not been audited by anyone else. |
| P1-9 | supported | E24, E25, E30, E38 | gitleaks finds known secret shapes only. CI job logs not read. |
| P1-10 | supported | E26, E27, E28, E05 | Decision record: ADR-0017 D1, D2; lockfile `uv.lock`. Owner's closeout. |
| P1-11 | open | E31 | Owner's review. The gate text says the HTTP mapping is TBD; ADR-0017 D12 fixed it (PHASE_GATES section 5). |
| P1-12 | open | E31 | Owner's review. |

## 14. Evidence per gate

### P1-1: supported

Gate text (verbatim): Clean install works from the documented instructions on the home machine and in CI

Evidence named by the gate: command log from a fresh checkout

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E01 | `git clone https://github.com/dhrv9023/driftwatch2.git` | 0 | not a test run | fixture (static check) | home | `4f9d513` | 2026-12-21T14:16:32Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E02 | `git switch phase-1/foundation` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:16:34Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E05 | `uv sync --locked --all-packages` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:16:36Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E06 | `uv run --locked poe check` | 0 | 914 passed, 0 skipped, 0 failed | fixture | home | `f98de1a` | 2026-12-21T14:16:59Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E07 | `uv run --locked poe build` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:19Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E08 | `uv run --locked poe verify-wheel` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:19Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E38 | `python -I -B ci_fetch.py.txt ci-runs.json 6acb5c2853ab2a926d03c395d3f25f209dd627a6 466e...` | 0 | 3 runs success, 12 jobs success | fixture | ci results, read on home | `f98de1a` | 2026-12-21T14:19:33Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

Still open: Installing Git and uv from their official pages NOT RUN. The home machine already had both. Linux only through CI.

### P1-2: supported

Gate text (verbatim): Backend builds; lint and type checks pass. The frontend build is deferred to Phase 10A (ADR-0013, Accepted 2026-12-18, which replaces the roadmap's Phase 1 frontend build and CI check 7)

Evidence named by the gate: lint/type output, exit codes

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E10 | `uv run --locked poe format-check` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:23Z | [outputs/format-check.txt](outputs/format-check.txt) |
| E11 | `uv run --locked poe lint` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:23Z | [outputs/lint.txt](outputs/lint.txt) |
| E12 | `uv run --locked poe types` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:24Z | [outputs/type-check.txt](outputs/type-check.txt) |
| E20 | `uv build --all-packages` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:53Z | [outputs/build.txt](outputs/build.txt) |
| E21 | `uv run --locked poe verify-wheel` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:53Z | [outputs/verify-wheel.txt](outputs/verify-wheel.txt) |
| E38 | `python -I -B ci_fetch.py.txt ci-runs.json 6acb5c2853ab2a926d03c395d3f25f209dd627a6 466e...` | 0 | 3 runs success, 12 jobs success | fixture | ci results, read on home | `f98de1a` | 2026-12-21T14:19:33Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

Still open: Owner's closeout. Frontend deferred (ADR-0013).

### P1-3: supported

Gate text (verbatim): Unit tests pass, with counts reported

Evidence named by the gate: test report

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E13 | `uv run --locked poe test` | 0 | 914 passed, 0 skipped, 0 failed | fixture | home | `f98de1a` | 2026-12-21T14:17:24Z | [outputs/tests.txt](outputs/tests.txt) |
| E14 | `uv run --locked pytest tests/contract -q` | 0 | 522 passed, 0 skipped, 0 failed | fixture | home | `f98de1a` | 2026-12-21T14:17:33Z | [outputs/tests.txt](outputs/tests.txt) |
| E15 | `uv run --locked pytest tests/unit -q` | 0 | 392 passed, 0 skipped, 0 failed | fixture | home | `f98de1a` | 2026-12-21T14:17:40Z | [outputs/tests.txt](outputs/tests.txt) |
| E38 | `python -I -B ci_fetch.py.txt ci-runs.json 6acb5c2853ab2a926d03c395d3f25f209dd627a6 466e...` | 0 | 3 runs success, 12 jobs success | fixture | ci results, read on home | `f98de1a` | 2026-12-21T14:19:33Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

Still open: CI test counts not read (job logs not read). Owner's closeout.

### P1-4: supported

Gate text (verbatim): CI fails when a deliberately broken unit test is introduced, and when a lint violation is introduced

Evidence named by the gate: links or logs of the two failing runs on a throwaway branch

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E39 | `python -I -B ci_fetch.py.txt ci-proof-runs.json 60ac600f7b2b0151035ff92aa9dd2d425ca7473...` | 0 | 2 runs failure as intended | fixture | ci results, read on home | `f98de1a` | 2026-12-21T14:19:38Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

Still open: The two proof runs are from step B5, at `60ac600` and `1329bf9`, not at the audited head. The failed step is read from the job data; job logs not read.

### P1-5: supported

Gate text (verbatim): Invalid event payloads are rejected by schema tests (missing required field, wrong type, unknown schema version, oversized attributes, content fields without capture setting)

Evidence named by the gate: contract test report

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E16 | `uv run --locked pytest tests/contract/test_event_contract.py -q` | 0 | 503 passed, 0 skipped, 0 failed | fixture | home | `f98de1a` | 2026-12-21T14:17:41Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |

Still open: Owner's closeout.

### P1-6: supported

Gate text (verbatim): The contract format is language-neutral and versioned (`schema_version`). **The documented, versioned error-code list is part of the API contract and is finalised in this phase. A "stable error code" is an entry in that list; a code is not renamed or reused within a contract version, and dead-letter reasons use these codes. This is the only definition of the term**

Evidence named by the gate: schema files, error-code list and contract tests

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E17 | `uv run --locked pytest tests/contract/test_error_registry.py tests/contract/test_contra...` | 0 | 19 passed, 0 skipped, 0 failed | fixture | home | `f98de1a` | 2026-12-21T14:17:48Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E16 | `uv run --locked pytest tests/contract/test_event_contract.py -q` | 0 | 503 passed, 0 skipped, 0 failed | fixture | home | `f98de1a` | 2026-12-21T14:17:41Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E29 | `git ls-files --eol -- packages/core/src/driftwatch_core/contracts` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:54Z | [outputs/static.txt](outputs/static.txt) |

Still open: The approved plan's text is not in the repository; F11 was closed by owner attestation (ADR-0017, seventh addendum, clarified by the eighth). Contract 1.0 is unreleased until the Phase 1 tag.

### P1-7: supported

Gate text (verbatim): Typed settings validate on startup; **content capture defaults to off**

Evidence named by the gate: test for default; test for rejection of invalid settings

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E18 | `uv run --locked pytest tests/unit/test_settings.py -q` | 0 | 111 passed, 0 skipped, 0 failed | fixture | home | `f98de1a` | 2026-12-21T14:17:50Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E34 | `uv run --locked python <capture>\encoding_rule.py <capture>\killcopy` | 0 | 914 passed in each of 3 runs | fixture | home | `f98de1a` | 2026-12-21T14:18:31Z | [outputs/encoding-rule.txt](outputs/encoding-rule.txt) |

Still open: One byte-order-mark rule is untested (known gap 1). Owner's closeout.

### P1-8: supported

Gate text (verbatim): Structured logging carries correlation IDs and redacts secrets

Evidence named by the gate: test that a secret-like value never appears in logs

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E19 | `uv run --locked pytest tests/unit/test_log_config.py -q` | 0 | 280 passed, 0 skipped, 0 failed | fixture | home | `f98de1a` | 2026-12-21T14:17:51Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E33 | `uv run --locked python <capture>\kill_proofs.py <capture>\killcopy` | 0 | 13 proofs held, 0 did not | fixture | home | `f98de1a` | 2026-12-21T14:17:55Z | [outputs/kill-proofs.txt](outputs/kill-proofs.txt) |

Still open: The accepted limits of section 9. The fixes of this step have not been audited by anyone else.

### P1-9: supported

Gate text (verbatim): Secrets are not committed or printed by tests

Evidence named by the gate: secret-scan result; `.env.example` contains no real values

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E24 | `gitleaks git --redact --no-banner --no-color .` | 0 | 30 commits, no leaks | fixture (static check) | home | `f98de1a` | 2026-12-21T14:16:35Z | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E25 | `gitleaks dir --redact --no-banner --no-color .` | 0 | no leaks | fixture (static check) | home | `f98de1a` | 2026-12-21T14:16:35Z | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E30 | `git show HEAD:.env.example` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:54Z | [outputs/static.txt](outputs/static.txt) |
| E38 | `python -I -B ci_fetch.py.txt ci-runs.json 6acb5c2853ab2a926d03c395d3f25f209dd627a6 466e...` | 0 | 3 runs success, 12 jobs success | fixture | ci results, read on home | `f98de1a` | 2026-12-21T14:19:33Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

Still open: gitleaks finds known secret shapes only. CI job logs not read.

### P1-10: supported

Gate text (verbatim): Python version, package manager and lockfile are chosen and pinned

Evidence named by the gate: ADR and lockfile

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E26 | `git show HEAD:.python-version` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:54Z | [outputs/static.txt](outputs/static.txt) |
| E27 | `uv lock --check` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:54Z | [outputs/static.txt](outputs/static.txt) |
| E28 | `git grep -n -E python\|uv_build\|required-version\|== HEAD -- pyproject.toml packages/core...` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:54Z | [outputs/static.txt](outputs/static.txt) |
| E05 | `uv sync --locked --all-packages` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:16:36Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |

Still open: Decision record: ADR-0017 D1, D2; lockfile `uv.lock`. Owner's closeout.

### P1-11: open

Gate text (verbatim): Health/readiness conventions are documented in an engineering guide (`CONTRIBUTING.md` or equivalent). **Readiness has three states: *ready* (every dependency works); *degraded* (the service still performs its accept function, but a dependency that the accept path does not need is down, for example PostgreSQL for the ingestion API, ADR-0009 item 4); *not ready* (the service cannot perform its accept function, for example Redis unavailable). The HTTP status mapping of the three states is `TBD (Phase 1)`. This is the only definition of "degraded"**

Evidence named by the gate: engineering guide

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E31 | `git grep -n -E "^#{2,3} \|ready\|degraded\|503" HEAD -- CONTRIBUTING.md` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:54Z | [outputs/static.txt](outputs/static.txt) |

Still open: Owner's review. The gate text says the HTTP mapping is TBD; ADR-0017 D12 fixed it (PHASE_GATES section 5).

### P1-12: open

Gate text (verbatim): Migration discipline and local environment conventions are documented

Evidence named by the gate: engineering guide

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E31 | `git grep -n -E "^#{2,3} \|ready\|degraded\|503" HEAD -- CONTRIBUTING.md` | 0 | not a test run | fixture (static check) | home | `f98de1a` | 2026-12-21T14:17:54Z | [outputs/static.txt](outputs/static.txt) |

Still open: Owner's review.

## 15. Evidence paths

This report; [outputs/](outputs/); [environment.md](environment.md) (fingerprint, captured 2026-12-20 before uv and Python 3.14.11 were installed; the versions in use are in the outputs); step-B1.md to step-B5.md and step-D.md (history).

## 16. Confirmation

No Phase 2 or later work was done: no HTTP endpoint, SDK, database, queue, Docker or Compose file, migration, model provider, evaluation, detector, alert, release gate or frontend. No dependency was added in this step.

## 17. Recommended next phase (not started)

First the Phase 1 closeout (Prompt E): owner review of P1-11 and P1-12, the verdict, merge and tag. Then Phase 2 planning. Neither is started.
