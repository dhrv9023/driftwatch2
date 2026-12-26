# Phase 4 progress

## How to resume

Work only on branch `phase-4/implementation`. Read this file, [PLAN.md](PLAN.md), [RTM.md](RTM.md) and [ADR-0020](../ADR/0020-phase-4-decisions.md). Check that the last pushed commit has green CI (five jobs), then continue with "Next action". Never push `main`, tag, merge, open a pull request or close a gate. Commits use the GitHub no-reply identity and carry no trailer. Before Docker or model work, check that no other project uses ports 3000, 5432, 6379, 8000 or 9090, or holds a model in Ollama. Never edit [OBSERVABILITY-MEASUREMENT.md](OBSERVABILITY-MEASUREMENT.md) after the first measurement run.

## State

| Item | Value |
|---|---|
| Stage | closed by the owner on 2026-12-26, PASS WITH LIMITATIONS; merge and tag are next |
| Base commit | `03efd7d` (`main`, tag `phase-3-complete`) |
| Delegated decisions so far | D1 to D24 (PLAN section 3), D25 (ADR-0020, addendum), B1 to B17 (PLAN section 6); accepted by the owner |
| Open issues | none that block; the audit's other findings are in PHASE_GATES section 6 |
| Next action | None for the builder. The owner merges and tags `phase-4-complete`. Do not start Phase 5 |

## Stages

| Stage | Status | Commit | CI run |
|---|---|---|---|
| 0 Recon | done | with stage A | with stage A |
| A Plan | done | `8bfb07e` | 51906077923, green |
| B Redaction (B2, B8) | done; hard rule of P3-6 lifted for code from this branch onwards (dated note in PHASE_GATES) | `1f762e4` | 51909698462, green |
| C Foundations: 3 settings, migration 0003 (B1), profile `observe` with Prometheus and Grafana | done; no new Python dependency, 2 new images | `f81746e` | 51910589963, green |
| D Core: metrics, monitor, pricing, 3 query endpoints, 4 dashboards, 10 alert rules, `metrics.md`, `query-api.md` | done; 2,308 unit and contract tests and 86 integration tests passed; kill proofs KD1 to KD5 | `52878bf` | 51913172520, green |
| E Backlog: B3 to B7, B9 to B11, B13 to B16, stale texts, `poe check-docs`, `DW_TEST_SEED`, README | done; 93 integration tests passed; kill proofs KE1 to KE8, KF1, KF2 | `b080b3d` | 51915647392: four jobs green, integration red (a race in S02, below); green with `1c28eb4` |
| F Proof: both proofs of Phase 4 (stub, live), Phase 2 scenarios and Phase 3 proofs again, privacy matrix, random order, isolation, clean start | done; all proofs passed; [test runs](../evidence/phase-4/outputs/test-runs.txt) | `1c28eb4`, `e26c8a4` | 51920062635, green |
| G Self-review | done: 10 mutations killed, three small gaps found and closed ([self-review](../evidence/phase-4/self-review.md)) | `cdc0333` | 51925310503, green |
| H Records | done: [completion report](../evidence/phase-4/completion-report.md), PROJECT_STATUS, six new register rows; 2,418 unit and contract tests and 96 integration tests passed | `5bc12fa` | 51927075365, green |
| I Measurement | done: 14 runs, three disturbed and repeated, verdict PASS by the delegated criterion ([results](../evidence/phase-4/results.md)) | `b1e4a74` | 51961534907, green |
| J Closeout after the audit | done: F1 and F2 fixed ([completion report](../evidence/phase-4/completion-report.md) section 13) | `d4516fe` | 51975125687, green |

## Changes to audited tests

- **`test_s09_invalid_inputs` (stage B): faster client, same assertions.** The step that must reach the rate limit failed in one full run and in one of three runs alone. It needs more than 500 events in one second, which was 11 new connections one after another; measured rates were 8 to 22 a second with the old code and the new code alike. Four senders now keep their connections. The limit, the 5 s deadline and all checks are unchanged; 5 of 5 runs alone passed afterwards.
- Check that stage B did not slow the API: both images side by side, 600 alternating pairs. New minus old, mean with 95 % interval: 1 event 0.48 ± 0.49 ms; 50 events −0.06 ± 1.17 ms.

- **`test_s02_duplicate_delivery` (stage F): waits one second first.** On the fast CI runner the test before it had used up the 500 events of the same second, and S02's first event got 429. The product was right, the race was in the test since Phase 2.
- **`test_sample_stack.py` (stage F): the test that turns capture off turns it on again**, so the others no longer depend on the order. Assertions are unchanged; a failed question now shows its answer.

## Found by our own checks

- **Redaction, stage E (fixed).** The privacy matrix, extended to dead letters, put all 50 shapes into one text, and one secret stayed. Cause 1: an opening quote that is never closed took the opening quote of the next pair as its end. Cause 2: `;access key:` after an unquoted value lost its first word to that value. Only text with two secrets side by side was affected. Severity S3, like audit F1. Both fixed; now every ordered pair of shapes with eight separators is tested. The stage B statement "no secret found" was true for one secret per text only.
- **Request detail, stage E (improved).** An unknown total did not say which part is known. It now has `known` and `events_without_value`, like the summary.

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
