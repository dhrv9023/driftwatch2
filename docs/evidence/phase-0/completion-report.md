# DriftWatch: Phase 0 Completion Report

Format: roadmap section 5 ("Required phase completion report").
Date: first written 2026-12-14 (local time +05:30), revised 2026-12-18 (remediation, commit `ca6046a`; section 14). Sections 1 to 13 describe the state of 2026-12-14 unless a statement is dated otherwise; section 14 supersedes them where they differ. Machine: `office` for the 2026-12-14 audit and writing, `home` for the 2026-12-18 probes and changes (see docs/DEVELOPMENT_ENVIRONMENT.md). Kind: documentation only; no `stub`, `fixture` or `live-model` result exists.

## 1. Verdict

**PASS WITH LIMITATIONS.**

- An independent audit of the Phase 0 documents on 2026-12-14 returned PASS WITH LIMITATIONS and 21 defects (D1-D21). All 21 were then addressed (section 9). A re-audit on 2026-12-18 returned PASS WITH LIMITATIONS: 17 fixed, 4 partial (D1, D6, D8, D13), none unfixed, plus seven small findings (N1-N7: an ADR-0010 "accepted" slip in the TBD rule, untagged Proposed-ADR citations in DEVELOPMENT_ENVIRONMENT, PRODUCT_REQUIREMENTS and RISK_REGISTER, a Phase 2 gate asserting query-endpoint 503 before any query endpoint exists, an undefined "poison", a stale "no repository" in P0-1 and blocker B-1, and unclear version-label wording in P4-9). N1-N6 were then corrected in documentation. This re-audit was run by Claude in the same session family, not by an independent party.
- Gate P0-8 (project-owner approval): **the owner approved the Phase 0 documents as baseline v1.0 on 2026-12-18; ADRs 0001-0016 are Accepted** (updated; see section 14).
- A closing audit on 2026-12-18 (judging each defect against the original text of D1-D21) returned PASS WITH LIMITATIONS: D1-D21 and N1-N7 all fixed, plus six S3 and five S4 findings, which were resolved the same day (section 14.6). It was run by Claude, not by an independent party.
- ADRs 0009-0016 are **Accepted** (2026-12-18); no ADR is Proposed. (This section originally recorded 0009-0014 as Proposed; see section 14.)

## 2. Scope implemented

Documentation only: repository and environment audit (read-only), baseline report, product requirements, architecture, phase gates, development environment, risk register, project status, and 14 ADRs (16 on 2026-12-18). No code, schema, application configuration, dependency or installation; the only non-documentation files are `.gitattributes` and `.gitignore` (ADR-0012).

## 3. Files added and changed

Added by Phase 0 (original writing): docs/PROJECT_STATUS.md, docs/PRODUCT_REQUIREMENTS.md, docs/ARCHITECTURE.md, docs/PHASE_GATES.md, docs/DEVELOPMENT_ENVIRONMENT.md, docs/RISK_REGISTER.md, docs/BASELINE_REPORT.md, docs/ADR/README.md, docs/ADR/0001 to 0014 (22 files).

Added by remediation: docs/evidence/phase-0/completion-report.md (this file).

Changed by remediation: docs/PHASE_GATES.md, docs/ARCHITECTURE.md, docs/PRODUCT_REQUIREMENTS.md, docs/DEVELOPMENT_ENVIRONMENT.md, docs/RISK_REGISTER.md, docs/BASELINE_REPORT.md (addendum section 8), docs/ADR/0008-docker-compose-from-phase-2.md (one rejection reason), docs/ADR/0013-defer-frontend-toolchain-to-phase-10a.md (one label).

Pre-existing files, unchanged (SHA-256 identical to the audit-time values in BASELINE_REPORT.md section 1): `claude.md`, `docs/roadmap.md`.

File listing on 2026-12-14 (25 files, all `.md`): the two pre-existing files, the 22 files above, and this report. File listing on 2026-12-18 (29 files): 27 `.md` files (those 25, ADR-0015 and ADR-0016) plus `.gitattributes` and `.gitignore` (ADR-0012); see section 14.5.

## 4. Architecture decisions made or changed

*Written 2026-12-14; the status of ADRs 0009-0014 changed on 2026-12-18 (section 14).*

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

Documentation consistency checks as of 2026-12-14 (these are checks of the documents, not tests of software; the counts as of 2026-12-18 are in section 14.5): 52 feature IDs in PRODUCT_REQUIREMENTS.md and 52 in PHASE_GATES.md section 4, sets identical; 149 gate rows with no duplicate ID; 14 of 14 ADR links resolve; no stale authority wording remains.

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

