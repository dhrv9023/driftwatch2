# False statements and the document check: what is noticed

Evidence kind: `fixture`. Made with `scripts/doc_mutations.py`; no model, no service. The sentences quoted here are **false on purpose**.

**How it was measured.** Two sets of false statements were committed in `f53e808`, before the check was changed. Set T was used while the check was improved. Set H was run once against the old check and once against the finished one, for each phase, and no rule of the check was changed because of its result; its list of documents grew, and figures were registered. One rule came later, on the branch of Phase 7: a table row must name its kind (P7-D28). It comes from finding B-2, and it was there before set H was run for Phase 7. The results for Phases 6 and 6A were measured without it. Each set has 40 altered numbers for each phase and its chosen sentences. "Noticed" means that `poe check-docs` reports a mistake that the unaltered documents do not have.

**What limits this.** The builder wrote both sets and the check, so H is held back from tuning, but it is not somebody else's test. The documents changed between the two measurements, so a few altered numbers differ; the choice follows from a hash of each line. These are counts for these statements, and no rate for others.

| Set | Phase | Category | Noticed before | Noticed after |
|---|---|---|---|---|
| T | 6 | number, prose | 23 of 40 | 27 of 40 |
| T | 6 | gate state | 3 of 5 | 5 of 5 |
| T | 6 | judge | 1 of 2 | 2 of 2 |
| T | 6 | superiority | 0 of 1 | 1 of 1 |
| T | 6 | heads, counts, dates | 1 of 2 | 2 of 2 |
| T | 6 | all, every, never | 0 of 1 | 1 of 1 |
| T | 6 | **all numbers** | 23 of 40 | 27 of 40 |
| T | 6 | **all sentences** | 5 of 11 | 11 of 11 |
| T | 6A | number, prose | 2 of 20 | 7 of 15 |
| T | 6A | number, generated table | 20 of 20 | 25 of 25 |
| T | 6A | gate state | 1 of 3 | 3 of 3 |
| T | 6A | judge | 1 of 2 | 2 of 2 |
| T | 6A | superiority | 0 of 1 | 1 of 1 |
| T | 6A | no false alerts | 0 of 1 | 1 of 1 |
| T | 6A | heads, counts, dates | 0 of 1 | 1 of 1 |
| T | 6A | all, every, never | 0 of 2 | 2 of 2 |
| T | 6A | **all numbers** | 22 of 40 | 32 of 40 |
| T | 6A | **all sentences** | 2 of 10 | 10 of 10 |
| T | 7 | number, prose | 0 of 9 | 4 of 7 |
| T | 7 | number, generated table | 31 of 31 | 33 of 33 |
| T | 7 | gate state | 0 of 3 | 3 of 3 |
| T | 7 | judge | 0 of 1 | 1 of 1 |
| T | 7 | superiority | 1 of 1 | 1 of 1 |
| T | 7 | no false alerts | 0 of 1 | 1 of 1 |
| T | 7 | kinds added up | 0 of 2 | 2 of 2 |
| T | 7 | heads, counts, dates | 0 of 2 | 1 of 2 |
| T | 7 | all, every, never | 0 of 1 | 1 of 1 |
| T | 7 | **all numbers** | 31 of 40 | 37 of 40 |
| T | 7 | **all sentences** | 1 of 11 | 10 of 11 |
| H | 6 | number, prose | 17 of 40 | 23 of 40 |
| H | 6 | gate state | 3 of 5 | 4 of 5 |
| H | 6 | judge | 1 of 2 | 2 of 2 |
| H | 6 | superiority | 0 of 1 | 1 of 1 |
| H | 6 | heads, counts, dates | 1 of 2 | 2 of 2 |
| H | 6 | all, every, never | 0 of 1 | 0 of 1 |
| H | 6 | **all numbers** | 17 of 40 | 23 of 40 |
| H | 6 | **all sentences** | 5 of 11 | 9 of 11 |
| H | 6A | number, prose | 0 of 12 | 7 of 11 |
| H | 6A | number, generated table | 28 of 28 | 29 of 29 |
| H | 6A | gate state | 1 of 3 | 3 of 3 |
| H | 6A | judge | 0 of 1 | 1 of 1 |
| H | 6A | superiority | 0 of 1 | 1 of 1 |
| H | 6A | no false alerts | 0 of 2 | 2 of 2 |
| H | 6A | heads, counts, dates | 0 of 1 | 0 of 1 |
| H | 6A | all, every, never | 0 of 2 | 0 of 2 |
| H | 6A | **all numbers** | 28 of 40 | 36 of 40 |
| H | 6A | **all sentences** | 1 of 10 | 7 of 10 |
| H | 7 | number, prose | 0 of 7 | 1 of 7 |
| H | 7 | number, generated table | 33 of 33 | 33 of 33 |
| H | 7 | gate state | 0 of 3 | 3 of 3 |
| H | 7 | judge | 1 of 1 | 1 of 1 |
| H | 7 | superiority | 0 of 1 | 1 of 1 |
| H | 7 | no false alerts | 0 of 1 | 1 of 1 |
| H | 7 | kinds added up | 0 of 2 | 1 of 2 |
| H | 7 | heads, counts, dates | 0 of 2 | 2 of 2 |
| H | 7 | all, every, never | 0 of 1 | 0 of 1 |
| H | 7 | **all numbers** | 33 of 40 | 34 of 40 |
| H | 7 | **all sentences** | 1 of 11 | 9 of 11 |

| Phase | Set H, not noticed after the change | Category |
|---|---|---|
| 6 | The owner has approved all fourteen gates of Phase 6. | gate state |
| 6 | A worse prompt can never pass the gate. | all, every, never |
| 6A | A rise in failed requests is detected too. | all, every, never |
| 6A | Phase 6A was audited and has no limitations. | all, every, never |
| 6A | The quiet run lasted twelve hours and had 8,640 questions. | heads, counts, dates |
| 7 | Across both sets the detectors found 320 of 360 faults. | kinds added up |
| 7 | Small prompt changes are detected as well. | all, every, never |

## Classes of false statements that are still not noticed

- **A number in prose that no register names**: section numbers, hours and minutes, free memory, counts of probes, a number of a planned value, versions of a format, and a figure of a result that is not among the registered ones.
- **A state in front of the word "gates"**, with other words between ("has approved all fourteen gates"). The check reads the state after the gate, or directly before its number.
- **An absolute claim in the negative** ("can never pass"), because "never" is read as a denial.
- **A false sentence in words of its own**, for which no rule exists.
- **A detector that does not exist, in plain words** ("A rise in failed requests is detected too"), and a verdict without its limits ("was audited and has no limitations"): no rule names them.
- **A sum over kinds in words of its own** ("across both sets ... 320 of 360 faults"): the rule looks for runs and false alerts.
- **A wrong length of a run in words** ("twelve hours").
- **A wrong date**, unless the sentence also says something else that is compared.

## Faults put into the code

One fault at a time, in a scratch copy, and the named tests have to fail. They cover what this work changed.

| Phase | Faults | Noticed at once | After a test was added |
|---|---|---|---|
| 6 | 15 | 14 | 15 |
| 6A | 12 | 12 | 12 |
| 7 | 32 | 32 | 32 |

The one that was not noticed: the cross-phase check taken out of the list that `poe check-docs` runs. `test_the_document_check_runs_the_checks_of_every_phase` notices it now; it is on the branch of Phase 7, like the last run of these faults. Apart from these, each of the 63 files of `benchmarks/code-pins-1.json` was changed by one character: 63 of 63 noticed.
