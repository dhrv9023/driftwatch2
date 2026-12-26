# Phase 4 self-review

**This is the builder's own review. It is not an independent validation.** Written 2026-12-26 on the home laptop. The probes ran with throwaway scripts outside the repository, against real containers. Test names are functions in `tests/`.

## Audit rules

| Rule | Covered by | Result | Gap found |
|---|---|---|---|
| AR-1 boundaries | `test_the_longest_window_is_31_days`, `test_the_most_points_are_500`, `test_the_rate_limit_at_its_edge`, `test_the_event_limit`, `test_the_limit_is_exact`, `test_nested_groups_keep_their_innermost_cause`, `test_a_limit_accepts_its_boundaries` | holds | **Two.** The query string was tested only above 1,024 characters, and the content limit of 1 MiB only far above. Both now have tests at -1, 0 and +1; the code was right |
| AR-2 real exceptions | `test_slow_and_busy_have_names_of_their_own`, `test_a_refused_command_is_an_error_not_a_zero`, `test_a_locked_table_ends_in_a_time_out`; table in [query-api.md](../../phase-4/query-api.md) | holds | none |
| AR-3 hostile input | `test_hostile_text_takes_linear_time` (limit 3 s, measured up to 0.3 s), `test_a_slow_check_does_not_block_the_event_loop` | holds | none |
| AR-4 bounds | `test_every_api_label_value_at_once_stays_within_the_maximum`, `test_more_groups_than_the_limit_make_the_cost_unknown`; probe (a) | holds | none |
| AR-5 privacy matrix | `test_with_capture_on_secrets_are_nowhere_and_text_only_in_the_stores`, `test_with_capture_off_nothing_is_anywhere`; [counts](outputs/privacy-matrix.json) | 50 shapes, 16 channels, 0 secrets; 0 markers with capture off | one in stage E, fixed: two secrets side by side |
| AR-6 fail closed | `test_a_limit_rejects_values_outside_its_range`, `test_a_malformed_redefinition_stops_startup`, `test_any_other_trace_viewer_stops_startup` | holds | none |
| AR-7 no dead mappings | `test_without_postgres_the_answer_is_503_and_never_empty`, `test_too_many_queries_get_429`, `test_hanging_queries_leave_ingestion_alone`; all three 503 reasons were also seen on the real stack | holds | none |
| AR-8 true records | `poe check-docs`: 11 checks | 0 mistakes | **One.** The note that lifts the rule of P3-6 still said "no secret found" without the later correction. Corrected in PHASE_GATES |
| AR-9 measurement | criterion committed in `8bfb07e`, before any run; `test_the_published_results_follow_from_their_files` | holds: 14 runs, 3 invalid and repeated once, all listed in [results.md](results.md) | none |
| AR-10 compatibility | the whole Phase 2 and 3 suites; the 11 scenarios and both Phase 3 proofs again ([outputs](MANIFEST.md)) | holds | none in the product; three tests changed, see below |
| AR-11 idempotence | [test runs](outputs/test-runs.txt): random order, and every integration test alone; 0 containers and volumes left | holds after corrections | **Three tests** depended on order, statistics or the speed of the machine |
| AR-12 no silent loss | `test_a_killed_worker_loses_nothing_and_duplicates_nothing`, `test_a_full_redis_loses_no_dead_letter`, `test_workers_at_the_same_time_never_double_an_entry`; proof scenario "worker killed": 500 accepted, 500 stored | holds | none |
| AR-13 documents work | the fresh clone below | holds | **One.** `gitleaks dir`, as CONTRIBUTING says to run it, ended with status 1 |
| AR-14 honest figures | figures here name load and machine | holds; [results.md](results.md) says what the data does not show | none |

## (a) Hostile input

200,000 extra rows, one request id with 5,000 events. Kind: stub. Each figure is one run of seconds on the home laptop, not a load test.

