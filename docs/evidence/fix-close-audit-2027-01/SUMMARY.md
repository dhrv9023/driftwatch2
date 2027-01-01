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

Decisions: [decisions.md](decisions.md).