*Written 2026-12-14. Items 1, 2, 3, 4, 6 and 9 were resolved or changed on 2026-12-18; see section 14.*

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

No future phase was implemented. No code, schema, application configuration, dependency or installation was created; the only non-documentation files are the repository-hygiene files `.gitattributes` and `.gitignore` (ADR-0012, section 14.3). `docs/roadmap.md` and `claude.md` were not edited (their content is unchanged; they were renamed on 2026-12-18). Nothing was committed or pushed by the 2026-12-18 changes; commits `50eae5e` and `ca6046a` pre-date them.

## 13. Recommended next phase (not started)

Phase 1 (repository foundation and contracts), after the owner: approves or rejects ADR-0009 to 0014; decides the ADR-0012 actions (default branch name, repository visibility, Git identity); audits the home laptop with the commands in DEVELOPMENT_ENVIRONMENT.md section 5; and explicitly authorises Phase 1. *(Updated 2026-12-18: ADR-0009 to 0016 are accepted and the home laptop is audited; what remains is in section 14.4.)*

## 14. Update of 2026-12-18: re-audit outcome and the approval change

Sections 1 to 13 were first written on 2026-12-14 and revised on 2026-12-18 for the remediation (commit `ca6046a`); statements in them about repository state, ADR status, counts and approval describe the state at that writing and are superseded by this section. Sections 1, 4 and 10 carry pointers to it. This section records what changed afterwards. It is documentation only and was written by Claude; nobody independent has checked it.

### 14.1 Re-audit outcome (2026-12-18)

**PASS WITH LIMITATIONS.** Of the 21 original defects (D1-D21): **17 fixed, 4 partial, none unfixed**. The four partial ones were D1, D6, D8 and D13. The re-audit also raised seven small findings, **N1 to N7**. It was run by Claude in the same session family, not by an independent party.

### 14.2 What the 2026-12-18 documentation change did