- 39 malformed requests sent through a raw socket: control characters, half characters, invalid UTF-8, line breaks, repeated and unknown names, up to 1 MB of query string, impossible dates, path traversal, SQL, right-to-left text, two tokens, both length headers, 200 headers, no HTTP at all. **No 5xx, no answer repeated what was sent, the slowest took 0.03 s.**
- With two `Authorization` headers the first one counts. This gives nothing to a caller without a valid token.
- Largest questions, 5 times each: 31 days as a summary 0.21 to 0.25 s; 31 daily steps 0.12 to 0.15 s; 499 hourly steps 0.12 to 0.15 s; the request with 5,000 events 0.05 to 0.09 s, 100 events shown, `truncated`.
- 300 queries at once: 12 answered, 266 refused with 429, 22 with 503 `query_busy`, in 1.2 to 1.4 s. The API stayed alive with 100 half-open connections beside them.
- Memory of the API process: 103 MiB before, 105 to 106 MiB at its highest.

## (b) Canary sweep

One canary, made at run time, went into parameter names and values, paths, the method, the `Authorization`, `User-Agent`, `Cookie`, `baggage` and `tracestate` headers, event content and attributes, and a question to the sample application. Project without capture. **0 hits** in the logs of all containers, both metric endpoints, Prometheus, Grafana, Jaeger, the answers and the content column. Request ids and attributes are stored as the contract says, so the other columns were not searched.

## (c) Ten mutations

Run 10, killed 10, survived 0. Eight were killed by the unit tests. M8 and M9 survived those and were killed by the integration tests of the same code.

| # | Change | Killed by |
|---|---|---|
| M1 | event limit: `>` becomes `>=` | unit, 1 failed |
| M2 | longest window: `>` becomes `>=` | unit, 1 failed |
| M3 | rate limit: `>` becomes `>=` | unit, 3 failed |
| M4 | a cancelled statement is called an outage | unit, 2 failed |
| M5 | `project_id` is not checked when authentication is off | unit, 3 failed |
| M6 | redaction: a name in two words loses its second word | unit, 2 failed |
| M7 | the count exemption accepts `true` | unit, 7 failed |
| M8 | dead-letter retention in the wrong unit | integration, 1 failed |
| M9 | the cursor of a full batch starts again at the beginning | integration, 1 failed |
| M10 | a total with a missing part is called measured | unit, 1 failed |

## (d) Documents

`poe check-docs` found nothing. The documents that this phase changed were read against the code; the P3-6 note was the only wrong statement.

## (e) Fresh clone

A clone of the pushed branch (`e26c8a4`), commands as written. Kinds: stub, fixture.

| Command | Result |
|---|---|
| README "Run it": `poe new-token`, `docker compose ... up --build --wait`, `curl` | all services healthy after 26 s with images built before; an answer with a citation; Grafana, Prometheus and Jaeger answered 200 |
| The example of query-api.md | a time series |
| `examples/send_one_event.py`, `poe reconcile` against that stack | `queued 1, rejected 0`; 4 accepted, 4 stored, balanced |
| README "Try the validator" | 8 lines with `missing_field` |
| `docker compose ... down --volumes` | nothing left |
| `poe check`, `poe build`, `poe verify-wheel`, `gitleaks git --redact .` | exit 0; 2,415 tests passed |
| `gitleaks dir --redact .` | **exit 1:** two known false findings in the package `sqlalchemy`, and two in pytest's cache, which held a test id with the header of a key. The test ids are neutral now; CONTRIBUTING names the two that remain |
| `poe test-integration` | 93 passed |
| `poe proof`, `poe proof-rag`, `poe proof-observability` | passed |

The two `-live` commands ran in the working copy, not in the clone.

## Open

- **One unexplained 503.** In one run with several stacks at once, a question to the sample application got status 503 where 200 was expected (`test_captured_content_is_redacted_everywhere_and_never_traced`). The test did not record the reason. It did not come back in six further runs of that file, three of them at the same time. The likely cause is a time-out of 2 s for a new database connection on an overloaded machine; **this is not proven**. The test now shows the answer.
- **Not probed:** days of operation, several API processes, a Grafana page in a browser, vulnerabilities in the images.
