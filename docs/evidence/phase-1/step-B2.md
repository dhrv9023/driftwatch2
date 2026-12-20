# Phase 1, step B2: event contract, error codes, validator, tests

- **Date:** 2026-12-20 (machine local date, +05:30)
- **Machine:** `home` (fingerprint: [environment.md](environment.md))
- **Branch:** `phase-1/foundation`

## Contract inventory

Written before any schema exists (gate protocol rule 5).

Sources: **O** = owner decision 2026-12-20; **P** = approved Phase 1 plan, contract outline; **R** = docs/ROADMAP.md section 3.1; **G1**, **G5** = ADR-0017; **I** = my reading where the sources leave a detail open, listed again under "Readings to confirm".

### Event envelope, version 1.0

| Field | Type and rule | Required | Nullable | Source |
|---|---|---|---|---|
| `event_id` | UUID, lowercase | yes | no | P, O |
| `schema_version` | string, `1.0` | yes | no | P |
| `event_type` | `request`, `retrieval`, `model_invocation`, `tool_call`, `evaluation` | yes | no | R, P |
| `occurred_at` | `YYYY-MM-DDThh:mm:ss`, up to 6 fraction digits, `Z` or `+00:00`; real calendar date; second 60 rejected | yes | no | P, O |
| `project_id`, `request_id` | `^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$` | yes | no | O |
| `environment` | `development`, `test`, `production` | yes | no | R, P |
| `operation` | `^[a-z][a-z0-9_.]{0,63}$` | yes | no | O |
| `status` | `success`, `error`, `timeout`, `cancelled` | yes | no | R, P |
| `error_type` | `timeout`, `unavailable`, `model_not_installed`, `invalid_request`, `internal`, `other` | conditional | no | O |
| `trace_id` | 32 lowercase hex, not all zeros | no | no | P, O |
| `span_id` | 16 lowercase hex, not all zeros | no | no | P, O |
| `parent_span_id` | 16 lowercase hex, not all zeros | no | yes | P, O |
| `provider_name`, `model_id`, `model_version` | 1 to 128 characters | no | yes | P, O |
| `prompt_id`, `prompt_version`, `retrieval_config_version` | 1 to 128 characters | no | yes | P, O |
| `duration_ms` | number, 0 or more | no | yes | P, R |
| `input_tokens`, `output_tokens`, `total_tokens` | integer, 0 or more | no | yes | P, R |
| `attributes` | map, see below | no | no | G1, P |
| `content` | object, see below | no | no | P, O |

`received_at` is assigned by the server and is an unknown field in a payload (P). No field can enable capture (G5).

### Attributes (G1, O)

At most 32 entries. Keys match `^[a-z][a-z0-9_.]{0,63}$`. Values are a string of at most 256 characters, a number or a boolean. Null, objects and arrays are rejected. A boolean is never treated as a number and a number is never treated as a boolean.

### Content (O)

| Field | Type | Required | Nullable | Is content |
|---|---|---|---|---|
| `input_text`, `output_text` | string, no size limit | no | yes | yes |
| `retrieved_passages`, `documents` | list of `{source_id, text}` | no | yes | yes |
| `citations` | list of `{source_id}` | no | no | no |

Inside an item `source_id` and `text` are required and not nullable. `source_id` is 1 to 128 characters (I).

*Added 2026-12-20, after the audit (ADR-0017, A6 and A7); the table above is as first written.* `citations` holds at most 256 entries. `source_id` refuses the characters listed in docs/CONTRACT.md under "Identifier limits". One of these rules is boundary-only: tag characters (U+E0000 to U+E007F) are refused by the validator and the typed views, not by the schema.

### Conditional rules

| Rule | Source |
|---|---|
| `error_type` required for `error` and `timeout`, forbidden for `success`, optional for `cancelled` | P, O |
| `span_id` requires `trace_id`; a non-null `parent_span_id` requires `span_id` | P |

