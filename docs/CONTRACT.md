# Event contract

This page describes the telemetry event that DriftWatch accepts and the error codes it returns. Four files define the contract, and all ship in the `driftwatch-core` wheel:

- [events/1.0](../packages/core/src/driftwatch_core/contracts/events/1.0/event.schema.json) and [events/1.1](../packages/core/src/driftwatch_core/contracts/events/1.1/event.schema.json): the event, as JSON Schema 2020-12. They are the source of truth.
- [errors/v2.json](../packages/core/src/driftwatch_core/contracts/errors/v2.json): the error codes in use. [errors/v1.json](../packages/core/src/driftwatch_core/contracts/errors/v1.json) is the released first version.

**Released:** event 1.0 and error registry v1. **Not released until the tag of Phase 5:** event 1.1 and error registry v2 ([ADR-0021](ADR/0021-phase-5-decisions.md) D1 to D6). **What exists today:** the contract, a Python validator, and the ingestion API that answers with the codes and statuses below ([api.md](phase-2/api.md)).

The tables under "Fields" and "Error codes" are checked against these files by `tests/contract/test_contract_docs.py`. Keep their column order.

## Versioning

- A released schema file is never edited. A change creates a new version.
- **Minor version:** an added optional field, or an added enumeration value.
- **Major version:** a removed or renamed field, a removed enumeration value, or a tighter rule.
- The server accepts a fixed set of versions, currently `1.0` and `1.1`, and rejects all others. An event without a version is checked against 1.0.
- 1.1 adds optional fields and nothing else, so every valid 1.0 event is a valid 1.1 event once its version is changed. A program that reads 1.0 only refuses a 1.1 event. The Python SDK therefore writes `1.1` only when an event uses one of the added fields.
- The released files are pinned by their SHA-256 in `tests/contract/test_contract_1_1.py`.
- Unknown fields are rejected. A server must therefore be upgraded before the programs that send events.
- An error code is never renamed or given a new meaning within a contract version.

## Example

The smallest valid event:

```json
{
  "event_id": "3f2b8c1e-5d4a-4b6f-9e7d-0a1b2c3d4e5f",
  "schema_version": "1.0",
  "event_type": "request",
  "occurred_at": "2026-12-20T10:15:30Z",
  "project_id": "sample-rag",
  "request_id": "req-0001",
  "environment": "test",
  "operation": "chat.answer",
  "status": "success"
}
```

## Fields

"Required" means that the field must be present. "Nullable" means that `null` is accepted. For optional measurements `null` means unknown, never zero. Lengths count Unicode characters.

| Field | Type | Required | Nullable | Rule |
|---|---|---|---|---|
| `event_id` | string | yes | no | UUID in lowercase |
| `schema_version` | string | yes | no | `1.0` |
| `event_type` | string | yes | no | One of `request`, `retrieval`, `model_invocation`, `tool_call`, `evaluation` |
| `occurred_at` | string | yes | no | UTC time such as `2026-12-20T10:15:30.123456Z`: ends in `Z` or `+00:00`, at most 6 fraction digits, a real date, no second 60 |
| `project_id` | string | yes | no | `^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$` |
| `request_id` | string | yes | no | `^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$` |
| `environment` | string | yes | no | One of `development`, `test`, `production` |
| `operation` | string | yes | no | `^[a-z][a-z0-9_.]{0,63}$` |
| `status` | string | yes | no | One of `success`, `error`, `timeout`, `cancelled` |
| `error_type` | string | conditional | no | One of `timeout`, `unavailable`, `model_not_installed`, `invalid_request`, `internal`, `other`. See "Conditional rules" |
| `trace_id` | string | conditional | no | 32 lowercase hexadecimal digits, not all zeros |
| `span_id` | string | conditional | no | 16 lowercase hexadecimal digits, not all zeros |
| `parent_span_id` | string | no | yes | 16 lowercase hexadecimal digits, not all zeros |
| `provider_name` | string | no | yes | 1 to 128 characters |
| `model_id` | string | no | yes | 1 to 128 characters; the model tag |
| `model_version` | string | no | yes | 1 to 128 characters; the model digest |
| `prompt_id` | string | no | yes | 1 to 128 characters |
| `prompt_version` | string | no | yes | 1 to 128 characters |
| `retrieval_config_version` | string | no | yes | 1 to 128 characters |
| `duration_ms` | number | no | yes | 0 or more |
| `input_tokens` | integer | no | yes | 0 or more |
| `output_tokens` | integer | no | yes | 0 or more |
| `total_tokens` | integer | no | yes | 0 or more |
| `attributes` | object | no | no | At most 32 entries. See "Attributes" |
| `content` | object | no | no | See "Content capture" |
| `content.input_text` | string | no | yes | Content |
| `content.output_text` | string | no | yes | Content |
| `content.retrieved_passages` | array | no | yes | Content; a list of passages |
| `content.retrieved_passages[].source_id` | string | yes | no | 1 to 128 characters; no whitespace or control characters, and no invisible format or tag characters |
| `content.retrieved_passages[].text` | string | yes | no | No size limit in the schema |
| `content.documents` | array | no | yes | Content; a list of passages |
| `content.documents[].source_id` | string | yes | no | 1 to 128 characters; no whitespace or control characters, and no invisible format or tag characters |
| `content.documents[].text` | string | yes | no | No size limit in the schema |
| `content.citations` | array | no | no | At most 256 entries. Not content: identifiers only |
| `content.citations[].source_id` | string | yes | no | 1 to 128 characters; no whitespace or control characters, and no invisible format or tag characters |

