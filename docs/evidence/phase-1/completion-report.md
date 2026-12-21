# DriftWatch: Phase 1 Completion Report

- **Format:** roadmap section 5; evidence fields of PHASE_GATES section 1.1.
- **Date (UTC):** 2026-12-21.
- **Audited head:** `2c84e26f02f67369b9f06b520d4df1612a7f2011`, branch `phase-1/foundation`. The commit that adds this report changes documents and saved outputs only. It replaces the report and every saved output of commit `c6a6630`, which described `f98de1a`.
- **Machines:** `home` for every local command ([environment.md](environment.md)); `ci` for the run results read from GitHub's public API.
- **Kind:** `fixture`; format, lint, type, build, scan, repository and documentation checks are static checks (ADR-0017 G8). There is no `stub` or `live-model` result.
- **Author:** Claude, which also wrote the code. **This is not an independent validation.**
- **Gates:** none is closed. Closing them is the owner's decision.

## 1. Verdict

**PASS WITH LIMITATIONS (proposed by the author; not a gate closure).**

Ten gates have supporting evidence and two (P1-11, P1-12) wait for the owner's review. The remediation of N1 to N6 and the byte-order-mark tests have not been audited by anyone, and the limits of section 9 remain.

## 2. Scope implemented

A uv workspace with one package, `driftwatch-core`: the versioned event contract and error-code registry, a Python validator and typed views, typed settings, structured logging with redaction, unit and contract tests, a wheel check, a CI workflow for Linux and Windows with a secret scan, and the related documents.

## 3. Files added and changed

Against `main` (`4f9d513`): 63 files, 13277 insertions, 23 deletions before this commit. The full list, and the lists against `6acb5c2` and `c6a6630`, are in [outputs/git-history.txt](outputs/git-history.txt). The regenerated report and outputs come on top.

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
| Ninth | Correction: the byte-order-mark rule of the `.env` cross-check was untested, not redundant |

Deferred out of Phase 1: domain types for evaluations, alerts and release decisions (G3); the integration test harness (fifth addendum).

Deviations in the last two steps:

1. In console format a caller's field `stack` is renamed to `stack_field`, as `exception` is to `exception_field`. N5 named `exception` only; `stack` had the same fault.
2. The first test written for the `site-packages/` marker (N6) did not fail when the marker was removed. Inside a virtual environment the `platstdlib` folder already contains `site-packages`, so the path shortens the same way. It was replaced by a test with a package outside the environment. This is also why the self-audit's mutation survived.
3. The owner's instruction for the last step said that mutation (c) was untested behaviour. The audit's mutation (c) changed only the settings source's `env_file_encoding`, which is redundant with python-dotenv. The untested line is the read in `_unparsed_names`, which that mutation did not touch. ADR-0017's ninth addendum records both.

## 5. Exact commands executed

The command log. Each output file holds the command, its exit code, the UTC time, the revision and the real output. The capture ran in a fresh clone in a new folder outside any user profile, with its own uv cache, Python installation and temporary folder. Two throwaway capture folders from the previous step remain on a local drive for the owner to delete; this capture ran in a new subfolder of one of them, so there is no third. One mechanical substitution was applied by the capture script, stated in each file header: **every occurrence of the capture folder path (either slash, any case) is written as `<capture>`.** No file was edited by hand.

`kill_proofs.py`, `encoding_rule.py` and `ci_fetch.py` are capture scripts (the first two ran against a second copy of the clone), saved as `outputs/*.py.txt`. Long commands are cut here; the output files hold them in full.

