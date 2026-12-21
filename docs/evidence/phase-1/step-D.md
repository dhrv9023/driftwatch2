# Phase 1, step D: remediation of the independent audit

- **Date:** 2026-12-20 (machine local date, +05:30)
- **Machine:** `home` (fingerprint: [environment.md](environment.md))
- **Branch:** `phase-1/foundation`, from `c7f0b7c`
- **Kind:** `fixture`. Format, lint, type, build, scan and documentation results are static checks (ADR-0017 G8).
- **Decisions:** ADR-0017, fifth addendum. **No gate is closed.**

## Commits, checks and CI

Each local count is from `uv run --locked poe check` before the commit. CI results were read from GitHub's public API; job logs were not read.

| Commit | Content | Tests (contract + unit) | CI run | Conclusion |
|---|---|---|---|---|
| `c7f0b7c` | Before the remediation | 362 (214 + 148) | 50635187628 | success |
| `66af96b` | Decisions and records | 362 (214 + 148) | 50638885469 | success |
| `99445e1` | Logging | 470 (214 + 256) | 50639115908 | success |
| `5c549d1` | Validator and contract | 714 (458 + 256) | 50649443365 | success |
| `bf9b963` | README and CONTRIBUTING | 714 (458 + 256) | 50649576778 | success |

In each of these runs both `checks` jobs and both `secret-scan` jobs concluded `success`. No run failed. The commit that adds this file runs CI after it is pushed, so its result is not recorded here.

## Findings

| ID | Status | Commit | Tests added | Kill proof | Documents |
|---|---|---|---|---|---|
| F1 | FIXED | `99445e1` | `test_named_tuples_are_redacted_by_field_name` | yes | ADR L4 |
| F2 | FIXED | `99445e1` | `test_arguments_are_cleaned_before_formatting`, `test_plain_arguments_still_format_and_data_is_unchanged` | yes | ADR L4, CONTRIBUTING |
| F3 | FIXED | `5c549d1` | six "4400-digit integer" boundary fixtures | yes | CONTRACT |
| F4 | FIXED (test gap) | `99445e1` | `test_stack_info_adds_no_stack_and_no_source_line` | yes | ADR L4 |
| F5 | FIXED | `5c549d1` | 256 and 257 citations and `source_id` fixtures; `test_every_excluded_code_point_is_refused_by_both`, `test_every_other_code_point_is_accepted_by_both`, `test_identifier_limits_match_the_schema` | yes | ADR A6, CONTRACT, schema, views |
| F6 | FIXED | `99445e1` | `test_added_key_names_are_redacted_at_depth`, `test_keys_left_out_on_purpose_are_kept` | yes | ADR L4 |
| F7 | FIXED | `5c549d1` | `test_bytearray_is_treated_like_bytes`, `test_bytearray_and_bytes_refuse_other_encodings`, `test_other_types_are_a_programmer_error` | yes | CONTRACT, ADR |
| F8 | FIXED | `66af96b` | none (document) | - | PROJECT_STATUS |
| F9 | RECORDED | `66af96b` | none (document) | - | PHASE_GATES section 5 |
| F10 | RECORDED | `66af96b` | none (document) | - | step-B3.md, step-B4.md. step-B2.md makes no such claim, so it has no note |
| F11 | **OPEN** | - | - | - | The approved plan was not supplied. It was not reconstructed. Needed: the plan's text or file |
| F12 | RECORDED | `66af96b` | none | - | ADR |
| F13 | RECORDED | `66af96b` | none | - | ADR, PHASE_GATES |
| F14 | FIXED | `5c549d1` | `test_a_non_string_key_is_a_value_error_too`, `test_a_structure_that_refers_to_itself_is_refused`, `test_a_shared_object_is_not_a_cycle` | yes | CONTRACT, ADR |
| F15 | FIXED | `99445e1` | `test_a_bad_format_gives_a_fixed_record`, `test_a_huge_integer_field_gives_a_fixed_record`, `test_a_failed_write_reports_only_the_error_type` | yes | ADR L4 |
| F16 | FIXED | `99445e1` | `test_self_references_give_small_output`, `test_a_shared_container_is_not_called_a_cycle`, `test_containers_are_capped_at_100_items`, `test_the_record_has_a_total_budget` | yes | ADR L4 |
| F17 | FIXED; description DECIDED NO CHANGE | `5c549d1` | five rejection fixtures | yes | ADR |
| F18 | FIXED and RECORDED | `66af96b`, `bf9b963` | none | - | CONTRIBUTING, ADR, PROJECT_STATUS, PHASE_GATES |
| R1 | FIXED | `99445e1` | `test_frame_paths_show_no_local_folders`, `test_a_file_outside_every_known_folder_is_logged_by_name_only` | yes | ADR R1 |
| R2 | FIXED | `bf9b963` | none (fresh clone below) | - | README |

