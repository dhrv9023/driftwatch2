# Phase 1, step F: the last S1/S2 fixes after the closing audit

The independent closing audit of `6ae3b87` found no S1 issue. The owner chose to fix M1, M2, M5, M4 and M7 and to move the rest to the TBD register (PHASE_GATES section 6). Decisions and corrections: ADR-0017, tenth addendum. **No gate is closed.** No further audit round is planned, so these changes have not been checked independently.

- **Date (UTC):** 2026-12-21. **Machine:** `home` ([environment.md](environment.md)). **Kind:** `fixture`.

## Commits

| Commit | Gate | Change | Tests |
|---|---|---|---|
| `b11941e` | P1-7 | M1: a malformed `.env` redefinition stops startup | 35 new in `test_settings.py` |
| `c893df7` | P1-8 | M2: tests for two untested redaction paths; no code change | 4 new; 965 passed |
| `b6974ae` | P1-8 | M5: `str` subclasses inside container arguments | 28 new; 993 passed |

No existing assertion changed. No dependency, workflow, script, schema or contract file changed.

## Kill proofs

Run in throwaway copies whose code and tests are those of `b6974ae`, and in a copy of `6ae3b87`. M1 and M5 put the old source file back under the new tests. M2 applies the audit's mutation: the whole old suite still passes, and the new test fails.

```text
M1: settings.py as at 6ae3b87
  fix reverted:
   $ uv run --locked pytest -q -p no:cacheprovider tests/unit/test_settings.py -k redefinition or unrelated or well_formed or empty_or_absent   [fixed tree]
   UTC 2026-12-21T15:35:04Z | exit 1 | 28 failed, 7 passed, 123 deselected
      FAILED tests/unit/test_settings.py::test_a_malformed_redefinition_stops_startup
  fix restored:
   $ uv run --locked pytest -q -p no:cacheprovider tests/unit/test_settings.py -k redefinition or unrelated or well_formed or empty_or_absent   [fixed tree]
   UTC 2026-12-21T15:35:11Z | exit 0 | 35 passed, 123 deselected

M5: log_config.py as at 6ae3b87
  fix reverted:
   $ uv run --locked pytest -q -p no:cacheprovider tests/unit/test_log_config.py -k inside_an_argument   [fixed tree]
   UTC 2026-12-21T15:35:12Z | exit 1 | 28 failed, 284 deselected
      FAILED tests/unit/test_log_config.py::test_a_str_subclass_inside_an_argument_is_written_as_its_own_characters
  fix restored:
   $ uv run --locked pytest -q -p no:cacheprovider tests/unit/test_log_config.py -k inside_an_argument   [fixed tree]
   UTC 2026-12-21T15:35:14Z | exit 0 | 28 passed, 284 deselected

M2a: a str subclass passes as the standard-library message
  old suite with the mutation:
   $ uv run --locked pytest -q -p no:cacheprovider   [copy of 6ae3b87]
   UTC 2026-12-21T15:35:15Z | exit 0 | 926 passed
  new test with the mutation:
   $ uv run --locked pytest -q -p no:cacheprovider tests/unit/test_log_config.py -k standard_library_message   [fixed tree]
   UTC 2026-12-21T15:35:26Z | exit 1 | 2 failed, 310 deselected
      FAILED tests/unit/test_log_config.py::test_a_str_subclass_standard_library_message_is_written_as_its_own_characters
  new test, mutation removed:
   $ uv run --locked pytest -q -p no:cacheprovider tests/unit/test_log_config.py -k standard_library_message   [fixed tree]
   UTC 2026-12-21T15:35:27Z | exit 0 | 2 passed, 310 deselected

M2b: the record-key exemption drops isinstance(value, str)
  old suite with the mutation:
   $ uv run --locked pytest -q -p no:cacheprovider   [copy of 6ae3b87]
   UTC 2026-12-21T15:35:28Z | exit 0 | 926 passed
  new test with the mutation:
   $ uv run --locked pytest -q -p no:cacheprovider tests/unit/test_log_config.py -k passed_through_extra   [fixed tree]
   UTC 2026-12-21T15:35:36Z | exit 1 | 2 failed, 310 deselected
      FAILED tests/unit/test_log_config.py::test_an_event_passed_through_extra_is_still_redacted
  new test, mutation removed:
   $ uv run --locked pytest -q -p no:cacheprovider tests/unit/test_log_config.py -k passed_through_extra   [fixed tree]
   UTC 2026-12-21T15:35:37Z | exit 0 | 2 passed, 310 deselected
```

## Checks in a fresh clone at `b6974ae`

993 passed, 0 failed, 0 skipped.

```text
$ uv run --locked poe check
UTC 2026-12-21T15:36:14Z | exit 0 | revision b6974ae
13 files already formatted
All checks passed!
Success: no issues found in 13 source files
993 passed

$ uv build --all-packages
UTC 2026-12-21T15:36:33Z | exit 0 | revision b6974ae
Successfully built dist\driftwatch_core-0.1.0.tar.gz
Successfully built dist\driftwatch_core-0.1.0-py3-none-any.whl

$ uv run --locked poe verify-wheel
UTC 2026-12-21T15:36:33Z | exit 0 | revision b6974ae
contract files: event schema valid, 17 error codes
verify-wheel: driftwatch_core-0.1.0-py3-none-any.whl passed

$ gitleaks git --redact --no-banner --no-color .
UTC 2026-12-21T15:36:36Z | exit 0 | revision b6974ae
36 commits scanned.
no leaks found

$ gitleaks dir --redact --no-banner --no-color .
UTC 2026-12-21T15:36:36Z | exit 0 | revision b6974ae
no leaks found
```

## Not run or not done

| Item | Reason |
|---|---|
| Independent validation of these changes | The owner ends the audit rounds here |
| Linux, other than through CI | No Linux machine |
| CI results in this file | CI runs after the push; reported in conversation |
| `docs/PROJECT_STATUS.md` | Not in this step's tasks |
| Items M3, M6, M8 to M12 | Moved to the TBD register |
