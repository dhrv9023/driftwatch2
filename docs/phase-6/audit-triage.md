# Triage of the independent audit of Phase 6

- **Audit:** 2026-12-28, of `1df3e98`, by a separate read-only session. Verdict: **READY WITH LIMITATIONS**. S1: 1, S2: 2, S3: 4, S4: 5. Its report is not in the repository; the owner passed on the findings below.
- **Decisions:** fix now, register, or accept. The fixes are the builder's and **have not been audited independently**.
- No gate is closed by this work. The numbers F1 to F8 are those of the owner's prompt for the fixes, not of the audit report and not those of the audit of Phase 5.

## Findings

| Id | Severity | Finding | Decision | Requirements (RTM) | Commit |
|---|---|---|---|---|---|
| F1 | S1 | The application's own database role is a superuser, so it can rewrite a released version and its hash without detection. The document says that nobody can | fix now, stage B | FC1 to FC9 | fixed, tests built; not audited again |
| F2 | S2 | The hash of a saved run covers only its answers. A run that names releases which were never registered, relabelled `live-model`, was stored as a pass with exit code 0 | fix now, stage C | FC10 to FC16 | fixed, tests built; not audited again |
| F3 | S2 | The document check misses most wrong gate states and figures: it noticed 4 of 28 false statements | fix now, stage E | FC25 | fixed, tests built; not audited again |
| F5, M21 | S3 | An A/A test without data can be labelled PASS and no test notices | fix now, stage D | FC17 | fixed, tests built; not audited again |
| F5, M23 | S3 | A changed retrieval setup goes unnoticed before a run | fix now, stage D | FC18 | fixed, tests built; not audited again |
| F5, M24 | S3 | A changed form of the user message goes unnoticed before a run | fix now, stage D | FC19 | fixed, tests built; not audited again |
| F5, M28 | S3 | The unknown cost of a failed answer disappears | fix now, stage D | FC20 | fixed, tests built; not audited again |
| F5, M31 | S3 | The output folder of `--saved-run` is not guarded | fix now, stage D | FC21 | fixed, tests built; not audited again |
| F6 | S3 | The manifest names `93f11ec` for `proof-release.json`; the file says `4eb1e78+changes` | fix now, stage E | FC26 | fixed, tests built; not audited again |
| F7 | S3 | PROJECT_STATUS.md still lists the merge of Phase 5 as open | fix now, stage E | FC27 | fixed, tests built; not audited again |
| F8 | S3, S4 | Audit S3/S4 findings not itemised in the fix prompt: owner to supply audit-report.md | register, target: immediately after this fix run | FC28 | open: waits for the owner |

**On M21, M23, M24, M28 and M31.** Each was a change that the auditor made to the code and that no test noticed. For M23, M24, M28 and M31 the code already did the right thing; what was missing was a test. Stage D adds the tests, and for M21, M23 and M24 it also makes the code stricter (PLAN section 9, P6-D34 and P6-D35).

## Observations of the audit, kept and not "fixed"

- **Sensitivity (D2):** the smallest true loss of groundedness that is reported as a regression in at least 80 % of simulated runs is 0.25 (low noise) or 0.30 (noise of the live run). A regression is reachable under the rules.
- **K1:** the first degraded prompt cost only 0.029 (groundedness) and 0.075 (citation support). More questions help only above the tolerance: a true loss of 0.20 is flagged in 80 % of runs with 40 questions and in 98 % with 200; a loss near 0.15 stays near 50 % at any size. (These figures are for the tolerance of 0.15.)
- **K2:** q15 failed 3 of 3 times with the benign candidate and never in any other run. (That candidate was pre-registered as benign; it was not harmless (it breaks q15 in every repeat).) Two questions that always fail still pass the 5 % limit; a third makes the run invalid. The cause cannot be found from the stored data. The owner's decision O2 answers this.
- **K3:** the old tolerance of 0.15 was larger than any measured loss, and a uniform loss of 0.14 passed. The failure limit trips at 7 of 120 answers. The latency limit of 5,000 ms is about 5 times the baseline. The quality minimum of 0.30 stands against a baseline of 0.675. The cost is always 0 locally, so the cost rule has never acted on live data. The owner's decision O3 answers the first point.
- The pass of the A/A test said little about quality, because the model repeats itself almost exactly; only the latency varied.
- The example pipeline for a runner of one's own has never run.
- The audit did not check how the live runs were made, and it did not repeat the kill proofs of the builder or of Phase 5.