| Finding | Subject (as recorded in section 1 or in the owner's instruction) | Resolved by |
|---|---|---|
| N1 | ADR-0010 cited as "accepted" in the TBD rule while Proposed | ADR-0010 is now Accepted; the TBD rule (PHASE_GATES section 1, rule 5) no longer carries a pending-ADR tag |
| N2 | Untagged Proposed-ADR citations in DEVELOPMENT_ENVIRONMENT, PRODUCT_REQUIREMENTS, RISK_REGISTER | ADRs 0009-0014 are Accepted, so the "Proposed" wording was removed in every document; at that time only ADR-0015 was Proposed and its reliance was tagged; the tags were removed when ADR-0015 was accepted (section 14.3) |
| N3 | A Phase 2 gate asserted the query-endpoint 503 before any query endpoint exists | P2-7 limited to ingestion still accepting and readiness reporting degraded; the 503 is tested in P4-7 |
| N4 | "Poison" undefined | Defined on 2026-12-18 in P2-7; since the closing changes "stable error code" is defined only in P1-6 and "poison message" only in ADR-0015, and P2-7 refers to both |
| N5 | Stale "no repository" and "Docker networking unverified" statements | P0-1, DEVELOPMENT_ENVIRONMENT B-1 and section 6.4, PROJECT_STATUS and BASELINE_REPORT updated; new BASELINE_REPORT section 8.4 |
| N6 | Unclear version-label wording in P4-9 | P4-9 states that version references are plain labels from the event contract, not registry entries |
| N7 | This report did not carry the re-audit outcome or the approval change | This section |
| D6 | TBD rule only partly fixed | See N1: the rule's reference to a Proposed ADR is removed |
| D8 | Partial; see the note below | The stale Proposed, pending and settled claims about ADRs 0009-0014 are removed (the same change as N1 and N2) |
| D1 | Partial: authority claims in PHASE_GATES, PRODUCT_REQUIREMENTS and ARCHITECTURE exceeded CLAUDE.md and rested on unaccepted ADRs (wording from the closing audit's REPORT 1, which is not stored in the repository) | The three headers now say only an accepted ADR overrides the roadmap; ADR-0009 to 0014 were then accepted (2026-12-18), so the gates that cite them rely on accepted ADRs. Judged FIXED by the closing audit |
| D13 | Partial: ARCHITECTURE section 5 promised behaviour that no gate asserted (PostgreSQL outage, query-endpoint 503) | P2-7 states the expected outcomes, P4-7 holds the 503 check, P2-4 (a) to (c) cover the outage, drain and reconciliation. Judged FIXED by the closing audit |

Note on D8: the mapping of D8 to the stale-ADR-status clean-up comes from the owner's instruction for this change, which groups it with N1 and N2. The audit text for D8 is not in the repository.

### 14.3 Other changes

- **ADR statuses:** ADR-0009, 0010, 0011, 0013 and 0014 set to Accepted, dated 2026-12-18; the approval came from the project owner in conversation, not from a separate signed record. ADR-0012 also set to Accepted and executed (BASELINE_REPORT.md section 8.4).
- **ADR-0011 amended:** core profile by default; Prometheus, Grafana, the trace backend and the frontend as optional profiles; the stub provider as the development default; live-model runs with other workloads stopped; mandatory re-measurement gates P2-17 and P4-11. The measured evidence is from BASELINE_REPORT.md sections 8.2 and 8.3.
- **ADR-0015 written, then Accepted the same day:** a PostgreSQL outage must not consume the event retry budget. This closes known gap 6 of section 10. All pending-ADR-0015 tags were removed; P2-4 now carries the tests (a) to (d).
- **Gate P0-8:** the owner approved the documents as baseline v1.0 on 2026-12-18 (section 14.6).
- **Repository:** the case-only renames to `CLAUDE.md` and `docs/ROADMAP.md`, `.gitattributes` and `.gitignore` were carried out. Nothing was committed. Known gap 4 and gap 9 of section 10 (PROJECT_STATUS and ADR-0012 saying there is no repository) are resolved by the updated documents.

### 14.4 Gaps that remain

1. The changes of 2026-12-18 made after commit `ca6046a` are uncommitted: three staged renames (`claude.md`, `docs/roadmap.md` and the ADR-0012 file), intent-to-add entries for `.gitattributes`, `.gitignore` and ADR-0015, an untracked ADR-0016, and the edited documents.
2. The GitHub repository and remote, and Git identity on the office laptop, are the owner's and not done.
3. The ADR-0011 re-measurement gates have no pass criterion yet (`TBD`, Phase 2 and Phase 4; TBD register).
4. Sections 1 to 13 of this report keep the names `claude.md` and `docs/roadmap.md` where they describe the audit, because they record what existed then.

### 14.5 Counts as of 2026-12-18 (after the closing changes)

Run with a read-only script over `docs/` and `CLAUDE.md`; these are checks of the documents, not tests of software. They replace the 2026-12-14 counts in sections 6 and 8 of this report and in BASELINE_REPORT.md section 8.

| Check | Result |
|---|---|
| Files in the working tree (excluding `.git`) | 29: 27 `.md` plus `.gitattributes` and `.gitignore` |
| ADR files | 16 (ADR-0001 to ADR-0016), plus `docs/ADR/README.md`; every one has status Accepted and the README table agrees (16 rows) |
| Feature IDs | 52 in PRODUCT_REQUIREMENTS.md and 52 in PHASE_GATES.md section 4, identical sets, no duplicates; 42 v1, 5 v1.1, 5 v1.2 |
| Gate rows | 152, no duplicate ID; every gate ID cited in any document exists |
| Relative links between documents | 18 checked, 0 broken; no reference to a document path under `docs/` that does not exist |
| `[pending ADR-...]` tags | none |

### 14.6 Closing audit and closing changes (2026-12-18)

A closing audit judged each defect against the original text of D1-D21 and returned PASS WITH LIMITATIONS: D1-D21 and N1-N7 all fixed. It raised six S3 and five S4 findings (S3-1 to S3-6, S4 a to e). The owner then asked for them to be resolved in documentation, and they were:

- ADR-0015 was accepted; ADR-0016 was written and accepted (it records F-45, F-46, F-47, typed evidence references, P8-8, 6A's own replay injection, the v1 / v1.2 CLI split and the measured-value exception to gate-protocol rule 5).
- The owner approved the Phase 0 documents as baseline v1.0 on 2026-12-18 (PROJECT_STATUS.md section 7). The approval was given in conversation, not in a signed record, and covers the documents as amended by these changes.
- P0-7 now allows the two repository-hygiene files; P2-4 carries the outage tests (a) to (d); the TBD register lists the values added by ADR-0011's amendment and ADR-0015; "stable error code" and "degraded" each have one definition (P1-6, P1-11); the ADR-0012 file was renamed to match its title; `.gitignore` gained `*.rdb`, `appendonlydir/` and `pgdata/`.
- Nothing was committed. The closing audit was run by Claude; nobody independent has checked it or this update.

