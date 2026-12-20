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