## Kill proofs

A throwaway copy of the tree before each code commit. One fix was reverted at a time, the named tests were run, the file was restored and they were run again. Removing `maxItems` altogether stopped test collection (the typed view reads it), so the last block shows the limit raised instead.

### Logging

```text
F1 | named tuples treated as plain tuples
   reverted: exit 1 | 2 failed, 142 deselected in 0.79s
   failing: test_named_tuples_are_redacted_by_field_name
   restored: exit 0 | 2 passed, 142 deselected in 0.68s
F2 | arguments formatted without cleaning
   reverted: exit 1 | 24 failed, 4 passed, 116 deselected in 0.82s
   failing: test_arguments_are_cleaned_before_formatting
   restored: exit 0 | 28 passed, 116 deselected in 0.77s
F4 | stack_info pop replaced by pass
   reverted: exit 1 | 4 failed, 140 deselected in 0.77s
   failing: test_stack_info_adds_no_stack_and_no_source_line
   restored: exit 0 | 4 passed, 140 deselected in 0.71s
F6 | hyphen normalisation removed
   reverted: exit 1 | 9 failed, 27 passed, 108 deselected in 0.79s
   failing: test_added_key_names_are_redacted_at_depth
   restored: exit 0 | 36 passed, 108 deselected in 0.72s
F6 | new substrings removed
   reverted: exit 1 | 18 failed, 18 passed, 108 deselected in 0.84s
   failing: test_added_key_names_are_redacted_at_depth
   restored: exit 0 | 36 passed, 108 deselected in 0.80s
F6 | new content keys removed
   reverted: exit 1 | 10 failed, 26 passed, 108 deselected in 0.78s
   failing: test_added_key_names_are_redacted_at_depth
   restored: exit 0 | 36 passed, 108 deselected in 0.78s
F15 | no fixed record for a failed format
   reverted: exit 1 | 20 failed, 124 deselected in 0.77s
   failing: test_a_bad_format_gives_a_fixed_record, test_a_huge_integer_field_gives_a_fixed_record
   restored: exit 0 | 20 passed, 124 deselected in 0.78s
F16 | cycle detection removed
   reverted: exit 1 | 4 failed, 140 deselected in 0.83s
   failing: test_self_references_give_small_output
   restored: exit 0 | 4 passed, 140 deselected in 0.75s
F16 | per-container cap removed
   reverted: exit 1 | 1 failed, 143 deselected in 0.75s
   failing: test_containers_are_capped_at_100_items
   restored: exit 0 | 1 passed, 143 deselected in 0.72s
F16 | record budget removed
   reverted: exit 1 | 1 failed, 143 deselected in 1.26s
   failing: test_the_record_has_a_total_budget
   restored: exit 0 | 1 passed, 143 deselected in 0.69s
R1 | absolute frame file names logged
   reverted: exit 1 | 7 failed, 137 deselected in 2.43s
   failing: test_a_file_outside_every_known_folder_is_logged_by_name_only, test_frame_paths_show_no_local_folders
   restored: exit 0 | 7 passed, 137 deselected in 0.82s
```

### Validator and contract

