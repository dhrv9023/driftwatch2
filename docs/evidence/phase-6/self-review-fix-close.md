# Phase 6: the builder's own review of the fixes, 2026-12-28

**This is the review of the builder (an AI) of its own fixes. The fixes were NOT audited independently.** It covers the work after the audit of `1df3e98`: roles of the database, saved runs, the five uncaught changes, the owner's decisions O2 and O3, and the document check.

## 1. What it found

| Id | Found | What was done |
|---|---|---|
| FR-1 | A corrupt row of the registry, an added advisory evaluator, a false label that fits itself, and a run that the store refuses were handled, but no test noticed a change there | Four tests |
| FR-2 | The test that the password is never sent as text searched a log in which PostgreSQL writes no statements, so it proved nothing | It switches the log on, and notices the change now |
| FR-3 | A test took a lock that only the owner may take now; its first correction used the owner of another stack | Corrected; the only failure of the first whole integration run |
| FR-4 | results.md said "one single result" for 35 of the 40 cases. By the scores alone it is 39; 35 is right for scores and length together | The sentence says what was counted, and the check computes it |
| FR-5 | The builder wrote 87 false statements where there are 82 (87 was the number of tests) | Corrected, and bound to the list by a test |
| FR-6 | One run of the suites was started on a copy with a merge conflict | Stopped and thrown away; no figure of it is used |
| FR-7 | The report states the bound of the A/A test twice since this review. The check asked only whether the right figure is somewhere, so a wrong copy was hidden by the right one. The list of false statements showed it | Every stated bound is compared; the new test fails without that. The same weakness remains for other sentences that are written more than once |

## 2. Changes put in on purpose

60 of 61 changes were caught; the last one changes nothing ([outputs/kill-fix-close.txt](outputs/kill-fix-close.txt)). In the first round nine were not caught, the last one among them. The list has the five changes of the auditor, the rights of the role, each verification of a run, the rule for questions that always fail with its limits, the tolerance and its comparison, the A/A status, exit codes, pairing, the seed and the judge.

82 of 82 false statements in the documents are noticed; without the new part of the check it was 14 of 82.

## 3. Probes

Throwaway scripts outside the repository.

| Probe | Result |
|---|---|
| 10 hostile files as a saved run: empty, NUL, 100,000 levels, NaN, a list, a byte order mark only, UTF-16, a repeated key, 60 MB, a lone surrogate | exit code 11 each |
| A project name that is not ASCII; hash fields swapped, missing or in capitals; a cost of 400 digits; an answer without scores | exit code 11 each |
| The runner's own run rewritten as format 1 | imported; with a label other than fixture exit code 11 |
| The same run under another project | not known there, exit code 11 |
| One run under both policy versions | two decisions with ids of their own |
| A question that fails in all arms | does not block |
| 75 statements in SQL as the application, on three tables and on the server | refused; they are tests now |

## 4. Faults

Tests and `poe proof-release` cover: killed after the run was stored and before the decision; killed after the decision and before the files; PostgreSQL gone between run and decision; a restart of PostgreSQL and Redis during a check; the roles set up twice and by two migrations at once.

## 5. Privacy

`poe proof-release` searches eleven channels, now also the listing of the registry, for a canary, a secret, every question and the passwords, with capture off and on: no hit ([outputs/proof-release-fix-close.txt](outputs/proof-release-fix-close.txt)).

## 6. Order and leftovers

The whole integration suite in three random orders ([outputs/integration-orders-fix-close.txt](outputs/integration-orders-fix-close.txt)), and each of the 262 tests alone, in two parts ([outputs/integration-alone-fix-close.txt](outputs/integration-alone-fix-close.txt)). Between the parts the builder stopped, because less than 1 GB of memory was free. Nothing was left over.

## 7. What this review does not show

- Whether an independent reader would find more. The audit found an S1 that the builder's first review had not.
- Two gate checks at the same time; a paid provider; the judge on.
- A false sentence of a form that the document check does not know.
