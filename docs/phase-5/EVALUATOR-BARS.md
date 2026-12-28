# Accuracy bars of the deterministic evaluators, pre-registered

- **Written:** 2026-12-27, before any evaluator or fixture exists. **DELEGATED criterion, owner review pending.** Gate P5-3. Accepted as set by the owner on 2026-12-27.
- **Metric:** accuracy, the share of fixture cases in which the evaluator gives the expected verdict.
- **Fixture:** `tests/unit/fixtures/evaluator_cases.json`. Its expected verdicts hold **by construction** (a sentence copied from a passage is in that passage; an altered number is not) or come from the reference answers that the owner approved on 2026-12-26. They are not human judgements and are never used to validate the judge.

| Evaluator | Bar | At least this many cases | Why this number |
|---|---|---|---|
| Retrieval relevance | 1.00 | 20 | set arithmetic; any mistake is a defect |
| Reference correctness | 0.95 | 40 | accepted spellings; a rare form may be missed |
| Citation support | 0.90 | 40 | word overlap |
| Groundedness, lexical | 0.85 | 60 | word overlap cannot see a changed meaning |
| Answer relevance | 0.80 | 40 | the weakest signal: shared words between question and answer |

If a bar is missed, the evaluator may be corrected (at most two loops); the bar and the fixture's expected verdicts stay. An evaluator that still misses it is reported as below its bar, and its results are marked advisory.