### Reference views (O)

| View | Fields (same rules as the envelope) |
|---|---|
| Project | `project_id` |
| Model reference | `provider_name`, `model_id` (tag), `model_version` (digest) |
| Prompt reference | `prompt_id`, `prompt_version` |

### Failure to code (O)

| Failure | Code |
|---|---|
| Not valid JSON, invalid UTF-8, leading BOM, duplicate keys, nesting too deep | `malformed_json` |
| Version not accepted | `unsupported_schema_version` |
| Body not an object; wrong JSON type; attribute value null, object or array | `invalid_type` |
| Required field missing | `missing_field` |
| Broken pattern, enum, range, length or date; NaN, Infinity or overflow; lone surrogate; attribute key of 64 characters or fewer that breaks the pattern | `invalid_value` |
| Unknown field | `unknown_field` |
| Conditional rule broken | `conditional_field_violation` |
| More than 32 attributes, key over 64 characters, string over 256 characters | `attributes_limit_exceeded` |
| Content present for a project not in the allowlist | `content_capture_disabled` |

### Boundary-only rules (own tests, not parity tests)

Duplicate keys; invalid UTF-8 and BOM; nesting depth; NaN, Infinity and overflowing numbers; lone surrogates; the supported-version set; the capture allowlist. The Pydantic views are intended only for payloads that have already passed the validator.

String length is counted in Unicode code points.

### Differences between sources, and how they were handled

| Point | Handling |
|---|---|
| Owner's conditional rule names `error`/`ok`/`cancelled`; the plan's set is `success`/`error`/`timeout`/`cancelled` | Plan's set, same pattern, as instructed; `timeout` requires `error_type`, as in the plan |
| Owner's list of nullable fields omits `duration_ms` and the token counts; the plan and roadmap mark them nullable | Nullable: the owner's rule accepts "fields the plan or this message marks nullable" |
| Roadmap section 3.1 lists citations as content; the PRD does not classify them | Owner decision followed; recorded in the ADR-0017 addendum A3 |
| Plan rejected any `content` key when capture is off | Replaced by the owner's per-field rule |
| Stub provider `model_id` is `stub`: the plan does not mention it | Recorded as an owner decision; the schema has no special case |

### Readings to confirm

1. `source_id` uses the 1 to 128 character rule of the retrieval fields. Without a bound, an identifier in `citations` could carry unlimited text while capture is off.
2. A model or prompt reference view keeps the envelope's optional and nullable status; no extra required field was added.

## Implementation

- **Commits:** contract decisions `9aae53a`; the implementation is the commit that contains this section.
- **Kind:** `fixture`. Format, lint, type, schema and build results are static checks (ADR-0017 G8).
- **Error-code list:** `contracts/errors/v1.json` holds the 17 codes of the approved G2 list and no other. This is the list that P1-6 requires to be finalised in this phase.

### Design decisions

| Decision | Reason | Rejected alternative |
|---|---|---|
| The JSON Schema is written by hand and is the source of truth | Other languages can use it; a library upgrade cannot change it | Generate it from Pydantic |
| The validator returns a code, a pointer and a keyword, never a message | `jsonschema` messages quote the input | Return or log the library message |
| A pointer stops at the parent of an unknown name or an attribute key | Key names can carry private data | Report the full path |
| Views read patterns and limits from the schema's `$defs`; one fixture set runs through both | The two cannot drift apart unnoticed | Repeat the limits in Python |
| `pattern` is matched with ECMA-262 end-of-string rules | Python's `$` also accepts a trailing newline | Library default |
| Only `date-time` is asserted, with the standard library | Rejects 2026-02-30 without a new dependency | `jsonschema[format]` extras |
| `$id` is a URN and every `$ref` is local | Nothing suggests that the schema can be fetched | An `https` identifier on a domain the project does not own |

### Failed runs during development

