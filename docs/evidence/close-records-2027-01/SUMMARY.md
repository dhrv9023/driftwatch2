# The owner's decisions of 2027-01-02: what was recorded where

Given by the owner in the prompt P-CLOSE-RECORDS-6A-7, and recorded by the builder (an AI). Documents, the facts sources and their checks and tests only. No model, no judge and no measurement ran. No detector, threshold, policy, frozen file, released file or pinned file changed.

## Heads

| Branch | Head | CI run |
|---|---|---|
| `phase-6/implementation` | `5eb0a47` | 53257227662 green |
| `phase-6a/implementation` | `24ab813` | 53259872595 green |
| `phase-7/implementation` | the commit that adds this file, after `e62014d` | in the builder's final message, because a commit cannot name its own run |

Merge commits between the branches: `7c1bbee` (Phase 6 into Phase 6A) and `f57e049` (Phase 6A into Phase 7). Nothing is merged into `main`.

## Gates

The source is `owner_gate_decisions` in the `facts.json` of each phase. The gate tables of the reports and the document check read it.

| Recorded | Where | Commit |
|---|---|---|
| Closed: 6A-1, 6A-2, 6A-3, 6A-5, 6A-6, 6A-7, 6A-8, 6A-9, 6A-10, 6A-11 | [facts](../phase-6a/facts.json), [PHASE_GATES](../../PHASE_GATES.md) section 2, [report](../phase-6a/completion-report.md) sections 4 and 16, [RTM](../../phase-6a/RTM.md) | `24ab813` |
| Closed as limited: 6A-4, which compares words, not truth | the same | `24ab813` |
| Closed: P7-1, P7-3, P7-4, P7-5, P7-8, P7-9, P7-10, P7-11, P7-12 | [facts](../phase-7/facts.json), [PHASE_GATES](../../PHASE_GATES.md) section 2, [report](../phase-7/completion-report.md) sections 4 and 17, [RTM](../../phase-7/RTM.md) | `e62014d` |
| Closed as limited: P7-2 (scenario 3 exists only as a deterministic stub), P7-6 (the recorded held-out set was started twice, P7-D24), P7-7 (one live run of each fault) | the same | `e62014d` |
| Unchanged: P6-1, P6-8 and P6-10 are open; P6-5 and P6-6 are closed as limited; the other nine gates of Phase 6 are closed; P5-7 and P5-10 are open | [facts of Phase 6](../phase-6/facts.json), entry `later` | `5eb0a47` |

Every limitation stays in its row: the missing start conditions of I2 and I3, and the corrections B-1 and B-2.

## Decisions accepted

| Decisions | Where | Commit |
|---|---|---|
| P6-D39, P6-D40, P6-D41, P6-D42 (with the narrow exception of the secret scan for two public hashes) | [PLAN](../../phase-6/PLAN.md) section 11, [ADR-0022](../../ADR/0022-phase-6-decisions.md), addendum | `5eb0a47` |
| A6-D29 | [PLAN](../../phase-6a/PLAN.md) section 13, [ADR-0023](../../ADR/0023-phase-6a-decisions.md), addendum | `24ab813` |
| P7-D25, P7-D26, P7-D27, P7-D28, P7-D29 (with the list of 63 pinned files) | [PLAN](../../phase-7/PLAN.md) section 17, [ADR-0024](../../ADR/0024-phase-7-decisions.md), addendum | `e62014d` |

Not decided: P6-D26 to P6-D38, A6-D1 to A6-D28 and P7-D1 to P7-D24. ADR-0023 and ADR-0024 stay Proposed.

## Known limits

| Row of the register | What | Where | Commit |
|---|---|---|---|
| `6A-R1` | Across 12 seeds the quality detector gave 0 to 5 false alerts per 1,000 no-fault windows; the pre-registered criterion allows 4; one seed gave 5 | [PHASE_GATES](../../PHASE_GATES.md) section 6 and the row of 6A-4, the only gate row that cites this result | `24ab813` |
| `P7-R7` | On Windows a second benchmark that starts at the same moment is refused, sometimes with the wrong error. Nothing is counted twice. Target Phase 7B (proposed) | [PHASE_GATES](../../PHASE_GATES.md) section 6, [report](../phase-7/completion-report.md) section 12, [guide](../../phase-7/benchmark.md) | `e62014d` |

## Status

[PROJECT_STATUS](../../PROJECT_STATUS.md) has the state of the whole project: branches, merge order, gates, what v1 does not do, and the judge, which is ADVISORY.

## The document check

- It read the states of Phases 6A and 7 from the builder's words; now it reads the owner's record. The rule "no gate of this phase is closed" became "a gate has the state that the owner gave it", in both directions. Flipping any single one of the 37 gates is noticed.
- Seven sentences that tell of an earlier day, or of what a text by itself does, are listed in [statements.json](../statements.json) with their reason. Each must stay word for word.
- **False alarms, answered by other words in PROJECT_STATUS and not by a looser check:** a count of gates of Phase 6A was held against Phase 6, because the sentence names that phase too; and "Phase 6A: ... are closed" was read as "Phase 6 is closed".
- The false statements of sets T and H were measured on 2027-01-01, before these decisions. Two sentences of set H, that all gates of Phase 6A and those of Phase 7 are closed, are no longer plainly false. The sets and their results are not changed.

## Remaining audit findings

The appendix of the prompt was empty. The findings that are not in this repository (Phase 6A: one S3 and three S4; Phase 7: one S3 and three S4) were not addressed.