| Item | Command | Exit | UTC | Revision | Output |
|---|---|---|---|---|---|
| E01 | `git clone https://github.com/dhrv9023/driftwatch2.git` | 0 | 2026-12-21T14:38:53Z | `4f9d513` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E02 | `git switch phase-1/foundation` | 0 | 2026-12-21T14:38:55Z | `2c84e26` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E03 | `git status --short --branch` | 0 | 2026-12-21T14:38:55Z | `2c84e26` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E04 | `uv --version` | 0 | 2026-12-21T14:38:58Z | `2c84e26` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E05 | `uv sync --locked --all-packages` | 0 | 2026-12-21T14:38:58Z | `2c84e26` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E06 | `uv run --locked poe check` | 0 | 2026-12-21T14:39:26Z | `2c84e26` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E07 | `uv run --locked poe build` | 0 | 2026-12-21T14:39:55Z | `2c84e26` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E08 | `uv run --locked poe verify-wheel` | 0 | 2026-12-21T14:39:56Z | `2c84e26` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E09 | `git status --short` | 0 | 2026-12-21T14:40:01Z | `2c84e26` | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E10 | `uv run --locked poe format-check` | 0 | 2026-12-21T14:40:01Z | `2c84e26` | [outputs/format-check.txt](outputs/format-check.txt) |
| E11 | `uv run --locked poe lint` | 0 | 2026-12-21T14:40:02Z | `2c84e26` | [outputs/lint.txt](outputs/lint.txt) |
| E12 | `uv run --locked poe types` | 0 | 2026-12-21T14:40:02Z | `2c84e26` | [outputs/type-check.txt](outputs/type-check.txt) |
| E13 | `uv run --locked poe test` | 0 | 2026-12-21T14:40:04Z | `2c84e26` | [outputs/tests.txt](outputs/tests.txt) |
| E14 | `uv run --locked pytest tests/contract -q` | 0 | 2026-12-21T14:40:18Z | `2c84e26` | [outputs/tests.txt](outputs/tests.txt) |
| E15 | `uv run --locked pytest tests/unit -q` | 0 | 2026-12-21T14:40:31Z | `2c84e26` | [outputs/tests.txt](outputs/tests.txt) |
| E16 | `uv run --locked pytest tests/contract/test_event_contract.py -q` | 0 | 2026-12-21T14:40:34Z | `2c84e26` | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E17 | `uv run --locked pytest tests/contract/test_error_registry.py tests/contract/test_contra...` | 0 | 2026-12-21T14:40:46Z | `2c84e26` | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E18 | `uv run --locked pytest tests/unit/test_settings.py -q` | 0 | 2026-12-21T14:40:47Z | `2c84e26` | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E19 | `uv run --locked pytest tests/unit/test_log_config.py -q` | 0 | 2026-12-21T14:40:50Z | `2c84e26` | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E20 | `uv build --all-packages` | 0 | 2026-12-21T14:40:52Z | `2c84e26` | [outputs/build.txt](outputs/build.txt) |
| E21 | `uv run --locked poe verify-wheel` | 0 | 2026-12-21T14:40:52Z | `2c84e26` | [outputs/verify-wheel.txt](outputs/verify-wheel.txt) |
| E22 | `gitleaks version` | 0 | 2026-12-21T14:38:55Z | `2c84e26` | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E23 | `git rev-list --all --count` | 0 | 2026-12-21T14:38:56Z | `2c84e26` | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E24 | `gitleaks git --redact --no-banner --no-color .` | 0 | 2026-12-21T14:38:56Z | `2c84e26` | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E25 | `gitleaks dir --redact --no-banner --no-color .` | 0 | 2026-12-21T14:38:57Z | `2c84e26` | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E26 | `git show HEAD:.python-version` | 0 | 2026-12-21T14:40:55Z | `2c84e26` | [outputs/static.txt](outputs/static.txt) |
| E27 | `uv lock --check` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/static.txt](outputs/static.txt) |
| E28 | `git grep -n -E python\|uv_build\|required-version\|== HEAD -- pyproject.toml packages/core...` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/static.txt](outputs/static.txt) |
| E29 | `git ls-files --eol -- packages/core/src/driftwatch_core/contracts` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/static.txt](outputs/static.txt) |
| E30 | `git show HEAD:.env.example` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/static.txt](outputs/static.txt) |
| E31 | `git grep -n -E "^#{2,3} \|ready\|degraded\|503" HEAD -- CONTRIBUTING.md` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/static.txt](outputs/static.txt) |
| E32 | `uv sync --locked --all-packages -q` | 0 | 2026-12-21T14:41:05Z | `2c84e26` | [outputs/kill-proofs.txt](outputs/kill-proofs.txt) |
| E33 | `uv run --locked python <capture>\kill_proofs.py <capture>\killcopy` | 0 | 2026-12-21T14:41:06Z | `2c84e26` | [outputs/kill-proofs.txt](outputs/kill-proofs.txt) |
| E34 | `uv run --locked python <capture>\encoding_rule.py <capture>\killcopy` | 0 | 2026-12-21T14:42:13Z | `2c84e26` | [outputs/encoding-rule.txt](outputs/encoding-rule.txt) |
| E35 | `git log --oneline 4f9d513..HEAD` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/git-history.txt](outputs/git-history.txt) |
| E36 | `git diff --stat 4f9d513..HEAD` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/git-history.txt](outputs/git-history.txt) |
| E37 | `git diff --stat 6acb5c2..HEAD` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/git-history.txt](outputs/git-history.txt) |
| E38 | `git diff --stat c6a6630..HEAD` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/git-history.txt](outputs/git-history.txt) |
| E39 | `git rev-parse HEAD:.github/workflows/ci.yml` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/workflow.txt](outputs/workflow.txt) |
| E40 | `git rev-parse 60ac600:.github/workflows/ci.yml` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/workflow.txt](outputs/workflow.txt) |
| E41 | `git rev-parse 1329bf9:.github/workflows/ci.yml` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/workflow.txt](outputs/workflow.txt) |
| E42 | `git rev-parse 3b8c160:.github/workflows/ci.yml` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/workflow.txt](outputs/workflow.txt) |
| E43 | `git diff --exit-code --stat 60ac600 HEAD -- .github/workflows` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/workflow.txt](outputs/workflow.txt) |
| E44 | `git diff --exit-code --stat 1329bf9 HEAD -- .github/workflows` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/workflow.txt](outputs/workflow.txt) |
| E45 | `git diff --exit-code --stat 3b8c160 HEAD -- .github/workflows` | 0 | 2026-12-21T14:40:56Z | `2c84e26` | [outputs/workflow.txt](outputs/workflow.txt) |
| E46 | `git log --oneline 3b8c160..HEAD -- .github/workflows` | 0 | 2026-12-21T14:40:57Z | `2c84e26` | [outputs/workflow.txt](outputs/workflow.txt) |
| E47 | `python -I -B ci_fetch.py.txt ci-runs.json f98de1a665aa7d0765c185b14263ff1b36dbb593 c6a6...` | 0 | 2026-12-21T14:40:57Z | `2c84e26` | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |
| E48 | `python -I -B ci_fetch.py.txt ci-proof-runs.json 60ac600f7b2b0151035ff92aa9dd2d425ca7473...` | 0 | 2026-12-21T14:41:01Z | `2c84e26` | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

