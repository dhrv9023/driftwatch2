# Decisions, 2027-01-01

## Owner decisions 2027-01-01

Given by the owner in the prompt for this work. The state of every gate is the same as before.

| Id | About | Decision |
|---|---|---|
| O1 | P6-10 | The gate stays OPEN: safe, because no worse candidate was let through, and underpowered at 40 questions. A larger question set comes later, target v1.1 or Phase 11A, not scheduled |
| O2 | rule for failed requests | A small separate phase after the merges of Phases 6, 6A and 7 and before Phase 10A: "Phase 7B: error-rate detector (proposed)". Until it exists, v1 has no detector for failed requests |
| O3 | small prompt changes | Deferred to v1.1. The live detectors catch large faults only. The release gate is the tool for prompt changes, and it is underpowered itself (O1) |
| O4 | document check | Made stronger: it reads the states of gates from the facts, and the map of gates is repaired |

## Delegated decisions of the builder

All are **proposed, owner review pending**. Reason, rejected alternative and consequence are in the plan of each phase.

| Id | Decision | Where |
|---|---|---|
| P6-D39 | The check is measured with a tuning set and a held-back set | [PLAN of Phase 6](../../phase-6/PLAN.md), section 9.2 |
| P6-D40 | The owner's record is the only source for the state of a gate | the same |
| P6-D41 | One check for all phases from 6 on reads every sentence | the same |
| P6-D42 | The exception of the secret scan for two public hashes is copied from the Phase 7 branch | the same |
| A6-D29 | The sweep is run with eleven more seeds, fixed before the first run | [PLAN of Phase 6A](../../phase-6a/PLAN.md), section 12 |
| P7-D25 | A versioned list of the code that made the held-out results, with a check in CI | [PLAN of Phase 7](../../phase-7/PLAN.md), section 16 |
| P7-D26 | The split of the prompts and the totals by kind are generated tables | the same |
| P7-D27 | The fault sizes stand in a test as literals | the same |
| P7-D28 | A row of a table must name the kind of evidence too | the same |
| P7-D29 | The lock of the held-out ledger is not changed; its test accepts the refusal that Windows gives | the same |

## Addendum, 2027-01-02

The list above tells of 2027-01-01. The owner accepted P6-D39, P6-D40, P6-D41 and P6-D42 on 2027-01-02, after the report of this work, and A6-D29 and P7-D25 to P7-D29 with them, the last ones with the list of 63 pinned files. The findings `6A-R1` and `P7-R7` are known limits by the owner's decision of the same day.
