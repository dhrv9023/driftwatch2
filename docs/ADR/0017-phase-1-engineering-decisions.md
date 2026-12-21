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

## Addendum of 2026-12-20 (fifth): remediation of the independent Phase 1 audit

Decided by the project owner in conversation on 2026-12-20, except the items marked *implementation choice*. The text above is unchanged. F1 to F18 are the audit's finding numbers; R1 and R2 are items already required. Evidence is in docs/evidence/phase-1/step-D.md.

### Contract 1.0 is unreleased until the Phase 1 closeout tag

- **Decision:** corrections to contract 1.0 are allowed until that tag, and each is recorded. The version stays 1.0.
- **Checked before the change:** the schema file exists only on `phase-1/foundation` and the two `ci-proof/*` branches. `main` and the only tag, `phase-0-complete`, do not contain it, and there is no GitHub release.
- **Rejected:** publishing a 1.1 for a contract nobody has received. After the tag, D7 applies without exception.

### A6. Bounds on identifiers (F5)

- **Decision:** `citations` holds at most 256 entries. `source_id`, in `citations`, `retrieved_passages` and `documents`, contains no whitespace and no control characters and stays 1 to 128 characters. A breach is `invalid_value`.
- **Reason:** identifiers are accepted while capture is off. Without these rules, an unlimited number of free-text identifiers could carry content.
- **Limit:** this is a ceiling. It bounds what identifiers can carry (at most 256 times 128 characters in `citations`) and does not eliminate it. Phase 2 may set lower runtime limits. `retrieved_passages` and `documents` have no count limit; they are content, rejected while capture is off.
- **Rejected:** accepting the risk and relying on the Phase 2 body-size limit (it bounds bytes, not this route around capture); a narrow identifier alphabet (would refuse file names and URLs that producers may use).
- *Implementation choice:* the schema lists the excluded characters instead of using `\s`, because `\s` differs between regular-expression dialects (for example U+0085 and U+FEFF) and the schema is the language-neutral contract. The list is what `\s`, U+0000 to U+001F and U+007F exclude in the validator. The other C1 controls (U+0080 to U+009F except U+0085) and invisible format characters such as U+200B are still accepted.

### L4. Redaction and logging (F1, F2, F4, F6, F15, F16)

**Named tuples (F1).** An object with `_asdict` is redacted as a mapping, so its field names are judged. **Rejected:** logging its type name (safe, but loses ordinary structured data).

**Arguments are cleaned before formatting (F2).** `%`-style arguments and non-string messages are turned into text when a record is formatted, so redaction by key must happen first. It now does, for structlog and standard-library records: mappings are redacted by key at any depth, strings, numbers and null are kept, and every other object becomes its type name. **Limit, unchanged:** text that is already inside a message string is not recognised. **Consequences:** a UUID, a path or an exception passed as an argument appears as its type name; a redacted value used with `%d` cannot be formatted and gives the safe record of F15. **Rejected:** forbidding `%` arguments by convention (third-party libraries use them).

**Key names (F6).** Before matching, `-` counts as `_` and case is ignored. Substrings added: `passwd`, `pwd`, `passphrase`, `private_key`, `access_key`, `cookie`, `session_id`, `sessionid`, `bearer`, `dsn`, `connection_string`, `database_url`. Exact content keys added: `prompt`, `completion`, `messages`, `message_content`, `page_content`. The `token` rule is unchanged. **Deliberately not added:** `text`, `query`, `input`, `output`, `response`, because they name many ordinary debug fields. **Rejected:** adding them (over-redaction); value patterns (Phase 3).

**`stack_info` (F4).** It stays removed. A test now asserts it.

**Logging never raises (F15).** A format or conversion error (bad format string, argument mismatch, integer too long to convert) is caught by type, and a fixed record with the logger name, level and error type is written instead, with no argument text. **Rejected:** the earlier behaviour (structlog raised into the caller; the standard library wrote only to stderr); catching every exception (would hide programming errors).

