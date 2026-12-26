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

## Stage E, 2026-12-26 (evidence kind: fixture)

| # | Rule | Change that removed it | Tests run | Result |
|---|---|---|---|---|
| KE1 | A dead letter that is no valid event loses its text after the retention | `worker.py`: the text is always kept | `test_retention.py` | 6 failed, 14 passed |
| KE2 | A dead letter of a project that may not capture has no content | `worker.py`: the check is never true | the same | 2 failed, 18 passed |
| KE3 | Retention touches only rows with content (audit F6) | `persist.py`: the condition removed | the same | 1 failed, 19 passed |
| KE4 | The Collector removes the status text (audit F6) | `otel-collector.yaml`: the line removed | `test_genai_mapping.py` | 1 failed, 14 passed |
| KE5 | `tracestate` is not read (audit F7) | `telemetry.py`: the name added | `test_sample_app.py` | 1 failed, 62 passed |
| KE6 | Half a character or NUL makes an answer malformed (audit F2) | `prompt.py`: the check removed | the same | 3 failed, 60 passed |
| KE7 | A count is shown only as a whole number | `log_config.py`: any value is accepted | `test_log_config.py` | 8 failed, 330 passed |
| KE8 | A made-up source name is not shown | `log_config.py`: any name in brackets is shown | the same | 5 failed, 333 passed |
| KF1 | A quote that opens the next value does not close the one before | `redaction.py`: the condition never matches | `test_redaction_shapes.py` | 9 failed, 112 passed |
| KF2 | `;access key:` starts a new pair | `redaction.py`: names with a space not known | the same | 2 failed, 119 passed |

## Closeout, 2026-12-26 (evidence kind: fixture)

| # | Rule | Change that removed it | Tests run | Result |
|---|---|---|---|---|
| KH1 | A query is stopped in PostgreSQL, not only given up by the API (closing audit F1) | `queries.py`: only the statement timeout removed, image rebuilt | `test_a_locked_table_ends_in_a_time_out` | 1 failed: 5.01 s of 4.5 s allowed, three statements still running. Restored: 1 passed ([output](outputs/closeout-f1-kill-proof.txt)) |
