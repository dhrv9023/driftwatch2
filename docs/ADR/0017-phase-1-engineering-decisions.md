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