**Bounded output (F16).** `[cycle]` marks a container that contains itself along the current path. `_MAX_ITEMS` = 100 entries per container and `_MAX_NODES` = 10,000 values per record; the rest is replaced by `[truncated]`. **Rejected:** the depth limit alone (branching self-references grew exponentially).

- *Implementation choice:* the depth limit of 10 also stays, so that deep data cannot exhaust the stack.
- *Implementation choice:* the record's own `event`, `level`, `logger` and `timestamp` text is never truncated, and a traceback keeps its innermost 100 frames.

### R1. Traceback frame paths

- **Decision:** forward slashes only. A frame in an installed package is logged as `site-packages/<path>`, in the standard library as its module-relative path, in the project relative to the project root, and anywhere else as the file name.
- *Implementation choice:* the project root is the nearest parent of the package that holds `uv.lock`; an installed wheel has none. **Rejected:** the working directory (a process started in a home folder would log paths below it).

### Validator (F3, F7, F14)

- **F3:** an integer too long for Python to convert is rejected as `invalid_value`, as before. Fixtures now cover it.
- **F7:** `bytes` and `bytearray` follow the same UTF-8 and byte-order-mark rules. Any other non-string type raises `TypeError`. **Rejected:** letting `json.loads` guess the encoding of a `bytearray`.
- **F14:** `validate_object` raises `ValueError` for a structure that contains itself or has a non-string key. **Rejected:** returning a registry code (no client can send such a value).
- *Implementation choice:* the exception, `NotJsonError`, is also a `TypeError`, because an existing test and the earlier documentation promise `TypeError` for a non-string key.

### F13. Added to this ADR's "Overrides"

- docs/ROADMAP.md Phase 1 workstream 9: the **integration** test harness is deferred to Phase 2, the first phase with a service to test (owner approval; B1 decision that `tests/integration` is created only when a real test exists). The unit and contract harnesses are delivered. **Rejected:** an empty harness with placeholder tests (reports success while testing nothing).
- The accepted header lines are not edited; this section extends them.

### F12. `types-jsonschema`

- **Decision:** `types-jsonschema==4.26.0.20261220`, a development dependency. It was on the dependency list the owner authorised for step B1.
- **Reason:** type stubs, so that mypy strict can check how `jsonschema` is used.
- **Rejected:** `ignore_missing_imports` (turns checking off for the whole library); `type: ignore` on each use (the same, line by line).

### Other records

- **F11, open:** section 2m and the G2 list of the approved Phase 1 plan cannot yet be checked against the repository, because the plan has not been supplied for committing.
- **F17:** a change to an error code's description is deliberately unguarded by tests. **Reason:** wording may be improved without a contract change. **Rejected:** pinning descriptions by hash. The rule that a code's meaning does not change is kept by review.
- **F18:** a name repeated in `.env` silently takes the last value. Accepted: it is the common convention.
- **F18:** `cancel-in-progress` also applies to `main`. Accepted; CI is not changed.
- **History clean-up:** decide before the repository is first linked from a resume or application, and no later than Phase 11A. History is not rewritten now.

## Addendum of 2026-12-20 (sixth): identifier characters, and follow-ups to the remediation

Decided by the project owner on 2026-12-20, except the items marked *implementation choice*. The text above is unchanged.

### A7. Characters refused in `source_id` (follow-up to F5 and A6)

