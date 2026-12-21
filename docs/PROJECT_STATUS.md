# DriftWatch: Project Status

- **Last updated:** 2026-12-21
- **Privacy scrub (2026-12-19):** personal and workplace identifiers (user name in paths and host name, laptop makes and models, cloud-storage name and workplace wording, another project's name suffix) were removed from the current files. Git history was **not** rewritten: earlier commits still contain them, and commit metadata still carries author details.
- **Current phase:** Phase 1 (foundation and contracts), authorised one step at a time; steps **B1** (ADR-0017, workspace, toolchain), **B2** (event contract, error codes, validator, contract tests), **B3** (settings, logging, redaction), **B4** (CI workflow, secret scan, wheel check, README, CONTRIBUTING, contract documentation) and **B5** (split CI steps, failing-CI proofs, fresh-clone proof, gate matrix) are on branch `phase-1/foundation`. Phase 0 was approved as baseline v1.0 on 2026-12-18.
- **Next step:** independent re-validation (prompt E), then the closeout actions in section 4. Phase 1 build and remediation are done; no gate is closed. Audit finding F11 is closed by owner attestation, not fixed (ADR-0017, seventh addendum).

## 1. Where the project really is

| Fact | Evidence |
|---|---|
| Git repository with a public GitHub remote; default branch `main` | ADR-0017, note of 2026-12-20 |
| Phase 1 code, unit and contract tests and a CI workflow exist on `phase-1/foundation`; `main` holds the Phase 0 documents | docs/evidence/phase-1/ |
| Steps B1 to B5 and the independent validation (prompt C) are done; remediation (prompt D) is done; F11 is closed by owner attestation; the self-audit findings are remediated; independent re-validation (prompt E) is pending | docs/evidence/phase-1/completion-report.md, step-D.md |
| Home laptop: execution and validation. Office laptop cannot host the stack | BASELINE_REPORT.md sections 3, 8.2 and 8.3 |

## 2. Release and phase status

| Phase | Release | Status |
|---|---|---|
| 0 Audit and architecture freeze | v1 | Documents complete; P0-8: **approved by the owner as baseline v1.0 on 2026-12-18** |
| 1 Foundation and contracts | v1 | Build steps B1 to B5 done (current gate matrix in docs/evidence/phase-1/completion-report.md); remediation done; independent re-validation (prompt E) and closeout pending; no gate is closed |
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

Accepted: ADR-0001 to ADR-0008 (owner-approved amendments A1-A8) and ADR-0009 to ADR-0016 (approved by the owner in conversation, 2026-12-18; ADR-0011 amended the same day; ADR-0015: a PostgreSQL outage must not consume the retry budget; ADR-0016: scope decisions from the remediation). ADR-0017 (Phase 1 engineering decisions) was approved on 2026-12-20. None is Proposed. Index: docs/ADR/README.md.

## 4. Actions

| Action | Status | Who |
|---|---|---|
| **Required before Phase 1 closes:** remove absolute file paths from logged traceback frames (ADR-0017 third addendum) | Done in the remediation; closeout to confirm | Claude |
| README.md gives no clone command or repository address (found in B5) | Done in the remediation ("Getting the code") | Claude |
| Approved Phase 1 plan (audit F11) | Closed by owner attestation; the text could not be recovered | Owner |
| Independent re-validation of Phase 1 (prompt E) | Pending | Owner |
| Closeout: review gates P1-11 and P1-12 | Pending | Owner |
| Closeout: merge Phase 1 into `main` | Pending | Owner |
| Closeout: tag the closeout commit (contract 1.0 is released by that tag) | Pending | Owner |
| Closeout: delete the two `ci-proof/*` branches | Pending | Owner |
| Phase 2 precondition: repair the machine setup after the laptop reset | Pending | Owner |
| Closeout: remove the `git switch phase-1/foundation` line in README.md, and the sentence below it, after Phase 1 is merged into `main` | Open: remove after the merge | Claude, on the owner's instruction |
| Docker licence applicability (plan is `personal`) | Open | Owner |
| Confirm policy on installing software on the office laptop | Open (UNVERIFIED) | Owner |

## 5. Open points needing the owner's confirmation

1. ADR-0002: boundary of the "basic alert model".
2. ADR-0003: which Phase 7 scenarios count as the "classical ML" set (assumed 7, 8, 10).
3. Phase 7: add an LLM-side benign-change control or accept the gap (RISK_REGISTER R-12).
4. Closed 2026-12-18: ADR-0009 to ADR-0016 are Accepted; no ADR is Proposed.
5. Repository visibility: decided 2026-12-20, **public** for now (replaces the earlier decision of the same day for private). Every push has been public from the first; earlier commits still hold author email addresses and the strings removed by the privacy scrub. History clean-up is deferred by owner decision. Default branch: `main`, decided. Accepted deviations: docs/CONTRACT.md instead of `contracts/README.md`; two ruff rules off for `scripts/`.
6. Who will label the judge validation set; whether a second annotator exists.

## 6. Known contradictions and handling

| Item | Handling |
|---|---|
| CLAUDE.md named `docs/ROADMAP.md`; the file on disk was `docs/roadmap.md` | Resolved 2026-12-18 by the ADR-0012 rename; documents now use `docs/ROADMAP.md` |
| Roadmap text still describes the old phase order and criteria | Not edited (instruction). Accepted ADRs override it (CLAUDE.md); superseded text is listed in PHASE_GATES.md §5 |
| Owner approved the rename and `git init`; the Phase 0 prompt forbade config and non-documentation changes | Resolved 2026-12-18: the owner's explicit later instruction authorised the ADR-0012 actions; executed, not committed |

## 7. Approval record

| Item | Status |
|---|---|
| Phase 0 documents approved by the owner | **Approved as baseline v1.0** (all Phase 0 documents and ADR-0001 to ADR-0016, as amended by the closing changes of 2026-12-18) |
| Date / note | 2026-12-18; the approval was given by the owner in conversation, not in a separate signed record. Phase 1 is not authorised. Baseline v1.0 means: the state of these documents when the owner commits them; later changes are new versions |

## Phase 0 snapshot (historical, as written on 2026-12-18; not current)

### Where the project was

| Fact | Evidence |
|---|---|
| At audit time the directory was not a Git repository. It now is: branch `main`, commits `50eae5e` and `ca6046a`; the ADR-0012 renames, `.gitattributes` and `.gitignore` are done and uncommitted | docs/BASELINE_REPORT.md §1, §8, §8.4 |
| Only two files existed at audit time: `claude.md` and `docs/roadmap.md` (now `CLAUDE.md` and `docs/ROADMAP.md`, renamed 2026-12-18; committed content identical) | BASELINE_REPORT.md §1, §8.4 |
| No code, manifests, tests, CI or deployment files exist | BASELINE_REPORT.md §1-2 |
| Test and build baseline: **NOT RUN (nothing exists)** | BASELINE_REPORT.md §2 |
| Office laptop cannot host the stack (7.9 GB RAM, no GPU, no WSL/Docker/Python/Node/Ollama) | BASELINE_REPORT.md §3 |
| Home laptop **VERIFIED 2026-12-18**: RTX 2050 4096 MiB, 15.2 GB RAM, Docker Desktop on WSL2, Ollama with `qwen2.5:3b`. Core profile plus a 3B model fits with 0.89 to 1.90 GB free RAM; the full stack is not measured. Docker-to-host-Ollama works on Windows | BASELINE_REPORT.md §8.2, §8.3; DEVELOPMENT_ENVIRONMENT.md §3 |

### Actions as listed then

| Action | Status | Who |
|---|---|---|
| Rename `claude.md` to `CLAUDE.md` and `docs/roadmap.md` to `docs/ROADMAP.md`; `.gitattributes`; `.gitignore` (ADR-0012) | **Done 2026-12-18; renames staged, new files intent-to-add or untracked, none committed** (BASELINE_REPORT.md §8.4) | Claude, on the owner's instruction |
| Commit and push | Not done; only on the owner's request | Owner |
| Create the GitHub repository and add the remote | Not done; Claude cannot create it (GitHub connector failed to connect; `gh` absent) | Owner |
| Set Git identity | Home: set (VERIFIED). Office: unset at the 2026-12-18 re-probe | Owner |
| Audit the home laptop | **Done 2026-12-18** (BASELINE_REPORT.md §8.2, §8.3) | Claude |
| **Required before Phase 1 closes:** remove absolute file paths from logged traceback frames (ADR-0017 third addendum) | Open; not part of step B4 | Claude, in a step the owner approves |
| Docker licence applicability (plan is `personal`) | Open | Owner |
| Decide ADR-0015 | **Done 2026-12-18: Accepted** | Owner |
| Confirm policy on installing software on the office laptop | Open (UNVERIFIED) | Owner |
