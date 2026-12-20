# ADR-0017: Phase 1 engineering decisions

- **Status:** Accepted, 2026-12-20. Approved by the project owner in conversation on that date.
- **Date:** 2026-12-20
- **Overrides:** docs/ROADMAP.md Phase 1 workstream 5 (decision G3) and the Phase 1 "build" criterion (decision G4). Fixes the Phase 1 rows of the TBD register in docs/PHASE_GATES.md.
- **Affected phases:** 1 (primary); 2, 5, 6, 6A, 10A, 11A
- **Affected gates:** P1-1 to P1-12

## Context

Phase 1 needs a toolchain, a contract format and several definitions that Phase 0 left as `TBD (Phase 1)`. The code must work on the Windows home laptop and on Linux and Windows CI runners (ADR-0011).

Version facts were checked on 2026-12-19 and 2026-12-20 against PyPI, python.org, GitHub and the tools' documentation.

## Decisions

### D1. Python 3.14.11, managed by uv, pinned in `.python-version`

- **Reason:** 3.14 was in bugfix support when chosen, and uv supplies the same patch release on Windows and Linux.
- **Rejected:** 3.12 (security fixes only; python.org Windows builds stop at 3.12.10), 3.13 (security fixes only), 3.15 (first released 2026-10).
- **Fallback:** if a needed library does not support 3.14.11, use 3.13 or 3.12 through uv and record it in a new ADR.
- **Windows and Linux:** `python-preference = "only-managed"` stops uv using a system interpreter, so both use the same build source.

### D2. uv 0.13.17 as lock and workspace manager; `uv_build==0.13.17`

- **Reason:** one cross-platform lockfile, interpreter management, and `--locked` fails on a stale lock.
- **Rejected:** pip-tools (compiles per platform), Poetry and PDM (a judgement that neither covers interpreters and workspaces as well), uv 0.14.0 (two days old at selection, with a long list of breaking changes).
- **Pins:** direct dependencies are exact pins in `pyproject.toml` as well as in `uv.lock`. Rejected: version ranges with only the lockfile pinning, which is usual for a library but leaves the manifest ambiguous while nothing outside this repository depends on it. Revisit when the SDK is published (Phase 2).
- **Windows and Linux:** one `uv.lock` serves both.

### D3. ruff 0.17.8 for format and lint