1. `mypy` reported 2 errors, both because `types-jsonschema` leaves `extend` untyped. Fixed with a type annotation and one narrow `type: ignore[no-untyped-call]`.
2. The first full `poe check` reported **3 failed, 206 passed**. Each cause was an error in the new test, not in the contract code:

| Failed test | Cause | Correction |
|---|---|---|
| Fixture "second 60" | The value breaks `pattern` and `format`; the fixture listed only `pattern` | The fixture expects both |
| Deeply nested object | It nested under an unknown field, which is never searched, so `unknown_field` is correct | Both cases are tested: a known field gives `malformed_json`, an unknown one `unknown_field` |
| Canary test | Some payloads were valid events, for example a short canary as `model_id` | Every payload is now invalid; the canary assertion is unchanged |

## Toward the gates

This step **closes no gate**. Rows quoted from docs/PHASE_GATES.md:

> P1-5: Invalid event payloads are rejected by schema tests (missing required field, wrong type, unknown schema version, oversized attributes, content fields without capture setting)

> P1-6: The contract format is language-neutral and versioned (`schema_version`). **The documented, versioned error-code list is part of the API contract and is finalised in this phase. A "stable error code" is an entry in that list; a code is not renamed or reused within a contract version, and dead-letter reasons use these codes. This is the only definition of the term**

| Gate | Shown here | Still open |
|---|---|---|
| P1-5 | Each of the five listed cases has fixtures that are rejected with the expected code | CI and Linux |
| P1-6 | JSON Schema 2020-12 file, versioned; error list v1 with tests for uniqueness, completeness and the approved values; a hash test on the 1.0 schema | CI and Linux; reader documentation of the list. Use of the codes as dead-letter reasons is Phase 2 |
| P1-2 | Lint, types and build pass; the wheel lists both contract files | Clean wheel install (B5); CI |
| P1-3 | Unit: 1 passed. Contract: 209 passed. 0 failed, 0 skipped | Unit tests of later steps; CI |

## NOT RUN

CI and anything on Linux; fresh clone; clean install of the wheel; secret scan (gitleaks is not installed); integration tests (none exist); the PATH removal command in environment.md.

## Known gaps

1. **Nesting limit.** There is no fixed depth limit; "nesting too deep" means that the Python interpreter refused it. On this machine 5,000 levels were parsed and 200,000 were refused. The threshold may differ on another platform. A request size limit arrives in Phase 2.
2. **Line endings.** The JSON files are LF in Git, but a Windows checkout with `core.autocrlf=true` gives CRLF, also in a wheel built there. Parsing is unaffected and the hash test ignores it. Proposal: `*.json text eol=lf` in `.gitattributes`, which is outside this step's file list.
3. **`attributes`** is a map, so it constrains its values instead of setting `additionalProperties` to false. Every other object in the schema is closed.
4. **Other validators.** A plain JSON Schema validator does not check impossible dates unless it asserts `format`, and cannot check the boundary-only rules.

## Recorded run

`poe check` before any change in this step: 1 passed, exit code 0. The output below was recorded after the implementation was staged and before it was committed. The throwaway copy was made from the staged tree (`git write-tree`) instead of `git archive HEAD`, because `HEAD` did not contain the implementation yet. In the second deliberate failure the exit code is that of `tail`, not of pytest.

### Revision and staged implementation

```text
$ git rev-parse HEAD
9aae53a8985e2e058d9bb80d107e4863775bee06
[exit code 0]
```

```text
$ git diff --cached --stat
 .../src/driftwatch_core/contracts/errors/v1.json   |  158 ++
 .../contracts/events/1.0/event.schema.json         |  182 +++
 packages/core/src/driftwatch_core/errors.py        |   66 +
 packages/core/src/driftwatch_core/events.py        |  178 +++
 packages/core/src/driftwatch_core/validation.py    |  295 ++++
 tests/contract/fixtures/base_event.json            |   11 +
 tests/contract/fixtures/boundary.json              |  309 ++++
 tests/contract/fixtures/invalid.json               | 1650 ++++++++++++++++++++
 tests/contract/fixtures/valid.json                 |  246 +++
 tests/contract/test_error_registry.py              |   66 +
 tests/contract/test_event_contract.py              |  315 ++++
 11 files changed, 3476 insertions(+)
[exit code 0]
```