## 6. Test results with counts

At `2c84e26`, on `home`: **926 passed, 0 failed, 0 skipped** (522 contract, 404 unit). See [outputs/tests.txt](outputs/tests.txt).

| Revision | Contract | Unit | Total |
|---|---|---|---|
| `6acb5c2` and `466ee23` | 522 | 256 | 778 |
| `f98de1a` and `c6a6630` | 522 | 392 | 914 |
| `2c84e26` | 522 | 404 | 926 |

CI test counts are unread.

## 7. Build, type and lint results

At `2c84e26`, all exit 0: format check (13 files), lint ("All checks passed!"), mypy strict (13 source files, no issues), `uv build --all-packages` (sdist and wheel), `verify-wheel` (imports, schema and 17 error codes from the installed wheel).

CI, from [outputs/ci-runs.json](outputs/ci-runs.json): runs 50818707448 (`f98de1a`), 50820937084 (`c6a6630`) and 50824248534 (`2c84e26`), each `success` with both `checks` and both `secret-scan` jobs. The run for the commit that adds this report is not recorded in it.

## 8. Manual validation performed

- The README's "Getting the code" and "Set up" commands, run in order on a fresh clone ([outputs/fresh-clone.txt](outputs/fresh-clone.txt)). Run by the capture script, not typed by a person.
- Reading of the diff of this step before commit.
- A search of the new files and lines for personal data: email addresses, user, host and author names, user-profile or home paths, local project paths, token-like strings. No screenshot or recording exists.

## 9. Known gaps, risks and accepted limits

Known gaps:

1. The byte-order-mark gap reported by the previous version of this report is closed by 12 tests ([outputs/encoding-rule.txt](outputs/encoding-rule.txt)). `settings.py` did not change.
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
| BOM rule of `_unparsed_names` (not mutated by the self-audit) | was untested behaviour; 12 tests added | `2c84e26` | kill proof in the same file |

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
| P1-1 | supported | E01, E02, E05, E06, E07, E08, E47 | Installing Git and uv from their official pages NOT RUN. The home machine already had both. Linux only through CI. |
| P1-2 | supported | E10, E11, E12, E20, E21, E47 | Owner's closeout. Frontend deferred (ADR-0013). |
| P1-3 | supported | E13, E14, E15, E47 | CI test counts not read (job logs not read). Owner's closeout. |
| P1-4 | supported | E48, E39, E40, E41, E42, E43, E44, E45 | The two proof runs come from step B5, at `60ac600` and `1329bf9`, not the audited head. The workflow file has not changed since: the same blob `3a62128` at the head, at both proof commits and at `3b8c160`. The failed step is read from the job data; job logs not read. |
| P1-5 | supported | E16 | Owner's closeout. |
| P1-6 | supported | E17, E16, E29 | The approved plan's text is not in the repository; F11 was closed by owner attestation (ADR-0017, seventh addendum, clarified by the eighth). Contract 1.0 is unreleased until the Phase 1 tag. |
| P1-7 | supported | E18, E34 | Owner's closeout. |
| P1-8 | supported | E19, E33 | The accepted limits of section 9. The logging fixes for N1 to N6 have not been audited by anyone else. |
| P1-9 | supported | E24, E25, E30, E47 | gitleaks finds known secret shapes only. CI job logs not read. |
| P1-10 | supported | E26, E27, E28, E05 | Decision record: ADR-0017 D1, D2; lockfile `uv.lock`. Owner's closeout. |
| P1-11 | open | E31 | Owner's review. The gate text says the HTTP mapping is TBD; ADR-0017 D12 fixed it (PHASE_GATES section 5). |
| P1-12 | open | E31 | Owner's review. |

## 14. Evidence per gate

### P1-1: supported

Gate text (verbatim): Clean install works from the documented instructions on the home machine and in CI

Evidence named by the gate: command log from a fresh checkout

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E01 | `git clone https://github.com/dhrv9023/driftwatch2.git` | 0 | not a test run | fixture (static check) | home | `4f9d513` | 2026-12-21T14:38:53Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E02 | `git switch phase-1/foundation` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:38:55Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E05 | `uv sync --locked --all-packages` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:38:58Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E06 | `uv run --locked poe check` | 0 | 926 passed, 0 skipped, 0 failed | fixture | home | `2c84e26` | 2026-12-21T14:39:26Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E07 | `uv run --locked poe build` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:39:55Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E08 | `uv run --locked poe verify-wheel` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:39:56Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |
| E47 | `python -I -B ci_fetch.py.txt ci-runs.json f98de1a665aa7d0765c185b14263ff1b36dbb593 c6a6...` | 0 | 3 runs success, 12 jobs success | fixture | ci results, read on home | `2c84e26` | 2026-12-21T14:40:57Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

Still open: Installing Git and uv from their official pages NOT RUN. The home machine already had both. Linux only through CI.

### P1-2: supported

