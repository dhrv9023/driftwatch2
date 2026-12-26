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