- **Decision:** beyond whitespace, the C0 controls and DEL, a `source_id` refuses the C1 controls (U+0080 to U+009F); the space, line and paragraph separators U+00A0, U+1680, U+2000 to U+200A, U+2028, U+2029, U+202F, U+205F and U+3000; the invisible format and bidirectional characters U+00AD, U+180E, U+200B to U+200F, U+202A to U+202E, U+2060 to U+2064, U+2066 to U+206F and U+FEFF; and the tag characters U+E0000 to U+E007F. A breach is `invalid_value`. The length stays 1 to 128 code points.
- **Reason:** identifiers are accepted while capture is off and are read by people. Invisible characters can hide text in them, reorder how they are displayed or make two different identifiers look the same.
- **Rejected:** relying on A6 alone (leaves all of these accepted); an ASCII-only alphabet (refuses legitimate accented and non-Latin identifiers).
- **Limit:** this is a list, not a definition of "invisible". Other code points that render as nothing, such as variation selectors, U+034F and U+3164, are still accepted.
- The correction is to version 1.0, which is still unreleased (fifth addendum). Before the change it was checked again that neither `main` nor the only tag contains the schema and that there is no GitHub release.

### Where the tag-character rule is enforced

- *Implementation choice:* U+E0000 to U+E007F is a **boundary-only rule**, enforced by the Python validator and by the Pydantic view, not by the schema's `pattern`. Its issue has no `keyword`. Every other range is in the `pattern`.
- **Reason:** these code points lie outside the Basic Multilingual Plane. A literal range works in Python and in an ECMA-262 engine using the `u` flag; without that flag ECMA-262 reads it as UTF-16 halves, forming an out-of-order range that is a syntax error. The `\u{E0000}` form is not supported by Python. JSON Schema does not require the `u` flag, so no single pattern is portable. This follows from the two specifications; no ECMA-262 engine was run (no Node toolchain).
- **Rejected:** the literal range in the pattern (the whole schema would fail to load in some engines); a surrogate-pair pattern (matches nothing in Python).
- **Consequence:** another language that uses the schema alone accepts tag characters and must add this rule. docs/CONTRACT.md says so.

### Log output boundaries (Phase 2)

- Individual strings in log output have no length limit.
- An exception other than a format or conversion error, raised by an unusual caller object while a record is formatted (for example a mapping whose `items()` raises `RuntimeError`), is not caught and can reach the caller. **Reason:** catching every exception would hide programming errors (L4). Both are in the TBD register for Phase 2.

### F11, still open

The approved Phase 1 plan was requested for committing as docs/evidence/phase-1/phase-1-plan.md. The message that asked for it held only a placeholder, so no file was added, nothing was reconstructed, and section 2m and the G2 list remain unverifiable from the repository.

## Addendum of 2026-12-20 (seventh): F11 closed by owner attestation

The text above is unchanged.

### F11: CLOSED BY OWNER ATTESTATION (not fixed)

The original text of the approved Phase 1 plan could not be recovered. It has not been reconstructed, and no plan file exists in the repository.

The owner attests, in these words (2026-12-20):

> I confirm that the tracked file list and the 17 error codes in the registry are what I approved in the Phase 1 plan, and I could not recover the plan's original text.

- **This is weaker than a committed plan.** Nothing in the repository lets a reader check the two lists below against what was approved. Any future disagreement is resolved by the owner.
- **Rejected:** reconstructing the plan from the repository (it would agree with the repository by construction and prove nothing); leaving F11 open with no prospect of the text.
- **Not covered:** the attestation speaks of the file list and the error codes only. The plan's other content, and its decisions, remain checkable only where this ADR or the step evidence records them.

### Differences from the plan that the repository already records

These were recorded while the plan was in use and stay as recorded:

- `log_config.py` and `test_log_config.py` instead of the plan's logging names (second addendum; step-B3.md).
- `docs/CONTRACT.md` instead of the plan's `contracts/README.md` (third addendum; step-B4.md).
- `scripts/verify_wheel.py`, which the plan does not name (step-B4.md).
- No CI caching, although the plan proposed it (third addendum).

### The tracked file list at `ef76c60` (66 files)

It includes documents from Phase 0 and files added after the plan was approved, such as step evidence.