Gate text (verbatim): Backend builds; lint and type checks pass. The frontend build is deferred to Phase 10A (ADR-0013, Accepted 2026-12-18, which replaces the roadmap's Phase 1 frontend build and CI check 7)

Evidence named by the gate: lint/type output, exit codes

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E10 | `uv run --locked poe format-check` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:01Z | [outputs/format-check.txt](outputs/format-check.txt) |
| E11 | `uv run --locked poe lint` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:02Z | [outputs/lint.txt](outputs/lint.txt) |
| E12 | `uv run --locked poe types` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:02Z | [outputs/type-check.txt](outputs/type-check.txt) |
| E20 | `uv build --all-packages` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:52Z | [outputs/build.txt](outputs/build.txt) |
| E21 | `uv run --locked poe verify-wheel` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:52Z | [outputs/verify-wheel.txt](outputs/verify-wheel.txt) |
| E47 | `python -I -B ci_fetch.py.txt ci-runs.json f98de1a665aa7d0765c185b14263ff1b36dbb593 c6a6...` | 0 | 3 runs success, 12 jobs success | fixture | ci results, read on home | `2c84e26` | 2026-12-21T14:40:57Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

Still open: Owner's closeout. Frontend deferred (ADR-0013).

### P1-3: supported

Gate text (verbatim): Unit tests pass, with counts reported

Evidence named by the gate: test report

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E13 | `uv run --locked poe test` | 0 | 926 passed, 0 skipped, 0 failed | fixture | home | `2c84e26` | 2026-12-21T14:40:04Z | [outputs/tests.txt](outputs/tests.txt) |
| E14 | `uv run --locked pytest tests/contract -q` | 0 | 522 passed, 0 skipped, 0 failed | fixture | home | `2c84e26` | 2026-12-21T14:40:18Z | [outputs/tests.txt](outputs/tests.txt) |
| E15 | `uv run --locked pytest tests/unit -q` | 0 | 404 passed, 0 skipped, 0 failed | fixture | home | `2c84e26` | 2026-12-21T14:40:31Z | [outputs/tests.txt](outputs/tests.txt) |
| E47 | `python -I -B ci_fetch.py.txt ci-runs.json f98de1a665aa7d0765c185b14263ff1b36dbb593 c6a6...` | 0 | 3 runs success, 12 jobs success | fixture | ci results, read on home | `2c84e26` | 2026-12-21T14:40:57Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

Still open: CI test counts not read (job logs not read). Owner's closeout.

### P1-4: supported

Gate text (verbatim): CI fails when a deliberately broken unit test is introduced, and when a lint violation is introduced

Evidence named by the gate: links or logs of the two failing runs on a throwaway branch

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E48 | `python -I -B ci_fetch.py.txt ci-proof-runs.json 60ac600f7b2b0151035ff92aa9dd2d425ca7473...` | 0 | 2 runs failure as intended | fixture | ci results, read on home | `2c84e26` | 2026-12-21T14:41:01Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |
| E39 | `git rev-parse HEAD:.github/workflows/ci.yml` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/workflow.txt](outputs/workflow.txt) |
| E40 | `git rev-parse 60ac600:.github/workflows/ci.yml` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/workflow.txt](outputs/workflow.txt) |
| E41 | `git rev-parse 1329bf9:.github/workflows/ci.yml` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/workflow.txt](outputs/workflow.txt) |
| E42 | `git rev-parse 3b8c160:.github/workflows/ci.yml` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/workflow.txt](outputs/workflow.txt) |
| E43 | `git diff --exit-code --stat 60ac600 HEAD -- .github/workflows` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/workflow.txt](outputs/workflow.txt) |
| E44 | `git diff --exit-code --stat 1329bf9 HEAD -- .github/workflows` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/workflow.txt](outputs/workflow.txt) |
| E45 | `git diff --exit-code --stat 3b8c160 HEAD -- .github/workflows` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/workflow.txt](outputs/workflow.txt) |

Still open: The two proof runs come from step B5, at `60ac600` and `1329bf9`, not the audited head. The workflow file has not changed since: the same blob `3a62128` at the head, at both proof commits and at `3b8c160`. The failed step is read from the job data; job logs not read.

### P1-5: supported

Gate text (verbatim): Invalid event payloads are rejected by schema tests (missing required field, wrong type, unknown schema version, oversized attributes, content fields without capture setting)

Evidence named by the gate: contract test report

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E16 | `uv run --locked pytest tests/contract/test_event_contract.py -q` | 0 | 503 passed, 0 skipped, 0 failed | fixture | home | `2c84e26` | 2026-12-21T14:40:34Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |

Still open: Owner's closeout.

### P1-6: supported

Gate text (verbatim): The contract format is language-neutral and versioned (`schema_version`). **The documented, versioned error-code list is part of the API contract and is finalised in this phase. A "stable error code" is an entry in that list; a code is not renamed or reused within a contract version, and dead-letter reasons use these codes. This is the only definition of the term**