- **Reason:** one tool and one configuration.
- **Rejected:** Black plus Flake8 plus isort (three configurations), Pylint (slower, noisier).
- **Scope:** Markdown is excluded, so `ruff format` can never rewrite project documents (rejected: ruff's default, which also formats code blocks in Markdown).
- **Windows and Linux:** same commands; line endings follow `.gitattributes`.

### D4. mypy 2.5.0, strict

- **Reason:** mature, with a plugin shipped by Pydantic.
- **Rejected:** Pyright (its PyPI package needs a Node runtime, UNVERIFIED; ADR-0013 defers Node), ty (newer; its Pydantic support was not checked).
- **Windows and Linux:** same configuration on both.

### D5. pytest 9.2.0

- **Reason:** fixtures and parametrisation suit a payload matrix.
- **Rejected:** unittest (more boilerplate), nose2 (smaller ecosystem).
- **Layout:** `tests/unit`, `tests/contract`, `tests/integration`; a folder is created when its first real test is.

### D6. poethepoet 0.49.0 as task runner

- **Reason:** tasks live in `pyproject.toml`, are locked with everything else and run the same on both systems.
- **Rejected:** make (absent on Windows), just (separate binary), nox (aimed at test matrices), PowerShell scripts (do not suit the Linux runner).

### D7. Contract: hand-written JSON Schema 2020-12 is the source of truth

- **Decision:** jsonschema 4.26.0 enforces the schema at the trust boundary. Pydantic models are typed views. One fixture set runs through both.
- **Reason:** language-neutral, as ADR-0009 item 7 requires.
- **Rejected:** schema generated from Pydantic (makes Python the real source, which ADR-0009 rejects), Protobuf (code generation, weak conditional rules).
- **Notes:** `format` is not enforced by default, so patterns are used. TypeScript generation (R-14) ignores `if/then/else`, so conditional rules stay server-side.
- **Windows and Linux:** plain JSON files; identical behaviour expected, to be proven by CI.

**Contract versioning rules**

- A released schema file is never edited.
- An added optional field is a new minor version; a removal, rename or tighter rule is a major version.
- The server accepts a listed set of versions and rejects others; unknown fields are rejected. Consequence: the server is upgraded before producers.

### D8. pydantic-settings 2.16.4 and structlog 26.1.0

- **Reason:** typed startup validation from the same library as the models; structlog gives context variables for correlation IDs and a processor chain for redaction.
- **Rejected:** Dynaconf (layering not needed), Loguru or stdlib logging alone (the structured chain would be hand-written).
- **Windows and Linux:** environment variables and stdout only.

### D9. Migrations: Alembic 1.20.1, SQLAlchemy 2.1.10 Core, psycopg 3.3.10

- **Scope:** decided and documented only. Nothing is installed or built in Phase 1.
- **Reason:** P1-12 needs a named tool; psycopg 3 offers sync and async, leaving the Phase 2 worker model open.
- **Rejected:** asyncpg (async only), yoyo and raw SQL scripts (more hand-built upgrade and downgrade handling).
- **Note:** Phase 2 re-verifies these versions before installing them.

### D10. CI: GitHub Actions, one Linux and one Windows runner named explicitly

- **Reason:** standard runners are free for public repositories; Linux alone would miss Windows path and line-ending faults.
- **Rejected:** `-latest` labels (move without a change here), self-hosted only (depends on one laptop).
- **Limit:** CI proves nothing about live inference or about the home laptop.

### D11. Secret scan: gitleaks 8.30.1, run as a checksum-verified release binary

- **Reason:** mature single binary that runs the same locally and in CI.
- **Caveat:** gitleaks is feature-complete and receives security patches only. Revisit in Phase 11A.
- **Rejected:** betterleaks (its successor, newer), detect-secrets (last release 2024), TruffleHog (more than needed), gitleaks-action (an extra third-party action).

### D12. Readiness HTTP mapping: ready 200, degraded 200, not ready 503

- **Decision:** liveness is a separate endpoint. Documented only in Phase 1; no endpoint is built.
- **Reason:** a degraded service still accepts events (ADR-0009 item 4).
- **Rejected:** 503 for degraded (would withdraw ingestion during a PostgreSQL outage), 207 (a WebDAV status).

### D13. Layout: a uv workspace with one package, `packages/core`

- **Reason:** the Phase 2 SDK can be a separate distribution without server dependencies.
- **Rejected:** a single root package (needs restructuring later); creating later-phase packages now.
- **Scope:** only the files in section 2m of the approved Phase 1 plan are created in Phase 1, plus the evidence files each step names.

### G1. Event attribute limits are fixed in Phase 1

- **Decision:** a hard ceiling in the schema: at most 32 entries; keys matching `^[a-z][a-z0-9_.]{0,63}$`; scalar values only; strings at most 256 characters. Event, batch and rate limits stay in Phase 2. Phase 2 may set lower runtime limits.
- **Reason:** P1-5 needs an oversized-attribute test. The numbers are judgement, not measurement.
- **Rejected:** leaving them to Phase 2 (P1-5 could not be tested without a hidden assumption).

### G3. Evaluation, alert and release-decision types are deferred

- **Decision:** Phase 1 defines project, event, model-reference and prompt-reference types only. The others are defined by the phases that own them (5, 6, 6A).
- **Reason:** no Phase 1 gate tests them and their designs do not exist yet.
- **Rejected:** defining them now as roadmap workstream 5 lists (speculative shapes that would need breaking changes).

### G4. "Backend builds"

- **Decision:** `uv build --all-packages`, then a clean install and import of the built wheel, including a check that the schema files are in the wheel.
- **Reason:** Phase 1 has no service to build.
- **Rejected:** treating a successful `uv build` alone as proof (it does not show that the wheel installs or carries its data).

### G5. Content capture is a per-project allowlist

- **Decision:** a server setting, empty by default. Nothing in a payload can turn capture on.
- **Reason:** ADR-0001 enables capture per project, and no projects table exists yet.
- **Rejected:** one global switch (not per project), a client-sent flag (the producer could enable storage of content).

### G7. Phase 1 CI scope

- **Decision:** format check, lint, types, unit and contract tests, the wheel build and a secret scan. Service containers, migrations and image builds arrive in their own phases.
- **Rejected:** placeholder jobs for later checks (they would report success while testing nothing).

### G8. Evidence kind for static checks

- **Decision:** recorded as kind `fixture` with the note "static check".
- **Rejected:** adding a fourth kind (changes the evidence format for one note).

## Consequences

- Test canaries (fake secrets and fake content) are assembled at runtime so the secret scanner does not flag the test files.
- The `requires-python` range `>=3.14,<3.15` is narrow; the SDK's range is decided in Phase 2.
- Very recent releases are pinned; upgrades are deliberate.

## Migration path

None (no existing code).

## Addendum of 2026-12-20: error codes (G2) and contract rules for step B2

Approved by the project owner in conversation on 2026-12-20. The accepted text above is unchanged. The complete rule table, with the source of each rule, is the contract inventory in docs/evidence/phase-1/step-B2.md.

### G2. The error-code registry is finalised in Phase 1

- **Decision:** the registry holds the 17 codes of the Phase 1 plan's G2 list and no others. Each entry has a stable code, `surface`, `http_status`, `retryable`, a description, the first phase that emits it, and a status of `active` or `reserved`. Codes not emitted in Phase 1 are `reserved`.
- **`surface`:** `api` (can be returned to a client; `http_status` required) or `dead_letter` (internal reason only; `http_status` null). `http_status` is null if and only if the surface is `dead_letter`. An `api` code may also be recorded as a dead-letter reason when the worker re-validates an event (P1-6, ADR-0015).
- **Reason:** P1-6 finalises the list in this phase, and Phase 2 gates already name the conditions.
- **Rejected:** adding codes as Phase 2 needs them (P1-6 could not be met); a placeholder 500 for dead-letter reasons (a status that is never sent); an unexplained null.

### A1. Optional, nullable and conditional fields

- Optional means the field may be omitted. Null is accepted only for fields marked nullable in the inventory.
- `error_type` is required when `status` is `error` or `timeout`, forbidden when `success`, optional when `cancelled`. The plan's status set is used.
- **Rejected:** treating null and absent as the same everywhere (hides producer mistakes).

### A2. Versioning rules, added

- Adding an enum value is a minor version (it loosens a rule); removing one is a major version.

### A3. Content and capture

- Content fields are `input_text`, `output_text`, `retrieved_passages` and `documents`. `citations` carry identifiers only and are **not** content. This overrides docs/ROADMAP.md section 3.1, which lists citations among the opt-in content fields; docs/PRODUCT_REQUIREMENTS.md does not classify them.
- If the event's project is not in the capture allowlist, a content field that is present and not null is rejected, even when empty. This is deliberately strict; Phase 2 may relax it by ADR.
- The allowlist is an argument of the validator, empty by default. Settings supply it in step B3.
- The schema sets no size limit on content. **Phase 2 MUST set event, batch and string size limits before any HTTP endpoint exists.**
- **Rejected:** ignoring empty content (a producer that believes capture is on would not be told).

### A4. Model, prompt and project references

- `provider_name` holds the provider, `model_id` the model tag and `model_version` the digest (nullable: a stub or non-Ollama provider may have none). For the stub provider `model_id` is `stub`. Reason: the roadmap's envelope names are kept and every part of the ADR-0010 identity has one place. This implements ADR-0010; it does not change it.
- A prompt reference is `prompt_id` plus `prompt_version`. A project is `project_id` only.
- The Pydantic views are built from the event schema's `$defs`, so there is one source of truth. **Rejected:** separate schema files for them.

### A5. Validator behaviour

- Two entry points: `validate_json_text` (the trust boundary) and `validate_object` (already-parsed values; cannot see duplicate keys).
- Malformed JSON, a non-object body and an unsupported version each return one error. Otherwise all errors are returned, sorted by JSON Pointer path and then code.
- An error carries only the registry code, a JSON Pointer path and the schema keyword (null for a rule the schema cannot express). Values and unknown key names never appear; the path stops at the parent object or at `/attributes`.
- **Rejected:** returning `jsonschema` messages (they quote the input); keeping the last of duplicate keys (silently drops data).

## Addendum of 2026-12-20 (second): answers on step B2, and settings and logging for step B3

Approved by the project owner in conversation on 2026-12-20, except the items marked *implementation choice*, which were made while preparing step B3 and are reported to the owner. The text above is unchanged. The settings inventory is in docs/evidence/phase-1/step-B3.md.

### Correction note to A1 and confirmations

- **A1, exact wording.** The `status` values are `success`, `error`, `timeout` and `cancelled`, as in the schema. `ok` is not a value. Wherever A1 says "the plan's status set", it means these four.
- `source_id` is a string of 1 to 128 characters in `citations`, `retrieved_passages` and `documents`. Contract 1.0 already enforces this through one shared definition, so the schema does not change.
- The model and prompt reference views keep every field optional, as in the event.
- `duration_ms` (a number, 0 or more) and the three token counts (integers, 0 or more) are nullable.
- The platform-dependent nesting threshold is an accepted known gap. Phase 2 sets an explicit nesting-depth cap together with the body-size limit (TBD register).
- JSON files are always checked out with LF (`*.json text eol=lf`). **Reason:** the contract files are packaged in the wheel and should be byte-identical on every platform. **Rejected:** leaving it to `core.autocrlf` (a wheel built on Windows could differ).

### S1. Settings are four typed, frozen values

- **Decision:** `environment`, `capture_allowlist`, `log_level` and `log_format`, with the prefix `DRIFTWATCH_`. Values are matched exactly. No setting exists for a component of a later phase.
- **Reason:** a setting that nothing reads cannot be tested.
- **Rejected:** placeholders for Redis, the database, HTTP or providers.

### S2. An explicit factory loads them

- **Decision:** `load_settings()` reads the environment and an optional `.env` file in the working directory; the environment wins. Nothing is read at import time.
- **Reason:** import order cannot change behaviour, and tests can construct any configuration.
- **Rejected:** a module-level singleton.
- *Implementation choice:* `Settings` is a plain frozen Pydantic model, and the factory feeds it from the pydantic-settings sources. **Rejected:** making `Settings` itself a `BaseSettings`, because constructing it directly would read the environment, skip the unknown-name check and raise errors that quote values.

### S3. Startup fails closed

- **Decision:** an invalid value, an invalid allowlist entry, an empty value or an unknown `DRIFTWATCH_` name stops startup. `[]` is the explicit empty allowlist; an empty string is an error. The same rules apply to `.env`.
- **Reason:** a typo in a privacy setting must not silently become a default.
- **Rejected:** ignoring unknown names (the pydantic-settings behaviour for environment variables); treating empty as unset.
- **Consequence:** any other variable with the prefix also stops startup. Deployment tooling must not inject one.
- *Implementation choice:* a `.env` name without `=` is an error, and a byte order mark is accepted, because otherwise either one would silently drop a setting.

### S4. Configuration errors never contain the value

- **Decision:** one project error type reports the setting name and the reason only. A future secret must use `SecretStr`.
- **Rejected:** letting Pydantic's error through (it quotes the input).

### S5. The validator's allowlist comes from settings

- **Decision:** the caller passes `settings.capture_allowlist` to the validator. The validator does not import settings.
- **Reason:** the validator stays a pure function, and no payload can reach the setting.
- **Rejected:** a global lookup inside the validator.

### L1. One logging pipeline on stdout

- **Decision:** `configure_logging(settings)` is explicit and idempotent. structlog and standard-library records pass through the same processors. `json` gives one object per line with `timestamp` (UTC, ending in `Z`), `level`, `logger` and `event`, plus the fields the caller logs. `console` is for local reading.
- **Reason:** third-party records must not bypass redaction.
- **Rejected:** separate structlog and standard-library handlers; log files (the platform collects stdout).
- **Correlation IDs (D8, P1-8):** identifiers bound with `structlog.contextvars` are merged into each record. No identifier is added automatically.
- *Implementation choice:* the function replaces every handler on the root logger. **Rejected:** adding one beside the existing ones (another handler would print the same records without redaction).
- *Implementation choice:* if a record cannot be written, only the error type goes to stderr. **Rejected:** the standard-library behaviour, which prints the record's raw arguments.

### L2. Redaction is a safety net

- **Decision:** at any depth, the value is replaced with `[REDACTED]` for the keys `input_text`, `output_text`, `retrieved_passages`, `documents` and `content`, and for any key containing `password`, `secret`, `token`, `api_key`, `apikey`, `authorization` or `credential`. Case is ignored. It cannot be switched off.
- **Limit:** this is a denylist. It does not replace the rule never to log content. Text inside a message or under another key is not recognised.
- **Consequence:** `input_tokens`, `output_tokens` and `total_tokens` contain `token`, so counts are redacted in logs.
- **Rejected for now:** value patterns, which the Phase 1 plan mentioned. They stay in the TBD register (redaction patterns, Phase 3).
- *Implementation choice:* an object that is not a plain JSON-like value is logged as its type name. **Rejected:** `repr()`, which would print the content held by an event or settings object.

### L3. Exceptions are logged without their message

- **Decision:** the exception type and the file, line and function of each frame are logged, including causes and groups. Local variables are never logged.
- *Implementation choice:* the message, notes and source lines are not logged either. **Reason:** messages often quote the value that failed. **Rejected:** logging the message and relying on the denylist, which works on keys and cannot see it.
- **Consequence:** the developer adds safe context as fields, for example an error code.

### Files

The module is `log_config.py`, not the plan's `logging.py`, so it cannot be confused with the standard library (owner decision). `.env.example` moves from step B4 to B3.

## Addendum of 2026-12-20 (third): answers on step B3, and CI for step B4

Approved by the project owner in conversation on 2026-12-20, except the items marked *implementation choice*. The text above is unchanged. Verification evidence is in docs/evidence/phase-1/step-B4.md.

### Answers on step B3

- **Token counts stay redacted** in logs, as L2 says. Phase 4 decides whether to exempt exactly `input_tokens`, `output_tokens` and `total_tokens`, for integer values only, when usage logging is built (TBD register).
- **Required remediation before Phase 1 closes:** log frames contain absolute file paths, which show local folder names. It is tracked in docs/PROJECT_STATUS.md and is not part of step B4.
- Redaction by value pattern stays in Phase 3.
- Uncaught exceptions, `print` and handlers that a library attaches itself are an accepted limitation. In Phase 2 the service entry point installs an exception hook that uses the redacting pipeline (TBD register).
- Any undefined variable with the prefix `DRIFTWATCH_` stops startup. CI sets none.
- The implementation choices of the second addendum are accepted. One was missing from it:
  - **L2, nesting cut-off.** Data nested more than about 10 levels deep is logged as `<nested too deeply>`. **Reason:** it stops loops in self-referencing data and bounds the output. **Rejected:** tracking visited objects (stops loops but does not bound the output).

### Repository

- **Decision:** the repository is private and the default branch is `main`.
- **Observed on 2026-12-20:** GitHub reported the repository as **public**. Changing it is the owner's action.
- **Consequence for D10:** its reason "standard runners are free for public repositories" does not apply to a private repository, which uses the account's included minutes. The choice of runners does not change.

### C1. One workflow, `ci`

- **Decision:** it runs on every branch push, on pull requests and by hand. A newer run on the same ref cancels the older one.
- **Reason:** work happens on phase branches before a pull request exists.
- **Rejected:** `pull_request_target` (runs with the base repository's rights on code from a fork); running on `main` only (finds faults too late).

### C2. Least privilege

- **Decision:** `contents: read` is the only permission. No repository secret is used, and the checkout does not keep its token. Every job has a time limit.
- **Reason:** these jobs only read code, so a compromised dependency finds nothing to use.
- **Rejected:** the default token permissions (they depend on a repository setting outside this file).

### C3. Two actions, pinned by commit

- **Decision:** `actions/checkout` v7.0.1 (`3d3c42e5aac5ba805825da76410c181273ba90b1`) and `astral-sh/setup-uv` v10.4.2 (`36300bab3f61b84e19f32b6bd26b7897f3c7e951`). Both tags were verified upstream.
- **Reason:** a tag can be moved; a commit cannot.
- **Rejected:** version tags; more Marketplace actions (more third-party code in the pipeline).
- **Consequence:** the pins are updated by hand. There is no Dependabot in Phase 1.

### C4. Job `checks` on Linux and Windows

- **Decision:** `ubuntu-26.04` and `windows-2025`, both listed as available by actions/runner-images. Each entry runs the locked sync, `poe check`, the build and the wheel check, without caching and without stopping the other entry.
- **Reason:** a clean run each time is evidence for P1-1 and P1-2; the two systems fail for different reasons.
- **Rejected:** caching (proposed in the plan; it saves little here and can hide a missing file), `fail-fast` (hides the second result).

### C5. Job `secret-scan`

- **Decision:** the gitleaks 8.30.1 release file is checked against a SHA-256 committed in the workflow. It then scans the full history and the working tree with the default rules. Any finding fails the job.
- **Reason:** the job fails if the file changes, and a secret removed in a later commit is still found.
- **Rejected:** comparing with the checksum file downloaded in the same job (whoever replaces one can replace both); an allowlist for findings (it hides them).

### C6. The wheel check, `poe verify-wheel` (G4)

- **Decision:** the built wheel is installed into a temporary environment with the versions of `uv.lock` as constraints. Every public module is imported, and the contract files are loaded and checked from the installed package.
- **Reason:** tests run against the source tree and cannot show that the wheel is complete.
- **Rejected:** listing the files in the wheel (does not show that it installs or imports).

### C7. Documentation of the contract

- **Decision:** docs/CONTRACT.md is the reader documentation for P1-6. A test compares its tables with the schema and the registry.
- **Reason:** a hand-written table drifts unless something checks it.
- **Rejected:** the plan's `contracts/README.md` inside the package (less visible to a reader of the repository); a generated document (adds a generator for one page).

## Note of 2026-12-20: repository visibility, deviations and history

Decided by the project owner on 2026-12-20. The text above is unchanged; where it says that the repository is private, this note replaces it.

- **Visibility:** the repository stays **public** for now. The default branch is `main`.
- **Exposure, accepted by the owner:** every push has been public from the first one. Earlier commits, including author email addresses and the personal strings that the privacy scrub removed from the current files, are publicly readable, and no later step removes them.
- **History clean-up:** deferred by owner decision. **Reason:** the exposure already exists and a rewrite would not recall copies. History is not rewritten now.
- **D10:** its reason stands, because standard runners are free for public repositories.
- **Accepted deviation from the Phase 1 plan:** the contract reader page is docs/CONTRACT.md, not `contracts/README.md`.
- **Accepted deviation:** the ruff rules S603 and S607 (starting programs) are off for `scripts/` only.

## Addendum of 2026-12-20 (fourth): CI split, failing-CI proofs and fresh-clone proof (step B5)

Approved by the project owner in conversation on 2026-12-20. The text above is unchanged.

### Owner answers on step B4

- CI gets a step that fails when a contract file is checked out with CRLF line endings.
- The quality checks are separate CI steps, so that the failing one is visible without reading a log.
- Test counts and the number of commits scanned in CI are not guessed. The owner pastes the logs.
- New commits use a GitHub no-reply address. The repository's local Git setting still held another address at the start of B5. The assistant set the no-reply form on the owner's explicit instruction (an exception to ADR-0012 item 5). Earlier commits are not changed.

### C8. One step per check

- **Decision:** `poe check` is replaced in CI by the steps "Format check", "Lint", "Type check" and "Unit and contract tests", followed by "Build wheel" and "Verify wheel". Step and job names are stable. The local `poe check` task is unchanged.
- **Reason:** GitHub's public API shows each step's conclusion, but job logs need a login.
- **Rejected:** one combined step (the cause cannot be seen); one job per check (repeats the install for each).

### C9. Contract files are LF

- **Decision:** a step before "Format check" reads `git ls-files --eol` for the tracked JSON files under the package's `contracts/` folder, prints it, and fails on CRLF or mixed endings in the index or the working tree, or if it finds no file.
- **Reason:** B4 could not observe the line endings of the Windows checkout.
- **Rejected:** relying on `.gitattributes` alone (unobserved); the schema hash test (it ignores line endings by design).

### Proof branches

- `ci-proof/broken-test` adds one failing test. `ci-proof/lint-violation` adds one module with one lint violation. Each has one commit on top of the split workflow.
- They are never merged, never opened as pull requests and not deleted in B5.
- Each must fail at its own step on both systems and pass the secret scan. Any other result is recorded and stops the step.
- **Rejected:** breaking the working branch and reverting (leaves a broken commit in its history).

### Fresh-clone proof

- A clone over HTTPS without credentials into a new temporary folder, with temporary `UV_CACHE_DIR` and `UV_PYTHON_INSTALL_DIR`, following README.md and CONTRIBUTING.md as written. A documentation defect is recorded, not silently fixed.
- **Reason:** shows that the instructions work without this machine's caches.
- **Limit:** the same laptop and the same uv. Linux is covered only by CI.
