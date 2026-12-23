# Phase 2 kill proofs (ADR-0018 D27, PLAN section 8.4)

For each rule: the rule was removed from committed source, the named test was run and failed, the
source was restored with `git checkout -- <file>`, and the same test passed again. Run on the home
laptop, 2026-12-23. Evidence kind: fixture. Output lines are copied as printed (pytest `-q`).

| # | Rule | Source change made to remove the rule | Test | Removed | Restored |
|---|---|---|---|---|---|
| 1 | No unknown key name in an error body (the privacy rule's error surface; logs, metrics, stream and database are covered by scenario 10) | `validation.py`: the `unknown_field` path names the unknown keys | `test_api_accept.py::test_no_error_body_holds_a_submitted_value_or_an_unknown_key` | 1 failed | 1 passed |
| 2 | Content capture off by default and enforced at ingestion | `validation.py`: the capture check accepts every project | `test_api_accept.py::test_content_is_refused_by_default` | 1 failed | 1 passed |
| 3 | Code, status and surface come from the registry | `responses.py`: `status_of` returns 400 for every api code | `test_api_accept.py::test_every_api_code_maps_to_its_registry_status` | 14 failed, 1 passed (the one 400 code) | 15 passed |
| 4 | Commit before acknowledgement | `worker.py`: `_commit` acknowledges the entries before it opens the transaction | `test_worker_stack.py::test_a_killed_worker_loses_nothing_and_duplicates_nothing` (both variants) | 2 failed: kill-before-commit ended with 0 of 20 rows (acknowledged, then lost); kill-after-commit found `XLEN` 0 where at least 20 must stay unacknowledged | 2 passed |
| 5 | No trimming of unprocessed entries | `queue.py`: the stream write gets `MAXLEN 100` (exact), below the scenario's guard of 200 | `test_scenarios.py::test_s07_backpressure_never_trims` | 1 failed: no back-pressure refusal at all, because the trim kept the stream under the guard while every batch was reported queued | 1 passed |
| 6 | 202 only after the durable stream write | `intake.py`: a failed stream write is ignored and the events reported queued | `test_api_accept.py::test_a_failed_stream_write_is_never_reported_as_queued` | 1 failed | 1 passed |
| 7 | Exception hooks (D19) | `log_config.py`: `install_exception_hooks` returns without installing | `test_log_config_phase2.py::test_uncaught_exception_messages_never_reach_stderr` | 1 failed | 1 passed |
| 8 | Unusual objects while formatting (D19) | `log_config.py`: the walk catches only the old list of errors | `test_log_config_phase2.py::test_an_unreadable_object_is_named_by_type_and_counted` | 1 failed | 1 passed |

## What the proofs found

- Rule 6, first attempt: the rule was removed and the test then in use (`test_an_unavailable_queue_never_says_queued`) **still passed**, because its fake queue failed at the rate-limit check, before the stream write. A test in which only the write fails was added; with the rule removed it fails, so the proof above uses it.
- Rules 4 and 5 ran against the Docker integration stack (`-m integration`) on 2026-12-23. The worker runs from source and scenario 07 runs the API in-process, so no image rebuild was involved. The integration stacks were removed afterwards.