```text
.env.example
.gitattributes
.github/workflows/ci.yml
.gitignore
.python-version
CLAUDE.md
CONTRIBUTING.md
README.md
docs/ADR/0001-live-llm-detectors.md
docs/ADR/0002-basic-alert-model-before-phase-7.md
docs/ADR/0003-classical-ml-scenarios-to-phase-8.md
docs/ADR/0004-redis-aof-durability-and-no-trim-of-unprocessed.md
docs/ADR/0005-release-gate-aa-repeats-uncertainty.md
docs/ADR/0006-judge-minimum-accuracy-and-advisory-status.md
docs/ADR/0007-release-scoping-v1-v1.1-v1.2.md
docs/ADR/0008-docker-compose-from-phase-2.md
docs/ADR/0009-stack-and-service-topology.md
docs/ADR/0010-local-first-inference-and-provider-boundary.md
docs/ADR/0011-two-machine-development-model.md
docs/ADR/0012-repository-hygiene-and-repository-actions.md
docs/ADR/0013-defer-frontend-toolchain-to-phase-10a.md
docs/ADR/0014-sample-use-cases.md
docs/ADR/0015-postgresql-outage-does-not-consume-retry-budget.md
docs/ADR/0016-scope-decisions-from-phase-0-remediation.md
docs/ADR/0017-phase-1-engineering-decisions.md
docs/ADR/README.md
docs/ARCHITECTURE.md
docs/BASELINE_REPORT.md
docs/CONTRACT.md
docs/DEVELOPMENT_ENVIRONMENT.md
docs/PHASE_GATES.md
docs/PRODUCT_REQUIREMENTS.md
docs/PROJECT_STATUS.md
docs/RISK_REGISTER.md
docs/ROADMAP.md
docs/evidence/phase-0/completion-report.md
docs/evidence/phase-1/environment.md
docs/evidence/phase-1/step-B1.md
docs/evidence/phase-1/step-B2.md
docs/evidence/phase-1/step-B3.md
docs/evidence/phase-1/step-B4.md
docs/evidence/phase-1/step-B5.md
docs/evidence/phase-1/step-D.md
packages/core/pyproject.toml
packages/core/src/driftwatch_core/__init__.py
packages/core/src/driftwatch_core/contracts/errors/v1.json
packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json
packages/core/src/driftwatch_core/errors.py
packages/core/src/driftwatch_core/events.py
packages/core/src/driftwatch_core/log_config.py
packages/core/src/driftwatch_core/py.typed
packages/core/src/driftwatch_core/settings.py
packages/core/src/driftwatch_core/validation.py
pyproject.toml
scripts/verify_wheel.py
tests/contract/fixtures/base_event.json
tests/contract/fixtures/boundary.json
tests/contract/fixtures/invalid.json
tests/contract/fixtures/valid.json
tests/contract/test_contract_docs.py
tests/contract/test_error_registry.py
tests/contract/test_event_contract.py
tests/unit/test_log_config.py
tests/unit/test_settings.py
tests/unit/test_smoke.py
uv.lock
```

### The error codes in the registry at `ef76c60` (17)

1. `malformed_json`
2. `unsupported_schema_version`
3. `missing_field`
4. `invalid_type`
5. `invalid_value`
6. `unknown_field`
7. `conditional_field_violation`
8. `attributes_limit_exceeded`
9. `content_capture_disabled`
10. `payload_too_large`
11. `batch_too_large`
12. `rate_limited`
13. `unauthorized`
14. `queue_unavailable`
15. `backpressure`
16. `persistence_constraint_violation`
17. `retries_exhausted`

## Addendum of 2026-12-21 (eighth): findings of the closing self-audit

Decided by the project owner on 2026-12-21, except the items marked *implementation choice*. The text above is unchanged. N1 to N11 are the finding numbers of a self-audit of `6acb5c2`; it was run by the same session that built the fixes, so it is **not** an independent validation.

### L4, correction: which arguments keep their value (N1)

The fifth addendum says that of the arguments to be formatted, "strings, numbers and null are kept". The code kept only `int`, `float` and `bool`, so a `Decimal` or `Fraction` became its type name and `%.2f` failed, replacing the whole record.

