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