Evidence named by the gate: schema files, error-code list and contract tests

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E17 | `uv run --locked pytest tests/contract/test_error_registry.py tests/contract/test_contra...` | 0 | 19 passed, 0 skipped, 0 failed | fixture | home | `2c84e26` | 2026-12-21T14:40:46Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E16 | `uv run --locked pytest tests/contract/test_event_contract.py -q` | 0 | 503 passed, 0 skipped, 0 failed | fixture | home | `2c84e26` | 2026-12-21T14:40:34Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E29 | `git ls-files --eol -- packages/core/src/driftwatch_core/contracts` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/static.txt](outputs/static.txt) |

Still open: The approved plan's text is not in the repository; F11 was closed by owner attestation (ADR-0017, seventh addendum, clarified by the eighth). Contract 1.0 is unreleased until the Phase 1 tag.

### P1-7: supported

Gate text (verbatim): Typed settings validate on startup; **content capture defaults to off**

Evidence named by the gate: test for default; test for rejection of invalid settings

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E18 | `uv run --locked pytest tests/unit/test_settings.py -q` | 0 | 123 passed, 0 skipped, 0 failed | fixture | home | `2c84e26` | 2026-12-21T14:40:47Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E34 | `uv run --locked python <capture>\encoding_rule.py <capture>\killcopy` | 0 | 926 pass; rule 1 reverted: 926 pass; rule 2 reverted: 4 fail | fixture | home | `2c84e26` | 2026-12-21T14:42:13Z | [outputs/encoding-rule.txt](outputs/encoding-rule.txt) |

Still open: Owner's closeout.

### P1-8: supported

Gate text (verbatim): Structured logging carries correlation IDs and redacts secrets

Evidence named by the gate: test that a secret-like value never appears in logs

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E19 | `uv run --locked pytest tests/unit/test_log_config.py -q` | 0 | 280 passed, 0 skipped, 0 failed | fixture | home | `2c84e26` | 2026-12-21T14:40:50Z | [outputs/gate-tests.txt](outputs/gate-tests.txt) |
| E33 | `uv run --locked python <capture>\kill_proofs.py <capture>\killcopy` | 0 | 13 proofs held, 0 did not | fixture | home | `2c84e26` | 2026-12-21T14:41:06Z | [outputs/kill-proofs.txt](outputs/kill-proofs.txt) |

Still open: The accepted limits of section 9. The logging fixes for N1 to N6 have not been audited by anyone else.

### P1-9: supported

Gate text (verbatim): Secrets are not committed or printed by tests

Evidence named by the gate: secret-scan result; `.env.example` contains no real values

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E24 | `gitleaks git --redact --no-banner --no-color .` | 0 | 32 commits, no leaks | fixture (static check) | home | `2c84e26` | 2026-12-21T14:38:56Z | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E25 | `gitleaks dir --redact --no-banner --no-color .` | 0 | no leaks | fixture (static check) | home | `2c84e26` | 2026-12-21T14:38:57Z | [outputs/gitleaks.txt](outputs/gitleaks.txt) |
| E30 | `git show HEAD:.env.example` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/static.txt](outputs/static.txt) |
| E47 | `python -I -B ci_fetch.py.txt ci-runs.json f98de1a665aa7d0765c185b14263ff1b36dbb593 c6a6...` | 0 | 3 runs success, 12 jobs success | fixture | ci results, read on home | `2c84e26` | 2026-12-21T14:40:57Z | [outputs/ci-fetch.txt](outputs/ci-fetch.txt) |

Still open: gitleaks finds known secret shapes only. CI job logs not read.

### P1-10: supported

Gate text (verbatim): Python version, package manager and lockfile are chosen and pinned

Evidence named by the gate: ADR and lockfile

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E26 | `git show HEAD:.python-version` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:55Z | [outputs/static.txt](outputs/static.txt) |
| E27 | `uv lock --check` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/static.txt](outputs/static.txt) |
| E28 | `git grep -n -E python\|uv_build\|required-version\|== HEAD -- pyproject.toml packages/core...` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/static.txt](outputs/static.txt) |
| E05 | `uv sync --locked --all-packages` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:38:58Z | [outputs/fresh-clone.txt](outputs/fresh-clone.txt) |

Still open: Decision record: ADR-0017 D1, D2; lockfile `uv.lock`. Owner's closeout.

### P1-11: open