- **Decision, replacing that sentence:** a `str` is kept as its own characters; `None` and every `numbers.Number` instance (`int`, `float`, `bool`, `complex`, `Decimal`, `Fraction` and any class registered as a number) are kept as themselves; mappings, named tuples, lists, tuples and sets are cleaned entry by entry; every other object becomes its type name. A non-finite `float` inside a container is written as text. The same rule applies inside containers that are arguments. Fields that are not arguments are unchanged: there a `Decimal` still appears as its type name.
- **Reason:** `%d` and `%.2f` need the number.
- **Limit:** a subclass of a number type that defines its own text form is formatted with it.
- **Rejected:** converting numbers to `float` (loses precision); a list of accepted classes (leaves out other number types).
- Other objects, such as datetime values and UUIDs, stay type names for safety: their text is produced by their own code and cannot be judged by key. A caller can convert them to `str` first.

### L2 and L4: names without separators (N3)

- **Decision:** key names are compared in lower case with `_`, `-`, `.` and spaces removed, against the listed names treated the same way. `privateKey`, `connectionString` and `inputText` are therefore redacted. Everything redacted before is still redacted.
- **Accepted over-redaction, failing safe:** matching on parts now also reaches across word boundaries, for example `fields_name` (contains `dsn`). `text`, `query`, `input`, `output` and `response` are still kept.
- **Rejected:** splitting camelCase into words (misses run-together forms); listing each spelling.

### How a cleaned record is recognised (N4)

- **Decision:** the structlog chain attaches a module-private object to its records, and only a record carrying that object, compared by identity, skips cleaning. The earlier test, the presence of `_logger`, could be met by any caller through `extra=`. `_logger` and `_name` are removed from a standard-library record before it is formatted.
- *Implementation choice.* **Rejected:** a boolean attribute (a caller can set it); inspecting the type of `msg` (a caller can pass a dictionary).

### A caller field named `exception` (N5)

- **Decision:** only exception data that the logger itself produced is rendered as a traceback. A caller's field keeps its name in JSON. In console format, where the renderer prints `exception` and `stack` as raw text, a caller's field of either name is written as `exception_field` or `stack_field`. If a record has both a real exception and a caller field `exception`, the field is written as `exception_field` in both formats.
- *Implementation choice:* `stack` has the same fault in console format and is handled with it. **Rejected:** overwriting the caller's field (loses data silently).

### The three mutations that changed nothing observable

| Mutation | Finding | Evidence |
|---|---|---|
| Cleaning of the structlog event removed | **Untested behaviour**, not redundant | Without it, a `str` subclass used as the event prints what its `__str__` or `__mod__` returns (console format, or with arguments). A test is added |
| `show_locals=True` | **Untested behaviour** | The written record is the same, but the `__repr__` of every local then runs during logging. A test is added |
| `.env` read as `utf-8` instead of `utf-8-sig` by the settings source | **Redundant** with the installed library | python-dotenv's parser removes a leading byte order mark itself. The existing byte-order-mark test passes either way. The code is kept: removing it would rely on a detail of a library |

### Other records

- **N11, accepted:** the cap of 100 entries applies to containers, not to the top-level keyword fields of a record. The budget of 10,000 values still bounds them.
- **N10:** `print` and handlers that a library attaches itself bypass the redacting pipeline. They have their own Phase 2 row in the TBD register.
- **N7, deviation:** the step evidence files of Phase 1 do not follow PHASE_GATES section 1.1 in full (local dates, summaries instead of saved output files). They are not rewritten. The completion report follows section 1.1.

### F11, clarification of the seventh addendum (N9)

The attestation covers the file list of the approved plan plus the evidence and remediation files added later by approved steps, and the 17 error codes. It does not cover the plan's other decisions.

## Addendum of 2026-12-21 (ninth): correction on the byte order mark

Decided by the project owner on 2026-12-21. The text above is unchanged.

