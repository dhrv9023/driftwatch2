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

Decisions: [decisions.md](decisions.md).
