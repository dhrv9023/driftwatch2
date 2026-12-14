# DriftWatch: Project Status

- **Last updated:** 2026-12-14
- **Current phase:** Phase 0 (audit, feasibility, architecture freeze): **documentation drafted, awaiting project-owner approval**
- **Next phase:** none authorised. Phase 1 must not start until Phase 0 is approved and Phase 1 is explicitly authorised.

## 1. Where the project really is

| Fact | Evidence |
|---|---|
| The directory is not a Git repository | docs/BASELINE_REPORT.md §1 |
| Only two files existed at audit time: `claude.md` and `docs/roadmap.md` | BASELINE_REPORT.md §1 |
| No code, manifests, tests, CI or deployment files exist | BASELINE_REPORT.md §1-2 |
| Test and build baseline: **NOT RUN (nothing exists)** | BASELINE_REPORT.md §2 |
| Office laptop cannot host the stack (7.9 GB RAM, no GPU, no WSL/Docker/Python/Node/Ollama) | BASELINE_REPORT.md §3 |
| Home laptop (RTX 2050 4 GB, 16 GB RAM, 512 GB SSD) is the owner's statement, **UNVERIFIED** | DEVELOPMENT_ENVIRONMENT.md §3 |

## 2. Release and phase status

| Phase | Release | Status |
|---|---|---|
| 0 Audit and architecture freeze | v1 | Documents written; **pending owner approval** (P0-8) |
| 1 Foundation and contracts | v1 | Not started |
| 2 Database, ingestion, Compose base | v1 | Not started |
| 3 Model gateway, sample RAG, OTel | v1 | Not started |
| 4 Operational observability | v1 | Not started |
| 5 Evaluation and judge validation | v1 | Not started |
| 6 Versioning and release gate | v1 | Not started |
| 6A Live detectors and basic alert model | v1 | Not started (new, ADR-0001/0002) |
| 7 Failure-injection benchmark | v1 | Not started |
| 10A Three UI screens | v1 | Not started (new) |
| 11A v1 hardening, load test, demo | v1 | Not started |
| 8, 11B Classical ML | v1.1 | Not started |
| 9, 10B, 11C Lifecycle, investigation, full UI | v1.2 | Not started |

## 3. Decisions recorded

Accepted (owner-approved amendments): ADR-0001 to ADR-0008 (A1-A8). Proposed, awaiting approval: ADR-0009 to ADR-0014. Index: docs/ADR/README.md.

## 4. Pending actions (none executed)

| Action | Why pending | Who |
|---|---|---|
| Rename `claude.md` to `CLAUDE.md` and `docs/roadmap.md` to `docs/ROADMAP.md`; `git init`; `.gitattributes`; `.gitignore` | Approved in the audit answers, then deferred by the documentation-only Phase 0 prompt (ADR-0012) | Owner to instruct; needs default branch name |
| Create the GitHub repository and set Git identity | Claude cannot create the repository (GitHub connector failed to connect; `gh` absent); identity is the owner's | Owner |
| Audit the home laptop and add its results | Home environment is UNVERIFIED | Owner runs commands in DEVELOPMENT_ENVIRONMENT.md §5 |
| Confirm policy on installing software on the office laptop | UNVERIFIED | Owner |

## 5. Open points needing the owner's confirmation

1. ADR-0002: boundary of the "basic alert model".
2. ADR-0003: which Phase 7 scenarios count as the "classical ML" set (assumed 7, 8, 10).
3. Phase 7: add an LLM-side benign-change control or accept the gap (RISK_REGISTER R-12).
4. ADR-0009, 0010, 0011, 0013, 0014: acceptance of the Proposed decisions.
5. Repository visibility and default branch name.
6. Who will label the judge validation set; whether a second annotator exists.

## 6. Known contradictions and handling

| Item | Handling |
|---|---|
| CLAUDE.md names `docs/ROADMAP.md`; the file on disk is `docs/roadmap.md` | Documents use the on-disk name and note the difference; fix is ADR-0012 |
| Roadmap text still describes the old phase order and criteria | Not edited (instruction). Accepted ADRs override it (CLAUDE.md); superseded text is listed in PHASE_GATES.md §5 |
| Owner approved the rename and `git init`; Phase 0 prompt forbids config and non-documentation changes | Prompt treated as the later and more specific instruction; actions deferred (ADR-0012) |

## 7. Approval record

| Item | Status |
|---|---|
| Phase 0 documents approved by the owner | **Not yet** |
| Date / note | to be filled in by the owner |
