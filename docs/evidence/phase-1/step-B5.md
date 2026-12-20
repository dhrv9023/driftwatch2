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