The server sets `received_at`. An event that contains it is rejected, like any other unknown field.

### Conditional rules

- `error_type` is required when `status` is `error` or `timeout`, forbidden when it is `success`, and optional when it is `cancelled`.
- `span_id` requires `trace_id`.
- A `parent_span_id` that is not null requires `span_id`.

### Identifier limits

Citations are accepted while content capture is off, so their size is bounded:

- `content.citations` holds at most 256 entries.
- A `source_id`, wherever it appears, has 1 to 128 characters, counted in code points, and contains none of these:
  - whitespace, control characters and DEL: U+0000 to U+0020 and U+007F to U+009F;
  - other space, line and paragraph separators: U+00A0, U+1680, U+2000 to U+200A, U+2028, U+2029, U+202F, U+205F, U+3000;
  - invisible format and bidirectional characters: U+00AD, U+180E, U+200B to U+200F, U+202A to U+202E, U+2060 to U+2064, U+2066 to U+206F, U+FEFF;
  - tag characters: U+E0000 to U+E007F.

Accented and non-Latin letters are accepted. The list does not cover every character that can look empty: variation selectors, U+034F and U+3164, for example, are accepted.

The tag-character rule is **boundary-only**: the Python validator and the typed views enforce it, and the schema's pattern does not, because no pattern for characters above U+FFFF is read alike by all regular-expression dialects. Its error has a null `keyword`. A program that uses the schema alone therefore accepts tag characters in a `source_id`.

The character rules above apply to `source_id` only. `provider_name`, `model_id`, `model_version`, `prompt_id`, `prompt_version` and `retrieval_config_version` accept characters that `source_id` refuses.

This is a ceiling. It bounds what identifiers can carry and does not eliminate it: a producer can still put up to 256 short strings without spaces into one event. A later phase may set lower runtime limits. Version 1.0 was changed in place to add these rules, because it had not been released (ADR-0017, fifth and sixth addenda).

### Attributes

`attributes` is a flat map for non-sensitive metadata.

- At most 32 entries.
- A key matches `^[a-z][a-z0-9_.]{0,63}$`, so it has at most 64 characters.
- A value is a string of at most 256 characters, a number or a boolean. Null, objects and arrays are rejected.

These are hard ceilings. A server may apply lower limits.

Attributes are not content: they are accepted for every project. The API replaces known shapes of credentials and addresses in their string values before it stores them ([redaction.md](phase-4/redaction.md)), so a value can come back changed. That is a second line; the rule is to send none.

### Content capture

Prompts, responses, passages and documents are rejected by default. They are accepted only when the event's `project_id` is in the server's capture allowlist, which is empty by default. Nothing in an event can change the allowlist.

For a project that is not in the allowlist, each content field that is present and not null is rejected with `content_capture_disabled`, even when it is empty. `citations` carry identifiers only and are always accepted.

## Fields added in 1.1

All are optional. An event of version 1.0 that has one of them is rejected with `unknown_field`.

| Field | Type | Required | Nullable | Rule |
|---|---|---|---|---|
| `estimated_input_tokens` | integer | no | yes | 0 or more. Not allowed beside an `input_tokens` that is not null |
| `estimated_output_tokens` | integer | no | yes | 0 or more. Not allowed beside an `output_tokens` that is not null |
| `estimated_total_tokens` | integer | no | yes | 0 or more. Not allowed beside a `total_tokens` that is not null |
| `billed_cost_amount` | string | conditional | no | Needs `billed_cost_currency`. Decimal text: `^(0\|[1-9][0-9]{0,11})(\.[0-9]{1,12})?$` |
| `billed_cost_currency` | string | conditional | no | Needs `billed_cost_amount`. `^[A-Z]{3}$`, as in ISO 4217; the code is not looked up |

- `input_tokens`, `output_tokens` and `total_tokens` keep their meaning: the runtime reported them. A count that the producer worked out itself belongs in the `estimated_` field.
- The billed cost is what the provider charged for this call. It is text, because a JSON number may be read as an inexact float. Amounts of different currencies are never added.

## Error codes

`api` codes can be returned to a client. `dead_letter` codes are internal reasons for an event that could not be stored, so they have no HTTP status. Codes marked `active` are produced today. A code marked `reserved` would belong to a later phase; there is none now.