### poe check

```text
$ uv run --locked poe check
Poe => ruff format --check .
7 files already formatted
Poe => ruff check .
All checks passed!
Poe => mypy
Success: no issues found in 7 source files
Poe => pytest
============================= test session starts =============================
platform win32 -- Python 3.14.11, pytest-9.2.0, pluggy-1.7.0
rootdir: E:\driftwatch\driftwatch2
configfile: pyproject.toml
testpaths: tests
collected 210 items

tests\contract\test_error_registry.py ............                       [  5%]
tests\contract\test_event_contract.py .................................. [ 21%]
........................................................................ [ 56%]
........................................................................ [ 90%]
...................                                                      [ 99%]
tests\unit\test_smoke.py .                                               [100%]

============================= 210 passed in 0.67s =============================
[exit code 0]
```

### Contract and unit tests separately

```text
$ uv run --locked pytest tests/contract -q
........................................................................ [ 34%]
........................................................................ [ 68%]
.................................................................        [100%]
209 passed in 0.71s
[exit code 0]
```

```text
$ uv run --locked pytest tests/unit -q
.                                                                        [100%]
1 passed in 0.03s
[exit code 0]
```

### Fixtures that produce each code

```text
$ uv run --locked python '%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/coverage.py' tests/contract/fixtures
malformed_json [active]: 8 fixture(s): empty body; truncated body; duplicate key; and 5 more
unsupported_schema_version [active]: 2 fixture(s): unsupported version; unsupported version hides other errors
missing_field [active]: 11 fixture(s): missing event_id; missing schema_version; missing event_type; and 8 more
invalid_type [active]: 50 fixture(s): wrong type event_id; null event_id; wrong type schema_version; and 47 more
invalid_value [active]: 55 fixture(s): several errors are all returned; empty provider_name; provider_name of 129 characters; and 52 more
unknown_field [active]: 6 fixture(s): several errors are all returned; unknown field; received_at is server-assigned; and 3 more
conditional_field_violation [active]: 5 fixture(s): error without error_type; timeout without error_type; success with error_type; and 2 more
attributes_limit_exceeded [active]: 4 fixture(s): 33 attributes; attribute key of 65 characters; attribute string of 257 characters; and 1 more
content_capture_disabled [active]: 4 fixture(s): input_text without capture; output_text without capture; retrieved_passages without capture; and 1 more
payload_too_large [reserved]: 0 fixture(s)
batch_too_large [reserved]: 0 fixture(s)
rate_limited [reserved]: 0 fixture(s)
unauthorized [reserved]: 0 fixture(s)
queue_unavailable [reserved]: 0 fixture(s)
backpressure [reserved]: 0 fixture(s)
persistence_constraint_violation [reserved]: 0 fixture(s)
retries_exhausted [reserved]: 0 fixture(s)
[exit code 0]
```

### Build and wheel listing

```text
$ uv build --all-packages
[driftwatch-core] Building source distribution...
[driftwatch-core] Building wheel from source distribution...
Successfully built dist\driftwatch_core-0.1.0.tar.gz
Successfully built dist\driftwatch_core-0.1.0-py3-none-any.whl
[exit code 0]
```