Gate text (verbatim): Health/readiness conventions are documented in an engineering guide (`CONTRIBUTING.md` or equivalent). **Readiness has three states: *ready* (every dependency works); *degraded* (the service still performs its accept function, but a dependency that the accept path does not need is down, for example PostgreSQL for the ingestion API, ADR-0009 item 4); *not ready* (the service cannot perform its accept function, for example Redis unavailable). The HTTP status mapping of the three states is `TBD (Phase 1)`. This is the only definition of "degraded"**

Evidence named by the gate: engineering guide

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E31 | `git grep -n -E "^#{2,3} \|ready\|degraded\|503" HEAD -- CONTRIBUTING.md` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/static.txt](outputs/static.txt) |

Still open: Owner's review. The gate text says the HTTP mapping is TBD; ADR-0017 D12 fixed it (PHASE_GATES section 5).

### P1-12: open

Gate text (verbatim): Migration discipline and local environment conventions are documented

Evidence named by the gate: engineering guide

| Item | Command | Exit | Result | Kind | Machine | Revision | UTC | Output |
|---|---|---|---|---|---|---|---|---|
| E31 | `git grep -n -E "^#{2,3} \|ready\|degraded\|503" HEAD -- CONTRIBUTING.md` | 0 | not a test run | fixture (static check) | home | `2c84e26` | 2026-12-21T14:40:56Z | [outputs/static.txt](outputs/static.txt) |

Still open: Owner's review.

## 15. Evidence paths

This report; [outputs/](outputs/); [environment.md](environment.md) (fingerprint, captured 2026-12-20 before uv and Python 3.14.11 were installed; the versions in use are in the outputs); step-B1.md to step-B5.md and step-D.md (history).

## 16. Confirmation

No Phase 2 or later work was done: no HTTP endpoint, SDK, database, queue, Docker or Compose file, migration, model provider, evaluation, detector, alert, release gate or frontend. No dependency was added in this step.

## 17. Recommended next phase (not started)

First the Phase 1 closeout (Prompt E): owner review of P1-11 and P1-12, the verdict, merge and tag. Then Phase 2 planning. Neither is started.

## Corrections added 2026-12-21, after the closing audit

The text above is left as written. It describes `2c84e26`; later changes are in [step-F.md](step-F.md).

1. **Section 9, known gap 3 (M4):** it names `step-B2.md` to `step-B4.md` as holding local project folder paths. `step-B1.md` holds them too, on 3 lines.
2. **Section 9, accepted limits (M7):** it says that the budget of 10,000 values bounds top-level keyword fields. It does not: past the budget the values become `[truncated]`, but every key is still written (200,000 fields gave 200,004 keys, about 5 MB). ADR-0017, tenth addendum.

## Closeout note added 2026-12-21: audit result and owner decisions

The text above is left as written, including its statements that no gate is closed.

- **Closing audit:** an independent audit of `6ae3b87` returned READY AFTER FURTHER REMEDIATION, with no S1 finding and findings M1 to M12. Its report is not in the repository.
- **Fixes:** M1, M2, M4, M5 and M7 ([step-F.md](step-F.md)); the rest are in the TBD register. They were not audited again.
- **Head and tests:** `083f904`, 993 passed, 0 skipped, CI run 50836070156 success. The commit that adds this note changes documents only, so the branch head is now later than `083f904`; its hash and CI run are not recorded here.
- **Owner decisions (2026-12-21):** P1-1 to P1-12 closed by the owner, verdict **PASS WITH LIMITATIONS** ([PHASE_GATES.md](../../PHASE_GATES.md), Phase 1).
- **Still pending:** merge, tag, removal of the proof branches. The migration rule about applied migrations is not decided.

## Correction added 2026-12-21: gates P1-11 and P1-12, and the migration rule

The closeout note above records P1-11 and P1-12 as closed and the migration rule as undecided. Their closure was first recorded from an unfilled template; the owner then confirmed both closures explicitly on 2026-12-21 ([PHASE_GATES.md](../../PHASE_GATES.md), note under the owner-decisions table). The owner also decided the migration rule: applied migrations are never edited ([ADR-0017](../../ADR/0017-phase-1-engineering-decisions.md), eleventh addendum; CONTRIBUTING.md, "Database migrations").