| Code | HTTP status | Retryable | Surface | Status | First phase | Meaning |
|---|---|---|---|---|---|---|
| `malformed_json` | 400 | no | api | active | 1 | The body is not valid JSON. Invalid UTF-8, a byte order mark, duplicate keys and excessive nesting are included |
| `unsupported_schema_version` | 422 | no | api | active | 1 | The `schema_version` is not one the server accepts |
| `missing_field` | 422 | no | api | active | 1 | A required field is missing |
| `invalid_type` | 422 | no | api | active | 1 | A value has the wrong JSON type |
| `invalid_value` | 422 | no | api | active | 1 | A value has the right type but breaks a pattern, enumeration, range, length, date or encoding rule |
| `unknown_field` | 422 | no | api | active | 1 | An object contains a field the contract does not define |
| `conditional_field_violation` | 422 | no | api | active | 1 | A field is missing or present in conflict with another field |
| `attributes_limit_exceeded` | 422 | no | api | active | 1 | Too many attributes, or an attribute key or string value that is too long |
| `content_capture_disabled` | 422 | no | api | active | 1 | Content was sent for a project without content capture enabled on the server |
| `payload_too_large` | 413 | no | api | active | 2 | The request body exceeds the size limit |
| `batch_too_large` | 413 | no | api | active | 2 | The batch contains too many events |
| `rate_limited` | 429 | yes | api | active | 2 | The rate limit was exceeded |
| `unauthorized` | 401 | no | api | active | 2 | The project token is missing or not valid |
| `queue_unavailable` | 503 | yes | api | active | 2 | The event queue cannot be reached. The event was not accepted |
| `backpressure` | 503 | yes | api | active | 2 | The event queue is at its size guard. The event was not accepted |
| `persistence_constraint_violation` | none (dead-letter) | no | dead_letter | active | 2 | The event broke a database constraint other than the unique `event_id` |
| `retries_exhausted` | none (dead-letter) | no | dead_letter | active | 2 | The event used its retry budget without being persisted |
| `not_found` | 404 | no | api | active | 4 | The project has no such resource. The answer is the same when it belongs to another project |
| `database_unavailable` | 503 | yes | api | active | 4 | The database cannot be reached, so the query has no answer |
| `query_timeout` | 503 | yes | api | active | 4 | The query ran longer than the server allows |
| `query_busy` | 503 | yes | api | active | 4 | Too many queries are running, and none ended in time |

### Which failure gives which code

| Failure | Code |
|---|---|
| Not valid JSON, invalid UTF-8, a leading byte order mark, duplicate keys, nesting too deep | `malformed_json` |
| A version that is not accepted | `unsupported_schema_version` |
| A body that is not an object; a wrong JSON type; an attribute value that is null, an object or an array | `invalid_type` |
| A required field is missing | `missing_field` |
| A broken pattern, enumeration, range, length or date; more than 256 citations; a character that a `source_id` may not contain (see "Identifier limits"); NaN, Infinity or an overflowing number, including an integer of any length; text that cannot be encoded as UTF-8; an attribute key of 64 characters or fewer that breaks the pattern | `invalid_value` |
| An unknown field | `unknown_field` |
| A broken conditional rule, including an estimate beside a measured count and half a billed cost | `conditional_field_violation` |
| More than 32 attributes, a key over 64 characters, a string value over 256 characters | `attributes_limit_exceeded` |
| Content for a project that is not in the allowlist | `content_capture_disabled` |
| A request body, or one event of a batch, over its size limit | `payload_too_large` |
| More events in a batch than allowed | `batch_too_large` |
| More events or queries in one second than allowed | `rate_limited` |
| No valid project token, or an event for another project | `unauthorized` |
| Redis cannot be reached | `queue_unavailable` |
| The stream or the memory of Redis is at its limit | `backpressure` |
| PostgreSQL refuses the row for good (dead letter) | `persistence_constraint_violation` |
| The worker has used every attempt (dead letter) | `retries_exhausted` |
| A query for a request that this project does not have | `not_found` |
| A query while PostgreSQL cannot be reached | `database_unavailable` |
| A query over its time limit | `query_timeout` |
| A query while all query connections stay in use | `query_busy` |

### What an error contains

Each error has a `code`, a `path` (a JSON Pointer such as `/content/documents/0/text`) and the schema `keyword` that failed, or null if JSON Schema cannot express the rule. **An error never contains a submitted value or the name of an unknown field.** For an unknown field the path names the object that contains it; for an attribute it is `/attributes`.

Malformed JSON, a body that is not an object, and an unsupported version each give exactly one error. Otherwise every error is returned, sorted by path and then by code. Content capture is checked only when the event has no other error.

### Input types of the Python validator

`validate_json_text` accepts `bytes`, `bytearray` or `str`; bytes must be UTF-8 without a byte order mark. Any other type raises `TypeError`. `validate_object` is for values that are already parsed; it raises `ValueError` for a non-string key or a structure that contains itself. Both are programmer errors, not registry codes.

## Using the schema without the Python validator

A general JSON Schema validator checks most of the rules. It does not check duplicate keys, the encoding, NaN and Infinity, the accepted versions or the capture allowlist, and it finds impossible dates only if it asserts `format`. It also accepts tag characters (U+E0000 to U+E007F) in a `source_id`; refuse them separately.