The eighth addendum calls mutation (c) **redundant**. That mutation changed one of the two places in `settings.py` that read `.env` with `utf-8-sig`: the settings source (`env_file_encoding`). For that line the finding holds: python-dotenv removes a leading mark itself, and no behaviour changes without it.

It was wrong to let that stand for the byte-order-mark rule as a whole. The second place, `_unparsed_names`, is **untested behaviour, not redundant code**, and the owner's decision is that the rule is not redundant.

- **Why python-dotenv does not cover it:** `_unparsed_names` is the project's own check for lines python-dotenv skips with only a warning. It reads the file itself. Read as plain `utf-8`, a leading mark stays in front of the first name, the check does not match it, and a file whose first line is malformed loads silently with defaults. That is a fail-open path in a fail-closed design.
- **Now guarded by** `test_a_malformed_first_line_stops_startup` in `tests/unit/test_settings.py`, which fails for the four cases with a mark when the line reads plain `utf-8`. `test_a_file_with_or_without_a_mark_loads` and `test_an_unknown_name_on_the_first_line_stops_startup` pin the neighbouring behaviour; they pass either way, because python-dotenv covers them.
- **Unchanged:** `settings.py`. Both lines are kept.

## Addendum of 2026-12-21 (tenth): closing audit, fixes and corrections

Decided by the project owner on 2026-12-21, except the items marked *implementation choice*. The text above is unchanged. M1 to M12 are the finding numbers of the independent closing audit of `6ae3b87`.

### S3 and F18, correction (M1)

S3 says that startup fails closed and that the same rules apply to `.env`. **That was false for a malformed redefinition until this fix.** A line that python-dotenv could not parse was reported only if its name parsed nowhere else in the file. Otherwise the earlier value stayed in force: a later, malformed line meant to empty the capture allowlist left content capture on.

The fifth addendum says that a name repeated in `.env` silently takes the last value. **That holds for well-formed lines only.** Before this fix a malformed last line did not take effect and startup did not stop.

- **Decision:** a statement that python-dotenv cannot parse stops startup if any of its lines begins with a `DRIFTWATCH_` name, in any case, after an optional `export`. The error gives the name, or the line number when the name also parsed elsewhere, and never a value or the text of the line. Well-formed repeated names still take the last value. Other lines are ignored as before.
- *Implementation choice:* the failed statements come from `dotenv.parser.parse_stream`, which also feeds the settings source. **Rejected:** counting how often each name occurs (a value that spans lines would need a second parser); failing on every unparsed line (stops startup for unrelated content).
- **Consequence:** `settings.py` now imports python-dotenv, which `driftwatch-core` receives through `pydantic-settings` and does not declare. No dependency was added; `uv.lock` pins the version. `parse_stream` is not a documented interface, so an upgrade must keep the M1 tests green.

### F2, correction (M5)

A `str` subclass inside a container that was an argument kept its class, so `%` formatting called its `__repr__`. **Decision:** while arguments are cleaned, every string at any depth, dictionary keys included, becomes a plain `str` with the same characters. Field values that are not arguments are unchanged; that accepted limit stays.

### N11, correction (M7)

The eighth addendum says that the budget of 10,000 values still bounds the top-level keyword fields. **It does not bound them.** Past the budget each value becomes `[truncated]`, but every key is still written: 200,000 fields gave 200,004 keys and about 5 MB. A cap on top-level keys is a Phase 2 row of the TBD register.

## Addendum of 2026-12-21 (eleventh): applied migrations are not edited

**Decision (owner, 2026-12-21):** never edit a migration that has been applied; fix forward with a new migration. The rule is in CONTRIBUTING.md, "Database migrations", and applies with D9 from Phase 2. It completes the "migration discipline" that gate P1-12 requires to be documented. The gate text did not change.

**Reason:** a database that has already applied a migration does not run it again, so an edit leaves existing and new databases with different schemas. **Rejected:** editing the applied migration and resetting local databases (the difference stays hidden on any database that is not reset).
