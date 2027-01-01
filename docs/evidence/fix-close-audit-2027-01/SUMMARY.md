# Fix and close after the audit of Phases 6A and 7: summary

Work of the builder on 2027-01-01, after the independent audit (READY WITH LIMITATIONS for both phases). **Every gate has the state that it had before, nothing was measured with a model, and no detector, threshold, policy, scenario, frozen file or raw result was changed.** This is the builder's own work and was not audited.

## Phase 6

| Finding | What was changed | Where |
|---|---|---|
| The map of gate states said "open" for all 14 gates | One source, the owner's record (P6-D40) | `docs/evidence/phase-6/facts.json`, `scripts/phase6_facts.py`, `scripts/phase6_statements.py` |
| H4: the document check misses false sentences | One check for all phases from 6 on (P6-D41), measured before and after with two sets (P6-D39) | `scripts/statements.py`, `docs/evidence/statements.json`, `scripts/doc_mutations.py`, [mutation-results.md](mutation-results.md) |
| H5: the secret scan misses 2 of 20 planted secrets | Nothing. Both begin with the 10 digits of a public value that is let through by name; by chance that is negligible | written down here |
| Found while fixing: CI scans the history of all branches, so a push to this branch, and `main` after its merge, would be red because of two public hashes in the results of Phase 7 | The same narrow exception as on the Phase 7 branch (P6-D42) | `.gitleaks.toml` |
| H2: the edited Phase 6 test is as strict as before | Nothing | |

## Phase 6A

| Finding | What was changed | Where |
|---|---|---|
| A-1: the records of I2 and I3 hold no start conditions and no samples | The limitation stands in the gate rows 6A-2, 6A-3, 6A-4 and 6A-10, in the results, the report and the manifest. Not re-run (owner) | [results.md](../phase-6a/results.md) section 6, [completion-report.md](../phase-6a/completion-report.md) section 15 |
| B7: the false alerts of the sweep depend on the seed | Twelve seeds, each of them shown (A6-D29). **With one of them the `quality` detector gives 5 false alerts of 1,000, and its criterion allows 4.** Nothing was changed in a detector | [seed-sweep.md](seed-sweep.md), register row `6A-R1` |
| O2, O3: what no detector of v1 finds | Written down where the detectors are listed | [live-detection.md](../../phase-6a/live-detection.md) |
| Mistakes that the stronger check found in the documents of Phase 6A | Two CI runs were missing from the facts; added after their result was read from GitHub | `docs/evidence/phase-6a/facts.json` |
| False alarms of the stronger check in Phase 6A | One sentence, in two documents: "Using a validated judge to detect: there is none". Let through by name, with the reason | `docs/evidence/statements.json` |

## Phase 7

| Finding | What was changed | Where |
|---|---|---|
| B-1: "0 of 40" adds a prompt that lowers groundedness and one that raises it | The two are shown apart, post-hoc, with exact intervals: 0 of 20 and 0 of 20 fixture runs | [ADDENDUM-2027-01-01.md](../../phase-7/ADDENDUM-2027-01-01.md) section 1, results, report |
| B-2: sums over fixture and synthetic runs | Corrected in the verdict of the report and in the rows P7-8 and P7-9; a table by kind; the check refuses it (P7-D28) | the same, section 2 |
| B-3: the freezes leave out the code of detectors, runner and planner | A list of 63 files with their Git hashes at the commit of the live session, checked in CI (P7-D25) | `benchmarks/code-pins-1.json`, `scripts/check_code_pins.py` |
| B-4: no test failed without the history check of the held-out results | Three tests with a forged result | `tests/unit/test_benchmark_check.py` |
| B-5: no test fixed the size of a fault | Every value written down a second time (P7-D27) | `tests/unit/test_fault_sizes.py` |
| O2, O3 | There is no detector for failed requests, and small prompt changes are not detected live: written where detectors are listed, register rows `P7-R5` and `P7-R1` | [benchmark.md](../../phase-7/benchmark.md), `docs/PHASE_GATES.md` |
| Found while fixing: a test of the benchmark left its logging settings behind, so that three tests of `test_monitor.py` failed in one order of the files | The settings are put back after every test | `tests/conftest.py` |
| Found while fixing: on Windows a second start on the held-out split at the same moment is refused, but sometimes with the wrong error, and its test then failed | The code is pinned and unchanged; the test accepts this refusal on Windows only (P7-D29) | `tests/unit/test_benchmark_guards.py`, register row `P7-R7` |

## Full verification, 2027-01-01 to 2027-01-02

Each branch in a fresh clone of the pushed commit, on the home machine, on mains power, with the stub and a throwaway stack; no model ran. The results of all three branches stand here, on the Phase 7 branch, because recording them on the others would have needed more merges.

| | Phase 6, `6584d2c` | Phase 6A, `74a4c93` | Phase 7, `b383102` |
|---|---|---|---|
| Format, lint, types for Windows and Linux, document check | passed | passed | passed |
| Unit and contract tests | 4,091 passed, 1 skipped | 4,434 passed, 1 skipped | 4,902 passed, 5 skipped |
| Integration tests, usual order | 262 passed | 310 passed | 322 passed |
| Integration tests, two random orders (seeds 2701 and 2702) | 262 and 262 passed | 310 and 310 passed | 322 and 322 passed |
| 30 integration tests chosen at random, each alone | 30 passed | 30 passed | 30 passed |
| Proofs with the stub or fixtures | 5 passed | 6 passed | 7 passed |
| Clean start with the documented command, health and API over HTTP | passed | passed | passed |
| CI run | 53168159761, green | 53170910499, green | 53179395580, green |

- The integration tests ran in two groups of files side by side. A random order shuffles the files of a group and the tests in a file, not tests across the two groups.
- The clean start listed the alerts of an empty system and asked for an unknown one. A real alert is read over HTTP by `proof-detection`.
- Skipped tests need what this account or system does not have: links, folders with a read-only mode, and a Linux path. None is marked as an expected failure. Two kinds of unstable test were found and are in the table above.
- Free memory was 5 GB when the verification of each branch began. Right after an earlier full run it had been about 2 GB, and it was above 4 GB again within ten minutes.
- The commit that adds this section comes after `b383102` and changes documents only.

Decisions: [decisions.md](decisions.md).
