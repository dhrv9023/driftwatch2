# DriftWatch: Phase 0 Completion Report

Format: roadmap section 5 ("Required phase completion report").
Date: 2026-12-14 (local time +05:30). Machine: `office` (see docs/DEVELOPMENT_ENVIRONMENT.md). Kind: documentation only; no `stub`, `fixture` or `live-model` result exists.

## 1. Verdict

**PASS WITH LIMITATIONS.**

- An independent audit of the Phase 0 documents on 2026-12-14 returned PASS WITH LIMITATIONS and 21 defects (D1-D21). All 21 were then addressed (section 9). A re-audit on 2026-12-18 returned PASS WITH LIMITATIONS: 17 fixed, 4 partial (D1, D6, D8, D13), none unfixed, plus seven small findings (N1-N7: an ADR-0010 "accepted" slip in the TBD rule, untagged Proposed-ADR citations in DEVELOPMENT_ENVIRONMENT, PRODUCT_REQUIREMENTS and RISK_REGISTER, a Phase 2 gate asserting query-endpoint 503 before any query endpoint exists, an undefined "poison", a stale "no repository" in P0-1 and blocker B-1, and unclear version-label wording in P4-9). N1-N6 were then corrected in documentation. This re-audit was run by Claude in the same session family, not by an independent party.
- Gate P0-8 (project-owner approval) is **open**: nothing in this phase is approved yet.
- ADRs 0009-0014 are **Proposed**, not Accepted. Gates that rely on them are tagged `[pending ADR-00NN]`.

## 2. Scope implemented

Documentation only: repository and environment audit (read-only), baseline report, product requirements, architecture, phase gates, development environment, risk register, project status, and 14 ADRs. No code, schema, configuration, dependency or installation.

## 3. Files added and changed

Added by Phase 0 (original writing): docs/PROJECT_STATUS.md, docs/PRODUCT_REQUIREMENTS.md, docs/ARCHITECTURE.md, docs/PHASE_GATES.md, docs/DEVELOPMENT_ENVIRONMENT.md, docs/RISK_REGISTER.md, docs/BASELINE_REPORT.md, docs/ADR/README.md, docs/ADR/0001 to 0014 (22 files).

Added by remediation: docs/evidence/phase-0/completion-report.md (this file).

Changed by remediation: docs/PHASE_GATES.md, docs/ARCHITECTURE.md, docs/PRODUCT_REQUIREMENTS.md, docs/DEVELOPMENT_ENVIRONMENT.md, docs/RISK_REGISTER.md, docs/BASELINE_REPORT.md (addendum section 8), docs/ADR/0008-docker-compose-from-phase-2.md (one rejection reason), docs/ADR/0013-defer-frontend-toolchain-to-phase-10a.md (one label).

Pre-existing files, unchanged (SHA-256 identical to the audit-time values in BASELINE_REPORT.md section 1): `claude.md`, `docs/roadmap.md`.

File listing (25 files, all `.md`): the two pre-existing files, the 22 files above, and this report.

## 4. Architecture decisions made or changed

- Accepted (owner-approved amendments A1-A8): ADR-0001 to ADR-0008.
- Proposed, awaiting owner decision: ADR-0009 (stack and topology), 0010 (local-first inference), 0011 (two-machine model), 0012 (repository hygiene, actions pending), 0013 (defer frontend toolchain), 0014 (sample use cases).
- Changed during remediation: ADR-0008 no longer uses the unverified claim that Redis has no official native Windows build as a rejection reason (the official page does not say it). ADR-0013's "Overrides" label now says it applies only if accepted. No Proposed ADR was marked Accepted.
- Gate-level decisions recorded in the remediation (owner instructions): v1 CLI is `health`, `eval run`, `release check`, `benchmark run`; request-detail API in Phase 4 (F-45); comparison API in Phase 6 (F-46); Phase 6A uses its own fixture or replay injection; Phase 8 detections create alerts in the Phase 6A alert model with typed non-request evidence; every TBD is fixed before dependent implementation and before any result is seen.

## 5. Exact commands executed

Audit-time commands (read-only) are recorded in docs/BASELINE_REPORT.md sections 1, 3 and 7. Commands executed for the independent validation and the remediation, in PowerShell or bash on the office laptop:

