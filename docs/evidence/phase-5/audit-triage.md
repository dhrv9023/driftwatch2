# Phase 5: independent audit of 2026-12-27 and its triage

**Auditor:** an independent session, read-only, in a fresh clone of `40df43c`. **Verdict: READY WITH LIMITATIONS.** Findings: S1 0, S2 2, S3 9, S4 10. The auditor's full report is not in the repository. The owner decided on the triage; the builder carried it out. **The fixes were not audited again.**

## 1. What the audit confirmed

- It recomputed the judge figures from the raw output (95 of 98; lower bound 0.914) and found them right.
- It found no privacy leak, no cross-project read, no lost event and no contract break.

## 2. Test counts that the auditor observed

| What | Result |
|---|---|
| Unit and contract tests | 3,304 passed, 0 failed, 0 skipped; the same in three random orders |
| Integration, default order | 127 passed |
| Integration, seed 101 | 126 passed, 1 failed (F11) |
| Integration, seeds 102 and 103 | 127 passed each. Each seed was run in two parts, so orders that mix the parts were not tried |
| Stub evaluation proof | 58 checks passed |
| Code mutations | 33 of 36 caught |
| Document mutations | 2 of 10 caught (F2) |
| README quick start with the whole stack | works as documented |

## 3. Findings and triage

| Id | Severity | Finding | Outcome | Commit |
|---|---|---|---|---|
| F1 | S2 | The held-out guard can be bypassed without a ledger entry: deleting the ledger and `held-out-1.jsonl` together lets a second held-out run start, and the ledger then shows no sign of the first, because the check for committed files does not cover the ledger. Freezing again after the held-out run is accepted and not logged. Editing `judge-validation.json` to "TRUSTED" and "human" makes the engine report TRUSTED although `dataset.json` says "ai". Deleting only the ledger is refused. The builder says that the guard stops mistakes, not a person who edits files. No evidence that a bypass was used | **Fixed now** (P5-D25) | `2fba44c` |
| F2 | S2 | The document check does not cover what RTM row AR-8 claims: of 10 altered statements only 2 were noticed. Missed, for example: "97 of 98" and "the local judge is TRUSTED" in PROJECT_STATUS, "3,404 passed" in the completion report, "negation 15 of 15" in results.md. The real figures are right; the claimed protection is missing | **Fixed now**, and AR-8 narrowed to what is covered | `a915b7b` |
| F3 | S3 | The labelling INSTRUCTIONS.md still says that no program writes labels, and does not warn a human labeller to leave `labels-ai.csv` unopened | Corrected in the records | the commit of the record corrections |
| F4 | S3 | Development and held-out share 25 passages; 72 of 100 held-out items have at least one of them. Not disclosed. No question or claim is shared | Disclosed in results.md and in the completion report | the commit of the record corrections |
| F5 | S3 | Pooled figures leave out the claims of a failed case, although evaluation.md says that they are counted | Registered: Phase 6 | pending (item 4) |
| F6 | S3 | `eval run --output` overwrites any existing file outside the dataset folder, held-out evidence included | Registered: Phase 6. Since the fix of F1 an overwritten raw output is detected by `poe check-held-out`, not prevented | pending (item 4) |
| F7 | S3 | Attributes named `authorization`, `cookie`, `secret_id`, `passwords`, `bearer` or `credit_card` are stored as sent if the value has no recognisable shape | Registered: Phase 6; stated in PROJECT_STATUS | pending (item 4) |
| F8 | S3 | RTM rows G10 and RL6 hide that the annotator is an AI; six deferred, accepted or watched rows say "built" | Corrected in the records | the commit of the record corrections |
| F9 | S3 | PROJECT_STATUS still says that event attributes are stored as sent, which decision D21 changed | Corrected in the records | the commit of the record corrections |
| F10 | S3 | The lexical similarity threshold can change from 0.7 to 0.6 without a failing test | Registered: Phase 6 | pending (item 4) |
| F11 | S3 | The integration suite depends on test order: `test_s05` leaves an event in the queue, so `test_s03` (kill-after-commit) sees 99 instead of 100. No event is lost: all 100 are stored at the end | Registered: Phase 6; the claims about random orders are corrected | the commit of the record corrections, pending (item 4) |
| F12 | S4 | The length limit of the judge output can be off by one without a failing test | Registered: Phase 7 | pending (item 4) |
| F13 | S4 | A question of stop words only gets answer relevance 1 for any answer | Registered: Phase 6 | pending (item 4) |
| F14 | S4 | Some httpx errors are not mapped or listed | Registered: Phase 6 | pending (item 4) |
| F15 | S4 | The lexical evaluator needs about 12 s for one case at all limits together | Registered: Phase 7 | pending (item 4) |
| F16 | S4 | RTM row T14 says that the README run is still to do | Corrected in the records | the commit of the record corrections |
| F17 | S4 | PROJECT_STATUS has an undated "Phase 5 is not authorised" | Corrected in the records | the commit of the record corrections |
| F18 | S4 | The owner's instruction to use AI labels is recorded but not quoted | Corrected in the records: quoted in PLAN, ADR-0021 and the completion report | the commit of the record corrections |
| F19 | S4 | Commit `c9501fb` has a co-author trailer (a no-reply address, count 1; the builder recorded it) | Registered: Phase 11A. No history rewrite now (owner) | pending (item 4) |
| F20 | S4 | Two known weaknesses, SR-5 and SR-6, remain and are disclosed | Registered already; the rows stay | `c5da097` |
| F21 | S4 | In all 96 mechanically made items the label follows from how the claim was made. Not disclosed | Disclosed in results.md and in the completion report | the commit of the record corrections |

## 4. Not verified by the audit

- A new run of the judge or of the live proof: models were not loaded.
- That no unrecorded judge run took place before the held-out run.
- That the owner gave the AI-label instruction: at the time of the audit only the builder's record existed. The owner's words are quoted since then (F18).
- Agreement with human labels: there are none.
- Grafana in a real browser.
- The proofs of Phases 3 and 4 were not run again.