```text
$ uv run --locked python -m zipfile -l dist/driftwatch_core-*.whl
File Name                                             Modified             Size
driftwatch_core/                               1980-01-01 00:00:00            0
driftwatch_core/__init__.py                    1980-01-01 00:00:00          144
driftwatch_core/contracts/                     1980-01-01 00:00:00            0
driftwatch_core/contracts/errors/              1980-01-01 00:00:00            0
driftwatch_core/contracts/errors/v1.json       1980-01-01 00:00:00         4430
driftwatch_core/contracts/events/              1980-01-01 00:00:00            0
driftwatch_core/contracts/events/1.0/          1980-01-01 00:00:00            0
driftwatch_core/contracts/events/1.0/event.schema.json 1980-01-01 00:00:00         6446
driftwatch_core/errors.py                      1980-01-01 00:00:00         2545
driftwatch_core/events.py                      1980-01-01 00:00:00         6175
driftwatch_core/py.typed                       1980-01-01 00:00:00            0
driftwatch_core/validation.py                  1980-01-01 00:00:00        11127
driftwatch_core-0.1.0.dist-info/               1980-01-01 00:00:00            0
driftwatch_core-0.1.0.dist-info/WHEEL          1980-01-01 00:00:00           81
driftwatch_core-0.1.0.dist-info/METADATA       1980-01-01 00:00:00          295
driftwatch_core-0.1.0.dist-info/RECORD         1980-01-01 00:00:00          849
[exit code 0]
```

### Deliberate failures (throwaway copy of the staged tree)

```text
$ rm -rf '%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b2-copy' && mkdir -p '%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b2-copy' && git archive e155c1e0192303f2940272e4e9bbd15423d5609c | tar -x -C '%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b2-copy'
[exit code 0]
```

```text
$ uv run --locked pytest -q
Using CPython 3.14.11
Creating virtual environment at: .venv
   Building driftwatch-core @ file:///%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b2-copy/packages/core
      Built driftwatch-core @ file:///%USERPROFILE%/AppData/Local/Temp/claude/s/634636118218/scratchpad/b2-copy/packages/core
Installed 29 packages in 729ms
........................................................................ [ 34%]
........................................................................ [ 68%]
..................................................................       [100%]
210 passed in 1.83s
[exit code 0]
```

```text
$ sed -i 's/"maxProperties": 32/"maxProperties": 33/' packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json && grep -n maxProperties packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json
120:      "maxProperties": 33,
[exit code 0]
```

```text
$ uv run --locked pytest -q --tb=no
........................................................................ [ 34%]
................................................................F....... [ 68%]
.................................................F................       [100%]
=========================== short test summary info ===========================
FAILED tests/contract/test_event_contract.py::test_schema_and_typed_view_agree[33 attributes]
FAILED tests/contract/test_event_contract.py::test_released_schema_is_unchanged
2 failed, 208 passed in 0.67s
[exit code 1]
```

```text
$ sed -i 's/"maxProperties": 33/"maxProperties": 32/' packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json && grep -n maxProperties packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json
120:      "maxProperties": 32,
[exit code 0]
```

```text
$ sed -i 's/"operation": "chat.answer"/"operation": "Chat.answer"/' tests/contract/fixtures/base_event.json && grep -n operation tests/contract/fixtures/base_event.json
9:  "operation": "Chat.answer",
[exit code 0]
```

```text
$ uv run --locked pytest -q --tb=no | tail -n 3
FAILED tests/contract/test_event_contract.py::test_capture_is_checked_only_after_the_structure
FAILED tests/contract/test_event_contract.py::test_event_exposes_its_references
154 failed, 56 passed in 0.83s
[exit code 0]
```

### Real tree unchanged and passing

```text
$ git diff --stat -- packages tests
[exit code 0]
```

```text
$ test "$(git write-tree)" = e155c1e0192303f2940272e4e9bbd15423d5609c && echo 'staged tree unchanged'
staged tree unchanged
[exit code 0]
```

```text
$ uv run --locked pytest -q
........................................................................ [ 34%]
........................................................................ [ 68%]
..................................................................       [100%]
210 passed in 0.92s
[exit code 0]
```
