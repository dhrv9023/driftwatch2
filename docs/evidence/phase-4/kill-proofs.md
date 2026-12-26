# Phase 4 kill proofs (privacy and contract rules only)

For each rule: the protection was removed from the source, the named tests were run and failed, and the file was restored byte for byte. Home laptop. Counts are copied from pytest.

## Stage B, 2026-12-26 (evidence kind: fixture)

| # | Rule | Change that removed it | Tests run | Result |
|---|---|---|---|---|
| KB1 | A name with a prefix is recognised | `redaction.py`: `\b` before the name again | `test_redaction_shapes.py`, `test_redaction.py` | 17 failed, 126 passed |
| KB2 | A key block may hold hyphens | `redaction.py`: the body is `[^-]{0,20000}` again | the same | 3 failed, 140 passed |
| KB3 | PGP blocks are removed | `redaction.py`: `BLOCK` not accepted | the same | 1 failed, 142 passed |
| KB4 | A password without a user name in an address is removed | `redaction.py`: at least one character before the colon again | the same | 1 failed, 142 passed |
| KB5 | A long value leaves no tail | `redaction.py`: at most 512 characters again | the same | 4 failed, 139 passed |
| KB6 | The API redacts before the queue write | `intake.py`: the received text is queued | `test_api_accept.py` | 2 failed, 43 passed |
| KB7 | The event limit holds after redaction | `intake.py`: the check is never true | `test_api_accept.py` | 1 failed, 44 passed |

After them the unit and contract suite passed again: 1,917 tests.

## Stage D, 2026-12-26 (evidence kind: fixture; KD5: PostgreSQL in containers)

| # | Rule | Change that removed it | Tests run | Result |
|---|---|---|---|---|
| KD1 | Content is shown only for an allowed project | `answers.py`: the check is never true | `test_query_api.py` | 1 failed, 153 passed |
| KD2 | Stored content is redacted again on reading | `answers.py`: the stored text is returned | the same | 1 failed, 153 passed |
| KD3 | The token decides the project | `query_routes.py`: the check is never true | the same | 94 failed, 60 passed |
| KD4 | No raw path becomes a label | `metrics.py`: the path is returned | `test_metrics.py`, `test_query_api.py` | 2 failed, 167 passed |
| KD5 | The statement itself separates projects | `queries.py`: the project condition is always true; image rebuilt | `test_query_stack.py`, 2 tests | 1 failed, 1 passed; both passed after the file and the image were restored |