```text
F3 | integer overflow guard replaced by raise
   reverted: exit 1 | 13 failed, 445 passed in 6.93s
   failing: test_boundary_rules, test_bytearray_is_treated_like_bytes, test_every_active_code_and_no_reserved_code_is_produced_by_a_fixture
   restored: exit 0 | 458 passed in 7.28s
F5 | citations maxItems removed
   reverted: exit 2 | 1 error in 0.68s
   failing: ERROR tests/contract/test_event_contract.py
   restored: exit 0 | 457 passed, 1 deselected in 5.07s
F5 | source_id pattern removed
   reverted: exit 1 | 14 failed, 443 passed, 1 deselected in 4.85s
   failing: test_every_excluded_code_point_is_refused_by_both, test_identifier_limits_match_the_schema, test_schema_and_typed_view_agree
   restored: exit 0 | 457 passed, 1 deselected in 5.06s
F7 | bytearray left to json.loads
   reverted: exit 1 | 7 failed, 194 passed, 257 deselected in 0.85s
   failing: test_bytearray_and_bytes_refuse_other_encodings, test_bytearray_is_treated_like_bytes
   restored: exit 0 | 201 passed, 257 deselected in 0.88s
F7 | type guard removed
   reverted: exit 1 | 4 failed, 454 deselected in 0.56s
   failing: test_other_types_are_a_programmer_error
   restored: exit 0 | 4 passed, 454 deselected in 0.55s
F14 | shape guard removed
   reverted: exit 1 | 5 failed, 4 passed, 449 deselected in 60.64s (0:01:00)
   failing: test_a_structure_that_refers_to_itself_is_refused, test_non_string_key_is_a_programmer_error
   restored: exit 0 | 9 passed, 449 deselected in 2.73s
F17 | space allowed in project_id
   reverted: exit 1 | 1 failed, 441 passed, 16 deselected in 4.99s
   failing: test_schema_and_typed_view_agree
   restored: exit 0 | 442 passed, 16 deselected in 4.96s
F17 | hyphen allowed in operation
   reverted: exit 1 | 1 failed, 441 passed, 16 deselected in 5.01s
   failing: test_schema_and_typed_view_agree
   restored: exit 0 | 442 passed, 16 deselected in 5.46s
F17 | uppercase/hyphen allowed in attribute key
   reverted: exit 1 | 2 failed, 440 passed, 16 deselected in 5.61s
   failing: test_schema_and_typed_view_agree
   restored: exit 0 | 442 passed, 16 deselected in 5.10s
F17 | event_type value added
   reverted: exit 1 | 1 failed, 441 passed, 16 deselected in 5.16s
   failing: test_schema_and_typed_view_agree
   restored: exit 0 | 442 passed, 16 deselected in 4.94s
F17 | registry description changed (expected to survive)
   reverted: exit 0 | 714 passed in 6.08s
   failing: -
   restored: exit 0 | 714 passed in 5.99s
F5 | citations limit raised from 256
   reverted: exit 1 | 2 failed, 455 passed, 1 deselected in 4.17s
   failing: test_identifier_limits_match_the_schema, test_schema_and_typed_view_agree
   restored: exit 0 | 457 passed, 1 deselected in 3.79s
```

### The audit's four surviving mutations

| Mutation | Now |
|---|---|
| Integer overflow guard replaced by a raise | killed (F3) |
| `stack_info` pop replaced by pass | killed (F4) |
| Space in `project_id`; hyphen in `operation`; uppercase or hyphen in an attribute key; extra `event_type` | each killed, with the hash and documentation tests excluded (F17) |
| Registry description changed | survives, as decided |

## Other proofs

- `uv build --all-packages` and `uv run --locked poe verify-wheel` passed before the logging and validator commits, and again in the fresh clone.
- **Fresh clone** of the public repository at `bf9b963`, following "Getting the code" and "Set up": locked sync, 714 passed, build and wheel check passed, 0 lines in `git status`. The uv cache of this machine was used.
- **gitleaks 8.30.1** at `bf9b963`: history, 22 commits, 0 findings; working tree, 0 findings.
- **Personal-data search** over the 18 changed files, their added lines and the four commit messages: email addresses, user, host and author names, user-profile or home paths and token-like strings: 0. Local project folder paths: 0 in added lines and messages; they remain in unchanged lines of step-B3.md and step-B4.md (recorded in B4). The repository owner's public handle appears in the clone address in README.md, as instructed.

## Gate matrix

"Supported" means that evidence exists. **No gate is closed.**

