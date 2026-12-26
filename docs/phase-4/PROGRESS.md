# Phase 4 progress

## How to resume

Work only on branch `phase-4/implementation`. Read this file, [PLAN.md](PLAN.md), [RTM.md](RTM.md) and [ADR-0020](../ADR/0020-phase-4-decisions.md). Check that the last pushed commit has green CI (five jobs), then continue with "Next action". Never push `main`, tag, merge, open a pull request or close a gate. Commits use the GitHub no-reply identity and carry no trailer. Before Docker or model work, check that no other project uses ports 3000, 5432, 6379, 8000 or 9090, or holds a model in Ollama. Never edit [OBSERVABILITY-MEASUREMENT.md](OBSERVABILITY-MEASUREMENT.md) after the first measurement run.

## State

| Item | Value |
|---|---|
| Stage | A (plan) done, B next |
| Base commit | `03efd7d` (`main`, tag `phase-3-complete`) |
| Delegated decisions so far | D1 to D24 (PLAN section 3), B1 to B17 (PLAN section 6) |
| Open issues | none |
| Next action | Stage B: redaction fix (B2, B8), kill proofs, privacy matrix |

## Stages

| Stage | Status | Commit | CI run |
|---|---|---|---|
| 0 Recon | done | with stage A | with stage A |
| A Plan | done | see the next stage's entry | see the next stage's entry |

## First check (2026-12-26)

Passed. `origin/main` is `03efd7d`, the merge of `phase-3/implementation`; the tag `phase-3-complete` on origin points at it; CI run 51902559101 on `main` is green, all five jobs.

## Recon (2026-12-26, machine `home`)

| Item | Found |
|---|---|
| System | Windows 11 Home, about 15 GB RAM, 4 GB GPU; on mains power, power plan Balanced |
| Free | about 1 GB RAM with a browser open; 119 GB and 42 GB of disk on the two drives |
| Tools | Git 2.56.1, uv 0.13.17, Python 3.14.11 (through uv), Docker 29.10.2, Compose 5.8.1, Ollama 0.40.25 |
| Docker | started for this work (it was off); VM of about 3.8 GiB; no container running |
| Models installed | `qwen2.5:1.5b`, `qwen2.5:3b`, `qwen2.5:7b`, `phi4-mini`, `granite4:3b`, `nomic-embed-text:v1.5`, `all-minilm:l6-v2`. None loaded, none added |

Suites at `03efd7d` before any change: **1,262 unit, 544 contract, 60 integration, all passed, none skipped**; no container or volume left behind.

## Files read (at `03efd7d`)

CLAUDE.md; CONTRIBUTING.md; README.md; docs: ROADMAP (all phases Phase 4 needs or serves), PHASE_GATES (gates, report format, owner decisions, whole register), ARCHITECTURE, PRODUCT_REQUIREMENTS, RISK_REGISTER, CONTRACT, BASELINE_REPORT (sections 8.2 and 8.3 in detail), DEVELOPMENT_ENVIRONMENT (sections 1 to 3), PROJECT_STATUS; ADR-0001 to ADR-0019 (0003, 0005 to 0007 and 0012 to 0014: the decision sections only); docs/phase-2: PLAN (decisions and gate mapping), api, durability (the parts on the policy and reconciliation), P2-17-PROCEDURE; docs/phase-3: PLAN, PROGRESS, sample-rag, VM-REMEASUREMENT; the Phase 2 and 3 completion reports (in part), P3-12 results; the code of all packages and apps, tests, scripts, migrations, Compose, Collector and CI files.
