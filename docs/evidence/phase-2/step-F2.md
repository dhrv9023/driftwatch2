# Phase 2, step F2: fixes for the two S2 findings of the closing audit

- **Date (UTC):** 2026-12-23. **Machine:** `home` (Windows, Docker Desktop). **Kind:** `fixture`.
- **Author:** Claude, which also wrote the code. The two defects were found by the independent audit; each was re-confirmed here by a failing test before its fix.
- **Gates:** none is closed. Closing them is the owner's decision.

## 1. F1: Redis out-of-memory answered 500 instead of 503 `backpressure`

Cause: redis-py 8.2.1 builds `OutOfMemoryError` from the server reply `OOM command not allowed ...` and drops the `OOM` code, so the text test `"OOM" in str(error)` never matched. Fix: `queue.py` catches the class. The text test remains, as `startswith("OOM ")`, only for a plain `ResponseError` that still carries the code (a proxy or another client version); it has its own test.

Kill proof (error-mapping rule): `queue.py` returned to the committed version of `3db8155`, then the new tests, then the fix restored.

| State | Command | Result |
|---|---|---|
| fix removed | `pytest tests/unit/test_queue_errors.py` | 3 failed, 3 passed (the two enqueue variants and the API test fail with the real class) |
| fix removed | `pytest tests/integration/test_memory_cap.py -m integration` | 1 failed: `OutOfMemoryError` raised through the API (500) |
| fix restored | same two commands | 6 passed; 1 passed |

Integration test (`test_memory_cap.py`): lowers `maxmemory` with `CONFIG SET` to current use plus 6 MiB for this test only and restores it in `finally`; workers stopped; events of 134,710 bytes. Measured, saved in [outputs/f2-live.json](outputs/f2-live.json): 11 requests, 36 events queued, then 5 refusals, all `backpressure`, 0 responses with status 500, stream depth 36 at the first refusal and 36 after the refusals (nothing trimmed or added); after the worker drained, all 36 rows were stored and an accept returned 202.

### Other Redis error classes on the accept path (reported, not changed)

The accept path catches `ConnectionError`, `TimeoutError`, `BusyLoadingError`, `ReadOnlyError` and `OSError` as `queue_unavailable`. Result for each class, produced by raising the real redis-py class from the client (script run at this commit):

| Class (how it arises) | enqueue | depth / ping |
|---|---|---|
| `ConnectionError`, `TimeoutError`, `BusyLoadingError`, `ReadOnlyError`, `OSError` | 503 `queue_unavailable` | same |
| `AuthenticationError`, `MaxConnectionsError` (both subclasses of `ConnectionError`) | 503 `queue_unavailable` | same |
| `OutOfMemoryError` | 503 `backpressure` (fixed) | 500 `internal` (not seen live: `XLEN` and `PING` are not refused for memory) |
| `NoPermissionError` (ACL), `ExecAbortError`, generic `ResponseError`, `MasterDownError`, `ClusterDownError`, `TryAgainError`, `NoScriptError`, `InvalidResponse`, `DataError`, `WatchError`, `AuthenticationWrongNumberOfArgsError` | 500 `internal` | 500 `internal` |

Also not mapped: `take_rate` (an `INCRBY` in a transaction, which Redis may refuse for memory) catches only the unavailable class, so an `OutOfMemoryError` there would be 500. It did not happen in the live test above, where every refusal was `backpressure`. A wrong password answers 503 `queue_unavailable`, which looks transient to a client. The 500 body holds only `{"error":"internal"}` and the log holds the exception type. The owner decides later; backlog row in PHASE_GATES section 6.

## 2. F2: quadratic regular expression in `_too_deep`

Cause and figures: ADR-0018 addendum of 2026-12-23. Fix: one pass over the text, tracking in-string and escape state; a string that never closes is not a string, and the brackets after it are counted, as before. The old expression is kept in `tests/unit/test_nesting_scan.py` only, labelled as the reference.

Equivalence: the existing unit and contract tests pass unchanged; a differential test compares the scanner with the old expression on all 5^0..5^8 texts over `" \ [ ] x` with the cap lowered to 2, on 4,000 random texts with non-ASCII, newlines and real depth, and on nine named edge cases (trailing backslash, escaped backslash before a quote, a quote at the end, brackets in strings, non-ASCII).

Time-bound tests (thresholds chosen for slow CI runners): 48 KB of `\"` after an unterminated string must finish under 2.0 s (new code: milliseconds; old code: 8.6 s); a 262,144-byte hostile event must finish under 1.0 s (new code: about 0.02 s); four hostile lines through the API under 2.0 s.

Kill proof (availability rule): `validation.py` returned to the committed version of `3db8155` (the regex), then the test, then the fix restored.

| State | Result |
|---|---|
| old regex | `assert 8.603109499999846 < 2.0` fails; 1 failed in 8.89 s |
| fix restored | 20 passed (whole file) |

(The 256 KiB test is not run against the old code: it would take minutes.)

Live check (`test_hostile_body_live.py`; image rebuilt from this tree; numbers in [outputs/f2-live.json](outputs/f2-live.json)): a 262,144-byte hostile body to the running API answered 400 in 0.026 s; four hostile lines of 250,000 bytes answered 400 in 0.072 s; 36 `/livez` polls during both requests, maximum latency 0.049 s (bound asserted: 1.0 s). Before the fix, measured by the auditor: 3.1 s for a 32 KB body, with `/livez` stalled 3.06 s.

### Regular expressions examined

| Where | Pattern | Result |
|---|---|---|
| `validation.py` `_too_deep` (old) | `"(?:[^"\\]\|\\.)*"` | super-linear; replaced |
| `validation.py` `_pattern` over the 7 distinct patterns of the event schema | bounded quantifiers or one `[^...]*` | worst 0.003 s on 256K-character inputs of eight shapes |
| `validation.py` `_TAG_CHARACTERS` | one character class | 0.002 s |
| `events.py` timestamp pattern | fixed form, `{1,6}` | under 0.001 s |
| `settings.py` `_PREFIXED_LINE` (reads the owner's `.env`, not client input) | anchored, one `\w*` | 0.03 s |
| `log_config.py` `_SEPARATORS` | one character class | 0.08 s |
| API middleware, auth, intake | no regular expression (`isdigit`, `partition`, `split`) | not applicable |

## 3. Test totals (this commit)

Unit 863 (was 837), contract 530 (unchanged), integration 33 (was 31; all 33 in one session, 5 min). None skipped; `poe check` 1,393 passed, 33 deselected; ruff format and lint, mypy strict on both platforms, build (10 files) and verify-wheel pass; gitleaks on history: no leaks (the tree scan reports only two false positives inside the local `.venv`, as in the audit).