| ID | Gate text (verbatim from docs/PHASE_GATES.md) | State | Evidence | Still open |
|---|---|---|---|---|
| P1-1 | Clean install works from the documented instructions on the home machine and in CI | supported | Fresh clone at `bf9b963` following the new README instructions; CI run 50649576778 | Installing Git and uv from their pages NOT RUN |
| P1-2 | Backend builds; lint and type checks pass. The frontend build is deferred to Phase 10A (ADR-0013, Accepted 2026-12-18, which replaces the roadmap's Phase 1 frontend build and CI check 7) | supported | Lint, types, build and `verify-wheel` locally and in CI (static check) | Owner's closeout |
| P1-3 | Unit tests pass, with counts reported | supported | 714 passed locally: 458 contract, 256 unit, none skipped | CI test counts not read (need the job log) |
| P1-4 | CI fails when a deliberately broken unit test is introduced, and when a lint violation is introduced | supported | Unchanged: step-B5.md, runs 50634698000 and 50634698309 | Owner's closeout |
| P1-5 | Invalid event payloads are rejected by schema tests (missing required field, wrong type, unknown schema version, oversized attributes, content fields without capture setting) | supported | tests/contract, with the new identifier, limit and huge-integer fixtures | Owner's closeout |
| P1-6 | The contract format is language-neutral and versioned (`schema_version`). **The documented, versioned error-code list is part of the API contract and is finalised in this phase. A "stable error code" is an entry in that list; a code is not renamed or reused within a contract version, and dead-letter reasons use these codes. This is the only definition of the term** | supported | Schema, registry, docs/CONTRACT.md and its test | F11: the code list's stated source (the plan) is not in the repository |
| P1-7 | Typed settings validate on startup; **content capture defaults to off** | supported | Unchanged: tests/unit/test_settings.py | Owner's closeout |
| P1-8 | Structured logging carries correlation IDs and redacts secrets | supported | F1, F2, F4, F6, F15, F16 and R1 tests with the kill proofs below | The limits under "Known gaps" |
| P1-9 | Secrets are not committed or printed by tests | supported | gitleaks, history and working tree: 0 findings; scan jobs green | CI commit count not read |
| P1-10 | Python version, package manager and lockfile are chosen and pinned | supported | Unchanged: no dependency or lockfile change | Owner's closeout |
| P1-11 | Health/readiness conventions are documented in an engineering guide (`CONTRIBUTING.md` or equivalent). **Readiness has three states: *ready* (every dependency works); *degraded* (the service still performs its accept function, but a dependency that the accept path does not need is down, for example PostgreSQL for the ingestion API, ADR-0009 item 4); *not ready* (the service cannot perform its accept function, for example Redis unavailable). The HTTP status mapping of the three states is `TBD (Phase 1)`. This is the only definition of "degraded"** | open | CONTRIBUTING.md, "Health and readiness"; superseded-statement row added | Owner's review |
| P1-12 | Migration discipline and local environment conventions are documented | open | CONTRIBUTING.md, "Database migrations" and "Local environment" | Owner's review |

## Known gaps

1. **F11** is open.
2. Redaction still knows key names only. Text inside a message string, `(name, value)` pair lists, JSON held in a string, other key names, a `str` subclass used as a field value, and Python warnings are not recognised.
3. "Logging never raises" covers formatting and conversion errors. Another exception raised by caller data (for example a custom mapping whose `items()` raises `RuntimeError`) is not caught.
4. The record's `event` text and other strings have no length limit. Arguments and the record each have their own budget of 10,000 values.
5. An installed package has no project root, so its caller's files are logged by file name only.
6. A `source_id` can still carry 256 short strings. The C1 control characters other than U+0085, and invisible format characters such as U+200B, are accepted.
7. `validate_object` refuses cycles. A non-JSON value with very many shared references can still be slow to validate.
8. Linux is covered only by CI.

## Differences from the remediation instructions

1. **F13:** ADR-0017's header "Overrides" line was not edited, because accepted text is not edited. The override is in the fifth addendum.
2. **F14:** the new exception is both a `ValueError` and a `TypeError`, so that the existing `TypeError` assertion still holds.
3. **F15:** `test_a_record_that_cannot_be_written_does_not_print_its_arguments` asserted the old behaviour (nothing on stdout, one line on stderr). It now asserts the fixed record and that the canary is in neither stream. A new test covers the stderr path with a failing stream.
4. **Other changed assertions:** the expected denylist (F6) and the schema digest (F5). No test was deleted. Two fixture helpers were extended.
5. **F5:** the pattern lists the excluded characters instead of using `\s`, and leaves the length to `minLength` and `maxLength`. The schema definition `name` became `source_id`.
6. **F16:** the depth limit of 10 stays beside the new bounds. The record's own text is exempt from the budget, and a traceback keeps its innermost 100 frames.
7. **R2:** a third command, `git switch phase-1/foundation`, was added, because `main` has no README or code.
8. Commit messages carry no `Co-Authored-By` line, because it contains an email address.
9. The F2 limit statement entered CONTRIBUTING.md with the decisions commit, before the code.

## Added 2026-12-20: every existing assertion or expectation changed by the remediation

Found with `git diff c7f0b7c -- tests/`, by reading every removed or replaced line and every changed expected value. None was found to be weaker, so none was changed again.

### 1. Failed log write (F15), tests/unit/test_log_config.py

Old, in `test_a_record_that_cannot_be_written_does_not_print_its_arguments`:

```python
assert captured.out == ""
assert captured.err == "log record could not be written: TypeError\n"
```

New, in the same test:

```python
assert canary not in captured.out + captured.err
assert captured.err == ""
assert json.loads(captured.out) == {
    "event": "log_record_failed",
    "level": "info",
    "logger": "library",
    "error_type": "TypeError",
}
```

New test `test_a_failed_write_reports_only_the_error_type`, with a stream that fails:

```python
assert captured.out == ""
assert captured.err == "log record could not be written: OSError\n"
```

- **Why:** F15 changed the behaviour: a format error now writes a fixed record instead of only a line on stderr.
- **Why at least as strong:** the whole record is compared for equality, stderr must be empty and the argument must be in neither stream. The stderr path is still compared exactly, now for a real write failure.

### 2. Denylist (F6), tests/unit/test_log_config.py

`test_the_denylist_is_the_approved_one` compares two sets for equality, before and after. Old `REDACTED_KEYS` expectation: the old entries only. New: the same plus `prompt`, `completion`, `messages`, `message_content`, `page_content`. Old `REDACTED_KEY_PARTS`: `password`, `secret`, `token`, `api_key`, `apikey`, `authorization`, `credential`. New: the same plus `passwd`, `pwd`, `passphrase`, `private_key`, `access_key`, `bearer`, `cookie`, `session_id`, `sessionid`, `dsn`, `connection_string`, `database_url`.

- **Why:** F6 added names. **Why at least as strong:** still an exact equality, and no entry was removed.

### 3. Schema hash (F5), tests/contract/test_event_contract.py

Old: `assert digest == "71d35a888892d63b6899096aea0c4a5510e08fd3d909f20c538d14ed4b77d8ed"`, docstring "Version 1.0 is never edited".
New: `assert digest == "3cf3bc03116e265aa8694011123d96e5a786adab949ad79733ea6bb76ef61e19"`, docstring "A released version is never edited", with the earlier digest recorded.

- **Why:** the schema was corrected before release (A6). **Why at least as strong:** still an exact equality of the whole file.

### 4. Fixture helpers, tests/contract/test_event_contract.py

`_event` and `_body` built one expression each. Both were extended with new keys (`citations`, `digits`, and `@@` in `member`); a fixture without them gives the same input as before. No assertion changed.

### F14 error base classes

No existing assertion was changed for F14. `test_non_string_key_is_a_programmer_error` still expects `TypeError`. The production class `NotJsonError` derives from both `ValueError` and `TypeError` so that it holds.

The only other replaced test lines are import statements.

## Added 2026-12-20: follow-up to the remediation (`source_id` characters)

Decisions: ADR-0017, sixth addendum. This section updates the figures, known gap 6 and the gate matrix above; the earlier text is kept as written. **No gate is closed.**

### Commits, checks and CI

| Commit | Content | Tests (contract + unit) | CI run | Conclusion |
|---|---|---|---|---|
| `caf12bb` | The evidence above | 714 (458 + 256) | 50649805405 | success |
| `231ce1c` | Decisions, TBD rows, test-change disclosure | 714 (458 + 256) | 50651913143 | success |
| `80b104f` | `source_id` characters | 778 (522 + 256) | 50652791364 | success |

In each run both `checks` jobs and both `secret-scan` jobs concluded `success`. No run failed. The counts are local; **CI test counts are unread**, because no job log was supplied. The commit that adds this section runs CI after it is pushed, so its result is not recorded here.

### F11

**Still open.** The approved plan was requested for committing, but the message held only a placeholder. No plan file exists, so there is no comparison of section 2m or the G2 list.

### Kill proofs for the new exclusions

In a throwaway copy, one exclusion was removed at a time and tests/contract/test_event_contract.py was run without the schema hash test, so that only behaviour could fail. Each named fixture failed; after restoring, the file passed.

```text
pattern token \u0080-\u009f removed
   removed: exit 1 | 4 failed, 498 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+0080]
   FAILED test_schema_and_typed_view_agree[citations source_id with U+0085]
   FAILED test_schema_and_typed_view_agree[citations source_id with U+009F]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u00a0 removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+00A0]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u00ad removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+00AD]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u1680 removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+1680]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u180e removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+180E]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u2000-\u200a removed
   removed: exit 1 | 3 failed, 499 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+2000]
   FAILED test_schema_and_typed_view_agree[citations source_id with U+200A]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u200b-\u200f removed
   removed: exit 1 | 3 failed, 499 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+200B]
   FAILED test_schema_and_typed_view_agree[citations source_id with U+200F]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u2028 removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+2028]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u2029 removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+2029]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u202a-\u202e removed
   removed: exit 1 | 3 failed, 499 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+202A]
   FAILED test_schema_and_typed_view_agree[citations source_id with U+202E]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u202f removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+202F]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u205f removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+205F]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u2060-\u2064 removed
   removed: exit 1 | 3 failed, 499 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+2060]
   FAILED test_schema_and_typed_view_agree[citations source_id with U+2064]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u2066-\u206f removed
   removed: exit 1 | 3 failed, 499 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+2066]
   FAILED test_schema_and_typed_view_agree[citations source_id with U+206F]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \u3000 removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+3000]
   restored: exit 0 | 502 passed, 1 deselected
pattern token \ufeff removed
   removed: exit 1 | 2 failed, 500 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+FEFF]
   restored: exit 0 | 502 passed, 1 deselected
validator tag rule removed
   removed: exit 1 | 7 failed, 495 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+E0000]
   FAILED test_schema_and_typed_view_agree[citations source_id with U+E0041]
   FAILED test_schema_and_typed_view_agree[citations source_id with U+E007F]
   restored: exit 0 | 502 passed, 1 deselected
typed view tag rule removed
   removed: exit 1 | 6 failed, 496 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+E0041]
   restored: exit 0 | 502 passed, 1 deselected
tag rule no longer walks citations
   removed: exit 1 | 5 failed, 497 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[citations source_id with U+E0041]
   restored: exit 0 | 502 passed, 1 deselected
tag rule no longer walks retrieved_passages
   removed: exit 1 | 1 failed, 501 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[retrieved_passages source_id with U+E0041]
   restored: exit 0 | 502 passed, 1 deselected
tag rule no longer walks documents
   removed: exit 1 | 1 failed, 501 passed, 1 deselected
   FAILED test_schema_and_typed_view_agree[documents source_id with U+E0041]
   restored: exit 0 | 502 passed, 1 deselected
ALL PROOFS HELD 21
```

### Other proofs, at `80b104f`

- `uv build --all-packages` and `uv run --locked poe verify-wheel` passed.
- **Anonymous clone** into a new temporary folder with a temporary uv cache, following "Getting the code" and "Set up" as written: 778 passed, build and wheel check passed, 0 lines in `git status`. The folder was deleted. A first attempt omitted `--all-packages` from `uv sync` and was discarded.
- **gitleaks 8.30.1:** history, 25 commits, 0 findings; working tree, 0 findings.
- **Personal-data search** over the 20 files changed since `c7f0b7c`, their added lines and the six commit messages: email addresses, user, host and author names, user-profile or home paths and token-like strings: 0. Local project folder paths: 0 in added lines and messages; 3 files hold them in earlier lines (step-B2.md, step-B3.md, step-B4.md).

### Gate matrix

"Supported" means that evidence exists. **No gate is closed.**

| ID | Gate text (verbatim from docs/PHASE_GATES.md) | State | Evidence | Still open |
|---|---|---|---|---|
| P1-1 | Clean install works from the documented instructions on the home machine and in CI | supported | Anonymous clone of `80b104f` following README.md; CI run 50652791364 | Installing Git and uv from their pages NOT RUN |
| P1-2 | Backend builds; lint and type checks pass. The frontend build is deferred to Phase 10A (ADR-0013, Accepted 2026-12-18, which replaces the roadmap's Phase 1 frontend build and CI check 7) | supported | Lint, types, build and `verify-wheel` locally and in CI (static check) | Owner's closeout |
| P1-3 | Unit tests pass, with counts reported | supported | 778 passed locally: 522 contract, 256 unit, none skipped | CI test counts unread |
| P1-4 | CI fails when a deliberately broken unit test is introduced, and when a lint violation is introduced | supported | Unchanged: step-B5.md, runs 50634698000 and 50634698309 | Owner's closeout |
| P1-5 | Invalid event payloads are rejected by schema tests (missing required field, wrong type, unknown schema version, oversized attributes, content fields without capture setting) | supported | tests/contract, now with fixtures for every refused `source_id` class | Owner's closeout |
| P1-6 | The contract format is language-neutral and versioned (`schema_version`). **The documented, versioned error-code list is part of the API contract and is finalised in this phase. A "stable error code" is an entry in that list; a code is not renamed or reused within a contract version, and dead-letter reasons use these codes. This is the only definition of the term** | supported | Schema, registry, docs/CONTRACT.md and its tests | F11: the code list's stated source (the plan) is not in the repository |
| P1-7 | Typed settings validate on startup; **content capture defaults to off** | supported | Unchanged: tests/unit/test_settings.py | Owner's closeout |
| P1-8 | Structured logging carries correlation IDs and redacts secrets | supported | Unchanged since the logging commit: its tests and kill proofs above | The limits under the known gaps |
| P1-9 | Secrets are not committed or printed by tests | supported | gitleaks, history and working tree: 0 findings; scan jobs green | CI commit count unread |
| P1-10 | Python version, package manager and lockfile are chosen and pinned | supported | Unchanged: no dependency or lockfile change | Owner's closeout |
| P1-11 | Health/readiness conventions are documented in an engineering guide (`CONTRIBUTING.md` or equivalent). **Readiness has three states: *ready* (every dependency works); *degraded* (the service still performs its accept function, but a dependency that the accept path does not need is down, for example PostgreSQL for the ingestion API, ADR-0009 item 4); *not ready* (the service cannot perform its accept function, for example Redis unavailable). The HTTP status mapping of the three states is `TBD (Phase 1)`. This is the only definition of "degraded"** | open | CONTRIBUTING.md, "Health and readiness" | Owner's review |
| P1-12 | Migration discipline and local environment conventions are documented | open | CONTRIBUTING.md, "Database migrations" and "Local environment" | Owner's review |

### Known gaps after this step

Gaps 1 to 5, 7 and 8 above stand. Gap 6 is replaced by:

6. A `source_id` can still carry 256 short strings. Characters outside the listed ones that can look empty are accepted, for example variation selectors, U+034F, U+115F and U+3164.
9. Tag characters are refused only by the validator and the typed views; a consumer of the schema alone accepts them.
10. The statement that ECMA-262 without the `u` flag cannot load an astral range rests on the specification; no such engine was run.
11. Strings other than `source_id` (for example `model_id`) accept all of these characters.

## Added 2026-12-20: test expectations changed by the follow-up contract commit (`80b104f`)

This completes the list above, which was written before that commit. All are in tests/contract/test_event_contract.py. No assertion was added to or changed in test_contract_docs.py beyond one new test.

### 5. Which code points are refused

Old, in `_excluded`: `return chr(code_point).isspace() or code_point < 32 or code_point == 127`.
New: a code point is excluded if it is in `EXCLUDED_RANGES` (the owner's list, written out in the test) or `isspace()`.

- **Effect on `test_every_excluded_code_point_is_refused_by_both`:** it covers every code point it covered before, and more.
- **Effect on `test_every_other_code_point_is_accepted_by_both`:** **expectations are reversed** for the newly listed code points (C1 controls, invisible format characters, tag characters). They were asserted accepted and are now asserted refused.
- **Why:** owner decision A7. **Why at least as strong:** every code point is still asserted to be either accepted or refused by both the validator and the view.

### 6. Expected keyword

Old: `assert [issue.keyword for issue in result.errors] == ["pattern"], hex(code_point)`.
New: the same comparison against `[keyword]`, where `keyword` is None for U+E0000 to U+E007F and `"pattern"` for every other excluded code point.

- **Why:** the tag rule is boundary-only and has no schema keyword. **Why at least as strong:** every code point excluded before is still required to report `pattern`, and the comparison is still exact.

### 7. Schema hash, second change

Old: `3cf3bc03116e265aa8694011123d96e5a786adab949ad79733ea6bb76ef61e19`. New: `f65822faf2dbb4abb9adf7c9895dcdf057701ca35851090c7e9b06c1bef5727a`. The docstring records both earlier digests. The comparison is still exact equality of the whole file.

## Added 2026-12-20: F11 and the last documentation items

This updates the F11 entries above, which are kept as written. **No gate is closed.**

- **F11: CLOSED BY OWNER ATTESTATION**, not fixed (ADR-0017, seventh addendum). The plan's text could not be recovered. This is weaker than a committed plan.
- In the gate matrix, P1-6 noted that the code list's stated source is not in the repository. That is still true; the list now rests on the owner's attestation.
- A Phase 2 TBD row was added for one character policy across identifier-like fields, and docs/CONTRACT.md states the current limits.
- **CI test counts remain unread:** no job log was supplied.
- The last run before this step, at `ef76c60`, was 50653466510: success.
- Documents only: no code, schema, test, fixture, workflow or dependency changed.

## Added 2026-12-21: deviation from PHASE_GATES section 1.1 (self-audit finding N7)

The Phase 1 step files, this one included, record dates in machine local time (+05:30), not UTC, and mostly summarise results instead of saving each command's output and exit code to a file. They are not rewritten. The Phase 1 completion report records evidence in the section 1.1 form, captured fresh.

## Added 2026-12-21: byte-order-mark tests, and a correction

Decisions: ADR-0017, ninth addendum. Kind: `fixture`. **No gate is closed.**

The eighth addendum's "redundant" finding covers only the `utf-8-sig` argument of the settings source. The `utf-8-sig` read in `_unparsed_names` was untested behaviour. Tests are added to `tests/unit/test_settings.py` (12 cases; 914 tests before, 926 after). No existing assertion and no production code changed.

Kill proof, run in a throwaway copy of the staged tree:

```text
python-dotenv parser lines that mention the byte order mark:
self.string = stream.read().removeprefix("\ufeff")

real code
   new tests: exit 0 | 12 passed, 111 deselected
   all tests: exit 0 | 926 passed

rule 1, settings source: env_file_encoding="utf-8"
   new tests: exit 0 | 12 passed, 111 deselected
   all tests: exit 0 | 926 passed

rule 2, _unparsed_names: read_text(encoding="utf-8")
   new tests: exit 1 | 4 failed, 8 passed, 111 deselected
      FAILED tests/unit/test_settings.py::test_a_malformed_first_line_stops_startup[DRIFTWATCH_LOG_LEVEL="{}-mark] - Failed: DID NOT RAISE ConfigurationError
      FAILED tests/unit/test_settings.py::test_a_malformed_first_line_stops_startup[DRIFTWATCH_LOG_LEVEL='{}-mark] - Failed: DID NOT RAISE ConfigurationError
      FAILED tests/unit/test_settings.py::test_a_malformed_first_line_stops_startup[DRIFTWATCH_LOG_LEVEL {}-mark] - Failed: DID NOT RAISE ConfigurationError
      FAILED tests/unit/test_settings.py::test_a_malformed_first_line_stops_startup[export DRIFTWATCH_LOG_LEVEL {}-mark] - Failed: DID NOT RAISE ConfigurationError
   all tests: exit 1 | 4 failed, 922 passed
      FAILED tests/unit/test_settings.py::test_a_malformed_first_line_stops_startup[DRIFTWATCH_LOG_LEVEL="{}-mark] - Failed: DID NOT RAISE ConfigurationError
      FAILED tests/unit/test_settings.py::test_a_malformed_first_line_stops_startup[DRIFTWATCH_LOG_LEVEL='{}-mark] - Failed: DID NOT RAISE ConfigurationError
      FAILED tests/unit/test_settings.py::test_a_malformed_first_line_stops_startup[DRIFTWATCH_LOG_LEVEL {}-mark] - Failed: DID NOT RAISE ConfigurationError
      FAILED tests/unit/test_settings.py::test_a_malformed_first_line_stops_startup[export DRIFTWATCH_LOG_LEVEL {}-mark] - Failed: DID NOT RAISE ConfigurationError

real code restored
   new tests: exit 0 | 12 passed, 111 deselected
   all tests: exit 0 | 926 passed
```