1. `Get-ChildItem -Recurse -File` and `Glob **/*` (file inventory; these do not list hidden files); `git rev-parse --is-inside-work-tree` at audit time (result: not a git repository). After remediation: `git rev-parse --show-toplevel`, `git branch --show-current`, `git log`, `git status --short`, `git ls-files`, `git diff --stat` (read-only).
2. `Get-FileHash claude.md, docs\roadmap.md -Algorithm SHA256`, before and after the edits.
3. Environment re-probe: `Get-CimInstance Win32_OperatingSystem`, `Win32_Processor`, `Win32_VideoController`, `Win32_LogicalDisk`, `Win32_ComputerSystem`; `Get-Command` for 23 tool names; `git --version`; `git config --global` for `user.name`, `user.email`, `core.autocrlf`; `python --version`; `wsl --status`; `Get-NetTCPConnection -State Listen`; `Invoke-WebRequest http://127.0.0.1:11434/api/tags`; registry `LongPathsEnabled`; `Test-Path` for Docker, PostgreSQL and `.ollama` directories.
4. CR/LF byte counts of the two original files; `$PSVersionTable.PSVersion`; `bash --version`.
5. Regex and `Select-String` consistency checks over docs/ (ADR link resolution, feature-ID set comparison, gate-ID duplicates, stale-phrase search).
6. `Copy-Item` of the repository to a scratch folder before editing (for the before/after diff).
7. `curl -sL https://redis.io/docs/latest/operate/oss_and_stack/install/archive/install-redis/install-redis-on-windows/` and a text search of the saved page (D21). Only the public URL was sent.

## 6. Test results with counts

Passed: 0. Failed: 0. Skipped: 0. **NOT RUN: not applicable, no tests, code or test commands exist.** No result in this report is a test result.

Documentation consistency checks (these are checks of the documents, not tests of software): 52 feature IDs in PRODUCT_REQUIREMENTS.md and 52 in PHASE_GATES.md section 4, sets identical; 149 gate rows with no duplicate ID; 14 of 14 ADR links resolve; no stale authority wording remains.

## 7. Build, type and lint results

**NOT RUN:** no code, manifests or configuration exist.

## 8. Manual validation performed

Full read of docs/roadmap.md and every Phase 0 document; line-number citations in BASELINE_REPORT.md section 5 checked against the roadmap; environment claims re-run and compared; official Redis documentation page fetched and read for D21.

## 9. Remediation of audit defects D1-D21

All 21 addressed in documentation only. Decisions that went beyond the audit's wording:

- D9 extends the 6A alert evidence references to be typed and extensible. ADR-0002 (Accepted) already allows a "detector evidence payload", so its text was not edited; the owner may wish to confirm this reading.
- D6 (TBD rule) is worded so that values an accepted ADR says are chosen by measurement (Redis fsync policy, local models) are fixed by a recorded measurement step whose procedure is written first, rather than being fixed before any measurement exists.
- D18: WCAG 2.2 AA is proposed, not accepted; the owner confirms it before Phase 10A.
- D21: the Redis claim could not be verified and was removed as a rejection reason.

## 10. Known gaps and risks

1. **P0-8 open:** owner approval is not recorded (PROJECT_STATUS.md section 7).
2. **ADRs 0009-0014 not accepted.** Until accepted, the roadmap governs the points they cover.
3. **Home laptop unverified** (hardware stated by the owner, software unknown). Phase 2 feasibility (Docker/WSL2, 16 GB RAM, 4 GB VRAM) is untested (RISK_REGISTER R-01, R-02).
4. **Repository appeared during remediation.** At audit time there was no repository. Between the audit and the remediation the owner ran `git init` on branch `main` and made one commit, `50eae5e` "docs: Phase 0 baseline before remediation" (2026-12-14 15:46 +05:30), which is the pre-remediation state. This was not done by Claude. The remediation is uncommitted (`git status`: 8 modified files, 1 untracked folder). Files are still tracked as `claude.md` and `docs/roadmap.md` (case-only rename not done). PROJECT_STATUS.md and ADR-0012 still describe the repository as absent and the `git init` as pending; they have not been updated (not part of D1-D21) and need the owner's decision.
5. "Accepted" status of ADR-0001 to 0008 rests on the ADR text; no separate approval record exists.
6. The PostgreSQL-outage retry-budget policy (ARCHITECTURE.md section 5, P2-4) is a design requirement stated in these documents, not in an Accepted ADR; roadmap Phase 2 asks only for retry and backoff.
7. Owner open points in PROJECT_STATUS.md section 5 remain open.
8. The post-remediation re-audit (2026-12-18) was done by Claude and the follow-up fixes (N1-N6) have not been re-checked by anyone else.
9. PROJECT_STATUS.md (line 11) and ADR-0012 (line 10) still say the directory is not a Git repository; both are unchanged and need the owner's decision.

## 11. Evidence paths

docs/BASELINE_REPORT.md (sections 1-8), docs/DEVELOPMENT_ENVIRONMENT.md, docs/PHASE_GATES.md, docs/ARCHITECTURE.md, docs/PRODUCT_REQUIREMENTS.md, docs/RISK_REGISTER.md, docs/ADR/. No screenshots or recordings exist or were claimed.

## 12. Confirmation

No future phase was implemented. No code, schema, configuration, dependency or installation was created. `docs/roadmap.md` and `claude.md` were not edited. Claude committed and pushed nothing; the single existing commit is the owner's.

## 13. Recommended next phase (not started)

Phase 1 (repository foundation and contracts), after the owner: approves or rejects ADR-0009 to 0014; decides the ADR-0012 actions (default branch name, repository visibility, Git identity); audits the home laptop with the commands in DEVELOPMENT_ENVIRONMENT.md section 5; and explicitly authorises Phase 1.
