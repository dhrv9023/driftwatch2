# DriftWatch: Project Status

- **Last updated:** 2027-01-02
- **Privacy scrub (2026-12-19):** personal and workplace identifiers (user name in paths and host name, laptop makes and models, cloud-storage name and workplace wording, another project's name suffix) were removed from the current files. Git history was **not** rewritten: earlier commits still contain them, and commit metadata still carries author details.
- **State on 2027-01-02, the whole project:** Phases 0 to 5 are in `main`. Phases 6, 6A and 7 are built on three branches. **None of them is merged or tagged. They must be merged in this order, each with a merge commit:** `phase-6/implementation`, then `phase-6a/implementation`, then `phase-7/implementation`, because the evidence names commits by their hash. An independent audit of Phases 6A (`2fc2016`) and 7 (`b262395`) gave READY WITH LIMITATIONS for both, with no S1 and no S2; the fixes after it were reviewed by the builder only.
- **State of the gates on 2027-01-02.** Only the owner decided them: those of Phase 6 on 2026-12-28, those of Phases 6A and 7 on 2027-01-02. Closed: P6-2, P6-3, P6-4, P6-7, P6-9, P6-11, P6-12, P6-13 and P6-14; P6-5 and P6-6 are closed as limited; P6-1, P6-8 and P6-10 are open. 6A-1 to 6A-3 and 6A-5 to 6A-11 are closed; 6A-4 is closed as limited. P7-1, P7-3 to P7-5 and P7-8 to P7-12 are closed; P7-2, P7-6 and P7-7 are closed as limited. P5-7 and P5-10 are open. The owner decided on 2027-01-01 (O1) that **P6-10 stays open**: the gate let no worse candidate through, and with 40 questions it has too little power to call one a regression.
- **What v1 does not do:** there is no detector for failed requests (Phase 7B, an error-rate detector, is proposed for after the merges; it is not started); small prompt changes are not detected live (v1.1); the release gate is underpowered at 40 questions (a larger question set later, target v1.1 or Phase 11A, not scheduled). Known limits: `6A-R1`, one of twelve seeds of the `quality` sweep misses its criterion by one false alert; `P7-R7`, on Windows a second benchmark that starts at the same moment is refused, sometimes with the wrong error. **The judge is ADVISORY**, its labels are written by an AI, and q21 to q40 are drafts that nobody reviewed.
- **Decisions:** P6-D39 to P6-D42, A6-D29 and P7-D25 to P7-D29 are accepted by the owner (2027-01-02). P6-D26 to P6-D38, A6-D1 to A6-D28, P7-D1 to P7-D24, ADR-0023 and ADR-0024 (both Proposed) wait for the owner's review.
- **Current phase:** **Phase 6 is built, independently audited (READY WITH LIMITATIONS) and fixed by the builder** ([completion report](evidence/phase-6/completion-report.md), section 15). The builder's own review is the only review of the fixes so far. **An independent re-check of the fixes of F1 and F2 is pending; it runs in a separate session and its result is not known here.** The owner decided the gates on 2026-12-28 (second card). Closed: P6-2, P6-3, P6-4, P6-7, P6-9, P6-11, P6-12, P6-13 and P6-14. Closed as limited: P6-5 and P6-6; the model hardly varies, so the A/A test and the repeats say little about quality. Open until the re-check has been reported and triaged: P6-1 and P6-8. Open and not met: P6-10; no live run has shown the gate catching a worse prompt or passing a harmless one. Its next step is a new, pre-registered test in Phase 7 (register row `P6-R9`); no further live degradation test is run in Phase 6. The builder's decisions P6-D26 to P6-D38 wait for the owner's review. The judge stays ADVISORY, because its labels are written by an AI; the owner will label the claims, and **that labelling must be finished before Phase 11A starts.** **The merge of `phase-6/implementation` and the tag `phase-6-complete` are the owner's and have not happened.** Phase 6A is not started. (So it was when the owner decided on 2026-12-28; it has been built since, see the next line.)
- **Phase 6A:** **built on branch `phase-6a/implementation`, independently audited (READY WITH LIMITATIONS), not merged, not tagged; the owner decided its gates on 2027-01-02: ten are closed, and 6A-4 is closed as limited, because it compares words, not truth** ([completion report](evidence/phase-6a/completion-report.md), section 16). Four live detectors, alerts without a lifecycle, and a runner of its own ([guide](phase-6a/live-detection.md)). It was started before Phase 6 was merged, which the owner allowed on 2026-12-28: it begins at the head of `phase-6/implementation`, and Phase 6 has to be merged first. ADR-0023 (still Proposed) and the decisions A6-D1 to A6-D28 are made under delegation and wait for the owner's review; A6-D29 is accepted. That small changes are found rests on recorded answers with made-up increases, not on a real fault ([results](evidence/phase-6a/results.md)). **The live measurements met their criteria** (2026-12-29 and 2026-12-31): the runner stays in the core profile, two hours of real traffic of the sample application gave no alert, and a stopped runner was shown as stale. They say "quiet here", with one model that repeats itself and 40 questions of which 20 were reviewed by nobody. The judge is not used: it stays ADVISORY and never decides. **Limits stated on 2027-01-01:** there is no detector for failed requests (Phase 7B proposed, O2); the live detectors catch large faults only, and small prompt changes are not detected live (deferred to v1.1, O3); no start conditions were recorded for I2 and I3; and with one of twelve seeds of the sweep `quality` gave one false alert more than its criterion allows, which the owner recorded as a known limit on 2027-01-02 (`6A-R1`).
- **Phase 7:** **built on branch `phase-7/implementation`, independently audited (READY WITH LIMITATIONS), not merged, not tagged; the owner decided its gates on 2027-01-02: nine are closed, and P7-2, P7-6 and P7-7 are closed as limited** ([completion report](evidence/phase-7/completion-report.md), section 17). Failure scenarios 1 to 6 and 9, a runner that drives the detectors of Phase 6A in throwaway databases, metrics with intervals, and `driftwatch benchmark run` ([guide](phase-7/benchmark.md)). It was started before Phases 6 and 6A were merged, which the owner allowed on 2026-12-31; **merge order: Phase 6, then Phase 6A, then Phase 7.** On recorded and made-up data the large injected faults were found in every run; the two degraded prompts of Phase 6 were missed in all 40 fixture runs, 20 each, as expected; only the first of them lowers groundedness, by a fifth of the detector's limit. Live runs, one of each fault, showed the same. Of five live candidates for the release gate none was called a regression, so P6-10 stays open ([results](evidence/phase-7/results.md)). The fixture set was started twice on the held-out split, because the harness failed the first time before it showed anything. **There is no detector for failed requests** (47 live questions failed unnoticed; Phase 7B proposed, O2), and small prompt changes are not detected live (deferred to v1.1, O3). ADR-0024 (still Proposed) and the decisions P7-D1 to P7-D24 are made under delegation and wait for the owner's review; P7-D25 to P7-D29 are accepted. The judge is not used: it stays ADVISORY.
- **Phase 6 before those decisions (as written earlier on 2026-12-28; history, not the present state):** **Phase 6 is built and audited on branch `phase-6/implementation`; it is not merged and not tagged** ([completion report](evidence/phase-6/completion-report.md)). An independent audit of `1df3e98` gave the verdict **READY WITH LIMITATIONS**: one S1, two S2 ([triage](phase-6/audit-triage.md)). All three are fixed on the branch; **the fixes were not audited again.** Gates P6-1 to P6-14 are open: **the owner has closed none of them.** One is not met: the deliberately degraded prompt: inconclusive with a live model (test 1), where P6-10 asks for a failure. The second, pre-registered test did not change that: the stronger degraded prompt was inconclusive too, and the reworded candidate (pre-registered as benign; it was not harmless (it breaks q15 in every repeat)) was stopped ([results, version 2](evidence/phase-6/results-v2.md)). 0 false fails in 30 trials of the A/A test, with a model that hardly varies ([results](evidence/phase-6/results.md)). The owner decided O1 to O4 on 2026-12-28 ([PLAN](phase-6/PLAN.md) section 9.1): a second, stronger, pre-registered test for P6-10; a question that always fails only in the candidate blocks; tolerance 0.10 instead of 0.15; P6-D1 to P6-D25 and ADR-0022 accepted. The decisions of the builder from P6-D26 on wait for the owner's review. The judge is ADVISORY and gates nothing.
- **Phase 5:** **Phase 5 is merged into `main` (`efc34fa`) and tagged `phase-5-complete`; its gates are partly closed** ([completion report](evidence/phase-5/completion-report.md), section 14). An independent audit of `40df43c` gave the verdict **READY WITH LIMITATIONS**: no S1, two S2 ([triage](evidence/phase-5/audit-triage.md)). Both S2 findings (F1, F2) are fixed; the fixes were not audited again. Gates, decided by the owner on 2026-12-27: P5-1, P5-3 to P5-6, P5-8, P5-9 and P5-11 to P5-13 are closed; P5-2 is closed as limited: it holds for the simulated model, and with real models 2 of 15 cases varied in three evaluators; P5-7 and P5-10 are open ([table](PHASE_GATES.md)). The requirements RD4, RD5, RG2 and G7 are open too, for the same reason: **the 160 labels are made by an AI, at the owner's instruction, and not by a person.** The owner's words, 2026-12-27, 20:48 IST (UTC+05:30): "i will label anything later , currently everything has to be ai made i will make chages once the whoe project is made". For that reason the local judge is ADVISORY although its figures reach every minimum (95 of 98 held-out claims, [results.md](evidence/phase-5/results.md)). ADR-0021 is accepted. **Contract 1.1 and registry v2 are released by that tag** and are never edited again.
- **Phase 4** is merged into `main` (`8f6a9e5`) and tagged `phase-4-complete` ([completion report](evidence/phase-4/completion-report.md)). The owner closed P4-1 to P4-11 on 2026-12-26 with the verdict **PASS WITH LIMITATIONS**, and P3-2 with them (PHASE_GATES.md, Phase 4). P4-1 and P3-2 rest on the owner's attestation: the screenshots exist outside the repository. P4-11 passed the criterion that the owner accepted; it covers seconds of load on an idle laptop. An independent audit of `b1e4a74` found no S1 and one S2. Fixed after it: the test of the statement timeout now fails without the timeout (F1), and the query API no longer shows a partial local time or duration as a whole (F2, ADR-0020 D25). The fixes were not audited again. Phase 3 is merged into `main` (`03efd7d`) and tagged `phase-3-complete`; all its gates are closed (PASS WITH LIMITATIONS). Phase 2 is merged (`7c03b3a`) and tagged `phase-2-complete`; all 17 gates are closed, P2-17 **by owner risk acceptance with the measurement verdict INCONCLUSIVE** (below). Phase 1 is merged (`e0217c5`) and tagged `phase-1-complete` (contract 1.0 released); the owner closed its gates on 2026-12-21 with the verdict **PASS WITH LIMITATIONS** (PHASE_GATES.md, Phase 1). Phase 0 was approved as baseline v1.0 on 2026-12-18.
- **Audit and fixes:** an independent closing audit of `6ae3b87` was run and reported to the owner; its report is not in the repository. Its S2 findings (M1, M2) and three S3 findings (M4, M5, M7) were fixed or corrected ([step-F.md](evidence/phase-1/step-F.md)). The fixes were checked by their own kill proofs and by CI, **not by a second independent audit**; they were made in the session that ran the closing audit.
- **Limitations:** section 9 of the [completion report](evidence/phase-1/completion-report.md) with its dated corrections, and the TBD register (PHASE_GATES.md section 6). Audit finding F11 is closed by owner attestation, not fixed (ADR-0017, seventh addendum).
- **Phase 2:** merged into `main` by the owner (`7c03b3a`, "Merge Phase 2 ingestion") and tagged `phase-2-complete`. The owner closed gates P2-1 to P2-16 on 2026-12-23 with the verdict **PASS WITH LIMITATIONS** (PHASE_GATES.md, Phase 2). An independent audit found no S1 and two S2 defects (Redis out-of-memory answered as 500; a quadratic regex in the nesting scan). Both are fixed and checked by kill proofs, a live measurement and CI ([step-F2.md](evidence/phase-2/step-F2.md)), but the fixes were **not re-audited independently**. **Phase 2 is fully closed: all 17 gates.** P2-17 was closed on 2026-12-25 **by owner risk acceptance; its measurement verdict was INCONCLUSIVE** (not PASS, not FAIL): no item failed, B throughput was inconclusive because of the no-model runs' noise, and C6 and the VM out-of-memory part of C3 were unmeasured in most runs because the measurement script's VM sampler failed. The owner accepted that residual risk on the measured items, with a condition for Phase 3 (below). Evidence: [results.md](evidence/phase-2/p2-17/results.md); decision: PHASE_GATES.md, Phase 2 owner decisions; ADR-0011 addendum of 2026-12-25. The limitations are in the [completion report](evidence/phase-2/completion-report.md) and the TBD register (PHASE_GATES.md section 6).
- **Capture of non-public text (gate P3-6).** The owner lifted the rule "no non-public text may be captured" on 2026-12-26. This holds for code with the redaction fix: this branch, and `main` after the merge. **Caveat:** unusual forms of secrets can still be stored (closing audit F5, [redaction.md](phase-4/redaction.md)), so capture should be limited to text that the owner could afford to expose. String values of event attributes are redacted before they are stored (Phase 5, D21, accepted by the owner on 2026-12-27; before Phase 5 they were stored as sent, Phase 4 audit F3). **Gap (Phase 5 audit F7, registered for Phase 6):** a value under a name such as `authorization`, `cookie`, `secret_id`, `passwords`, `bearer` or `credit_card` is still stored as sent if the value itself has no recognisable shape. Attributes must never hold secrets.
- **CI:** `main` is green at `efc34fa` (run 52240222003). The earlier red run on `main` (51778237690, at `54c7cdf`) was fixed by the Phase 3 merge.
- **Next steps, in order:** (1) the independent re-check of the fixes of F1 and F2 is reported and triaged, then the owner decides P6-1 and P6-8; (2) the owner reviews P6-D26 to P6-D38; (3) the owner supplies the audit's S3 and S4 findings that the fix prompt did not list (register row `P6-F8`); (4) the owner merges `phase-6/implementation`, then `phase-6a/implementation`, then `phase-7/implementation`, each with a merge commit and a tag, and waits for green CI on `main` in between; (5) P5-D25 (guard of the held-out records) still has no recorded review; (6) Phase 7B, the error-rate detector, if the owner approves it; P6-10 with a larger question set later (`P6-R11`); (7) labels by the owner, after the whole project is built and finished before Phase 11A starts (register row `P5-HL`).
- **Conditions from P2-17.** The owner's conditions for the Phase 3 plan were (1) a VM-memory re-measurement with a fixed sampler and the chosen model, as an explicit gate or plan item, before the Phase 3 evaluation engine is declared complete (owner condition from P2-17), and (2) the model choice P3-11, informed by the informational `qwen2.5:7b` observation (about three times worse throughput and latency, model split between GPU and CPU). Both have been carried out: the re-measurement passed its delegated criterion ([results.md](evidence/phase-3/p3-12/results.md)) and the chat model is `qwen2.5:1.5b`. The owner accepted both on 2026-12-26 (gates P3-12 and P3-11).

## 1. Where the project really is

| Fact | Evidence |
|---|---|
| Git repository with a public GitHub remote; default branch `main` | ADR-0017, note of 2026-12-20 |
| Phase 1 code, unit and contract tests (993 at `083f904`) and a CI workflow exist on `phase-1/foundation`; `main` holds the Phase 0 documents | docs/evidence/phase-1/; CI run 50836070156 |
| Phase 1 build, remediation, closing audit and final fixes are done; all twelve gates are closed by the owner; merged and tagged | PHASE_GATES.md, Phase 1; docs/evidence/phase-1/completion-report.md, step-D.md, step-F.md |
| Home laptop: execution and validation. Office laptop cannot host the stack | BASELINE_REPORT.md sections 3, 8.2 and 8.3 |
| The home laptop was reset on 2026-12-19 and repaired on 2026-12-22: WSL 3.0.5.0, Docker Desktop 4.103.0, Compose v5.8.1; the BASELINE_REPORT figures for them are historical | docs/evidence/phase-2/environment.md |

## 2. Release and phase status

| Phase | Release | Status |
|---|---|---|
| 0 Audit and architecture freeze | v1 | Documents complete; P0-8: **approved by the owner as baseline v1.0 on 2026-12-18** |
| 1 Foundation and contracts | v1 | Complete, gates closed 2026-12-21 (PASS WITH LIMITATIONS); merged and tagged `phase-1-complete` |
| 2 Database, ingestion, Compose base | v1 | **Closed, all 17 gates**; merged (`7c03b3a`) and tagged `phase-2-complete`. P2-1 to P2-16 closed 2026-12-23 (PASS WITH LIMITATIONS); **P2-17 closed 2026-12-25 by owner risk acceptance, measurement verdict INCONCLUSIVE** |
| 3 Model gateway, sample RAG, OTel | v1 | Merged (`03efd7d`) and tagged `phase-3-complete`. All 12 gates closed 2026-12-26 (PASS WITH LIMITATIONS), P3-2 by owner attestation |
| 4 Operational observability | v1 | **All 11 gates closed 2026-12-26 (PASS WITH LIMITATIONS)**; merged (`8f6a9e5`) and tagged `phase-4-complete` |
| 5 Evaluation and judge validation | v1 | Built and audited (READY WITH LIMITATIONS); ten gates closed and P5-2 closed as limited, 2026-12-27; P5-7 and P5-10 are open. Merged (`efc34fa`) and tagged `phase-5-complete` |
| 6 Versioning and release gate | v1 | Built, audited (READY WITH LIMITATIONS), fixed by the builder, independent re-check pending. Decided by the owner on 2026-12-28: nine gates closed; closed as limited: P6-5 and P6-6; open: P6-1, P6-8 and P6-10; P6-10 not met with a live model in test 1 or test 2. Not merged, not tagged |
| 6A Live detectors and basic alert model | v1 | Built on `phase-6a/implementation` from the head of Phase 6; independently audited (READY WITH LIMITATIONS). Decided by the owner on 2027-01-02: 6A-1 to 6A-3 and 6A-5 to 6A-11 are closed, and 6A-4 is closed as limited. Not merged, not tagged |
| 7 Failure-injection benchmark | v1 | Built on `phase-7/implementation` from the head of Phase 6A; independently audited (READY WITH LIMITATIONS). Decided by the owner on 2027-01-02: P7-1, P7-3 to P7-5 and P7-8 to P7-12 are closed; P7-2, P7-6 and P7-7 are closed as limited. Not merged, not tagged |
| 7B Error-rate detector | v1 | **Proposed** (owner decision O2, 2027-01-01), not started; after the merges of Phases 6, 6A and 7 and before Phase 10A |
| 10A Three UI screens | v1 | Not started (new) |
| 11A v1 hardening, load test, demo | v1 | Not started |
| 8, 11B Classical ML | v1.1 | Not started |
| 9, 10B, 11C Lifecycle, investigation, full UI | v1.2 | Not started |

## 3. Decisions recorded

Accepted: ADR-0001 to ADR-0008 (owner-approved amendments A1-A8) and ADR-0009 to ADR-0016 (approved by the owner in conversation, 2026-12-18; ADR-0011 amended the same day; ADR-0015: a PostgreSQL outage must not consume the retry budget; ADR-0016: scope decisions from the remediation). ADR-0017 (Phase 1 engineering decisions) was approved on 2026-12-20. ADR-0018 (Phase 2 ingestion decisions) was approved on 2026-12-22, with dated addenda of 2026-12-22 (fsync measurement) and 2026-12-23 (Redis client retries; the memory-cap path, finding F1; validator CPU, finding F2). ADR-0019 (Phase 3 decisions) was written under standing delegation on 2026-12-25 and accepted by the owner on 2026-12-26, with conditions in its addendum. ADR-0020 (Phase 4 decisions) was written under standing delegation and accepted by the owner on 2026-12-26 (addendum). ADR-0021 (Phase 5 decisions) was written under standing delegation and accepted by the owner on 2026-12-27 (addendum); P5-D25, made after the audit, waits for review. Index: docs/ADR/README.md.

## 4. Actions

| Action | Status | Who |
|---|---|---|
| Remove absolute file paths from logged traceback frames (ADR-0017 third addendum) | Done in the remediation; P1-8 closed | Claude |
| README.md gives no clone command or repository address (found in B5) | Done in the remediation ("Getting the code") | Claude |
| Approved Phase 1 plan (audit F11) | Closed by owner attestation; the text could not be recovered | Owner |
| Independent closing audit of Phase 1 | Done; S2 findings fixed; the fixes were not re-audited, which the owner accepted | Owner |
| Closeout: decide gates P1-1 to P1-12 | Done 2026-12-21: all closed | Owner |
| Closeout: merge Phase 1 into `main` | Done (`e0217c5`) | Owner |
| Closeout: tag the closeout commit (contract 1.0 is released by that tag) | Done: `phase-1-complete` on origin | Owner |
| Closeout: delete the two `ci-proof/*` branches | Pending | Owner |
| Closeout: delete the two throwaway capture folders left on a local drive (completion report section 5) | Pending, not verified | Owner |
| Phase 2 precondition: repair the machine setup after the laptop reset | Done 2026-12-22 (WSL2, Docker Desktop, images); Ollama deferred to Phase 3 | Owner |
| Closeout: remove the `git switch phase-1/foundation` line in README.md and the matching notes | Done before the merge (step F) | Claude |
| Closeout: decide gates P2-1 to P2-17 | Done: P2-1 to P2-16 closed 2026-12-23; P2-17 closed 2026-12-25 by owner risk acceptance (verdict INCONCLUSIVE) | Owner |
| Closeout: merge Phase 2 into `main`, tag, clean up | Merged (`7c03b3a`) and tagged `phase-2-complete`; branch cleanup not verified | Owner |
| P2-17: write the procedure and pass criterion before the run, install Ollama (machine repair stage 5), measure | Done: criterion approved 2026-12-24; measured 2026-12-25, verdict INCONCLUSIVE ([results.md](evidence/phase-2/p2-17/results.md)); closed by owner risk acceptance 2026-12-25 | Owner |
| Phase 3 planning: include the VM-memory re-measurement with a fixed sampler and the chosen model (owner condition from P2-17) and the model choice P3-11 | Done; accepted by the owner 2026-12-26 (P3-11, P3-12) | Claude, owner |
| Phase 3: review the delegated decisions and the 20 reference answers | Done 2026-12-26: accepted | Owner |
| Phase 3: take the Jaeger screenshot and close P3-2 | Done 2026-12-26: owner attestation; the picture is kept outside the repository | Owner |
| Phase 3: independent audit and gate decisions | Done 2026-12-26 | Owner |
| Phase 3: merge into `main`, tag `phase-3-complete`, clean up | Merged (`03efd7d`) and tagged; branch cleanup not verified | Owner |
| Phase 4: fix the redaction gaps (audit F1) before any non-public capture | Done on `phase-4/implementation` (`1f762e4`, `b080b3d`); not on `main` before the merge | Claude |
| Phase 4: take the Grafana screenshot with its query (P4-1) | Done 2026-12-26: owner attestation; the picture is kept outside the repository | Owner |
| Phase 4: independent audit; review of the decisions; gate decisions | Done 2026-12-26: accepted, all gates closed | Owner |
| Phase 4: merge into `main`, tag `phase-4-complete` | Done (`8f6a9e5`) | Owner |
| Phase 5: independent audit | Done 2026-12-27; both S2 findings fixed, the others corrected or registered ([triage](evidence/phase-5/audit-triage.md)) | Owner, Claude |
| Phase 5: label the 160 claims ([guide](phase-5/labelling/INSTRUCTIONS.md)), then run the judge once against the labels | Decided 2026-12-27: later, after the whole project is built and before Phase 11A | Owner |
| Phase 5: review the delegated decisions, ADR-0021 and the drafted questions q21 to q40; decide P5-1 to P5-13 | Done 2026-12-27: D1 to D24 and the ADR accepted, the questions stay AI-drafted drafts, gates decided | Owner |
| Phase 5: review P5-D25 (guard of the held-out records, made after the audit) | Open | Owner |
| Phase 5: merge into `main`, tag `phase-5-complete` | Done (`efc34fa`) | Owner |
| Phase 6: independent audit | Done 2026-12-28; the S1 and both S2 findings fixed ([triage](phase-6/audit-triage.md)) | Owner, Claude |
| Phase 6: supply the S3 and S4 findings of the audit that the fix prompt did not list (F8) | Open | Owner |
| Phase 6: decide P6-1 to P6-14 | Done 2026-12-28 for eleven gates; P6-1, P6-8 and P6-10 stay open | Owner |
| Phase 6: independent re-check of the fixes of F1 and F2, then P6-1 and P6-8 | Pending, in a separate session | Owner |
| Phase 6: review P6-D26 to P6-D38 | Open | Owner |
| Phase 6: review P6-D39 to P6-D42 (document check and secret scan, 2027-01-01) | Done 2027-01-02: accepted | Owner |
| P6-10: a larger question set (register row `P6-R11`) | Later, target v1.1 or Phase 11A, not scheduled | Owner |
| Phase 6: merge into `main`, tag `phase-6-complete` | Not done | Owner |
| Phase 7: new test for P6-10 (register row `P6-R9`) | Open, in Phase 7 | Owner, Claude |
| The same row on 2027-01-02 | The test was run in Phase 7: none of five live candidates was called a regression, so P6-10 stays open | Owner, Claude |
| Phase 6A: decide 6A-1 to 6A-11 | Done 2027-01-02 | Owner |
| Phase 6A: review of ADR-0023 and A6-D1 to A6-D28 | Open | Owner |
| Phase 6A: merge after Phase 6, tag | Not done | Owner |
| Phase 7: decide P7-1 to P7-12; review P7-D25 to P7-D29 | Done 2027-01-02 | Owner |
| Phase 7: review of ADR-0024 and P7-D1 to P7-D24 | Open | Owner |
| Phase 7: merge after Phases 6 and 6A, tag | Not done | Owner |
| Docker licence applicability (plan is `personal`) | Open | Owner |
| Confirm policy on installing software on the office laptop | Open (UNVERIFIED) | Owner |

## 5. Open points needing the owner's confirmation

1. ADR-0002: boundary of the "basic alert model".
2. ADR-0003: which Phase 7 scenarios count as the "classical ML" set (assumed 7, 8, 10).
3. Phase 7: add an LLM-side benign-change control or accept the gap (RISK_REGISTER R-12).
4. Resolved 2026-12-26: ADR-0020 (Phase 4) is accepted. (ADR-0009 to ADR-0016 were accepted on 2026-12-18.)
5. Repository visibility: decided 2026-12-20, **public** for now (replaces the earlier decision of the same day for private). Every push has been public from the first; earlier commits still hold author email addresses and the strings removed by the privacy scrub. History clean-up is deferred by owner decision. Default branch: `main`, decided. Accepted deviations: docs/CONTRACT.md instead of `contracts/README.md`; two ruff rules off for `scripts/`.
6. Resolved 2026-12-27: who labels the judge validation set. An AI, the builder, did it at the owner's instruction; the owner will label later (register row `P5-HL`). No second annotator exists.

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
| Phase 1 gates P1-1 to P1-12 | **Closed by the owner on 2026-12-21**, verdict PASS WITH LIMITATIONS (PHASE_GATES.md, Phase 1). The owner confirmed P1-11 and P1-12 explicitly and added the rule that applied migrations are never edited (ADR-0017, eleventh addendum). Phase 2 was not authorised at that date |
| Phase 2 gates P2-1 to P2-17 | **P2-1 to P2-16 closed by the owner on 2026-12-23**, verdict PASS WITH LIMITATIONS; **P2-17 closed by the owner on 2026-12-25 by risk acceptance, measurement verdict INCONCLUSIVE** (PHASE_GATES.md, Phase 2). Phase 3 was authorised afterwards by the owner's Phase 3 prompt (2026-12-25) |
| Phase 3 gates P3-1 to P3-12 | **P3-1 and P3-3 to P3-12 closed by the owner on 2026-12-26**, verdict PASS WITH LIMITATIONS; **P3-2 closed the same day by owner attestation** (PHASE_GATES.md, Phase 3). Phase 4 was authorised afterwards by the owner's Phase 4 prompt (2026-12-26) |
| Phase 4 gates P4-1 to P4-11 | **All closed by the owner on 2026-12-26**, verdict PASS WITH LIMITATIONS; P4-1 by owner attestation (PHASE_GATES.md, Phase 4). Phase 5 was authorised afterwards by the owner's Phase 5 prompt (2026-12-27) |
| Phase 5 gates P5-1 to P5-13 | **Built, audited and partly closed by the owner on 2026-12-27** (PHASE_GATES.md, Phase 5). Phase 6 was authorised afterwards by the owner's Phase 6 prompt (2026-12-27) |
| Phase 6 gates P6-1 to P6-14 | Nine closed and two closed as limited by the owner on 2026-12-28 (PHASE_GATES.md, Phase 6); P6-1, P6-8 and P6-10 are open. Phase 6A is not authorised by this |
| Phase 6A gates 6A-1 to 6A-11 | Authorised by the owner's prompt of 2026-12-28. Built and audited on 2027-01-01; **ten closed by the owner on 2027-01-02, and 6A-4 closed as limited** (PHASE_GATES.md, Phase 6A). Phase 7 is not authorised by this |
| Phase 7 gates P7-1 to P7-12 | Authorised by the owner's prompt of 2026-12-31. Built and audited on 2027-01-01; **nine closed by the owner on 2027-01-02, and P7-2, P7-6 and P7-7 closed as limited** (PHASE_GATES.md, Phase 7). Phase 10A is not authorised by this |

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
