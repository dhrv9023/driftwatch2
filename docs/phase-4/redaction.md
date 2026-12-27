# Redaction of captured content

Code: `packages/core/src/driftwatch_core/redaction.py`. Decisions: ADR-0019 D15, ADR-0020 (rows B2 and B8 of the [plan](PLAN.md)).

Content capture is off unless a project is on the allowlist. Redaction is the second line: it removes common **shapes** of credentials and addresses. It cannot know that a word is a secret.

It runs in the sample application before an event is built, in the API before the event is queued, and again when the query API returns stored content or attributes. Rows and names marked with (5) were added in Phase 5 (closing audit F5).

## What is found

| Kind in the marker | Shapes |
|---|---|
| `private_key` | PEM keys (also with `Proc-Type` and `DEK-Info` lines, OpenSSH keys, keys cut off before their end) and PGP private key blocks |
| `credentials` | `Bearer ...`, `Basic ...`; a name that ends in `password`, `passwd`, `passphrase`, `pass`, `pwd`, `secret`, `token`, `credential(s)`, `passcode` (5), or `api`, `access`, `private`, `signing`, `encryption`, `account`, or `master`, `auth`, `session`, `shared` (5), followed by `key`; then `=`, `:`, `:=` or `=>` and a value. Prefixes such as `DB_`, `AWS_SECRET_`, `client-` or camel case are allowed, as are endings such as `_2`, `_BASE` or `_PROD`, or `_BLOB` and `_B64` (5). The sign may be full-width (`＝`, `：`), with no-break spaces around it (5) |
| `credentials` (5) | the headers `Cookie`, `Set-Cookie`, `Authorization` and `Proxy-Authorization` with any scheme, up to the end of the line or of the quoted text |
| `api_key` | `sk-`, `pk-`, `rk-` keys, GitHub and Slack tokens, AWS access key ids, JSON web tokens; GitLab (`glpat-`), npm, Hugging Face (`hf_`), Google (`AIza`, `ya29.`), SendGrid (`SG.`) and PyPI (`pypi-`) (5) |
| `url_credentials` | `scheme://user:password@host`, `scheme://:password@host`, and a token of 16 characters or more in place of the user; the path of a Slack webhook address (5) |
| `email`, `ip_address` | email addresses; IPv4 addresses other than loopback and `0.0.0.0` |

A value may be quoted (then it may hold spaces, line breaks and escaped quotes), unquoted, or a YAML block on the next line. A quote that is never closed ends where the next name with a quoted value begins. The words before a name stay: `DB_PASSWORD=x...` becomes `DB_[REDACTED:credentials]`.

## Attributes

Since Phase 5 the string values of an event's `attributes` are redacted as well, in the API before the event is queued ([ADR-0021](../ADR/0021-phase-5-decisions.md) D21). Until then they were stored as sent (closing audit F3).

- The name counts: `{"db_password": "x"}` loses its whole value, because the name ends in one of the words above. Numbers and booleans stay.
- Since Phase 6 (audit P5-F7) so do names that end in `authorization`, `cookie(s)`, `bearer`, `secret_id`, `passwords`, `secrets`, `api_keys` and the like, `credit_card` or `card_number`. A name such as `tokens` or `cookie_count` keeps its value.
- A value that would be longer than the contract's 256 characters with its markers becomes `[REDACTED]`.
- **Rows from before Phase 5 are not changed.** The query API hides known shapes when it shows them.
- The names of attributes, and identifiers such as `request_id`, `operation` or a citation's `source_id`, are never redacted. **Never put a secret or personal data into an event outside of its content.**

## What is not found

- A secret without a recognisable name or form: "the password is hunter22", a bare random word, `--password hunter22`, `<password>...</password>`.
- A cookie or a header value on a later line, or a header written without a colon or an equals sign.
- Names outside the list above, and key forms of other services.
- Separators of another kind: five or more spaces, a line break (other than a YAML block), a zero-width character inside the name.
- Values in another wrapping: a JSON list (`"passwords": ["..."]`), URL-encoded or twice-escaped JSON, triple quotes, `<...>`, an unquoted value with a quotation mark in it, a Markdown table or bold name.
- Command lines and SQL: `curl -u user:...`, `mysql -p...`, `IDENTIFIED BY '...'`.
- An unquoted value of fewer than 4 characters, or the part of an unquoted value after a space.
- The part after the first space of a quoted value longer than 4,096 characters.
- PuTTY keys and SSH2 key files, which use other frames.
- IPv6 addresses, names, telephone numbers, postal addresses.
- Text glued together so that one name covers another. Every tested shape is found directly beside every other shape, with eight separators. A comparison over 40,000 random texts allows one word in 2,000 that the old patterns found and the new ones do not. Against the patterns of Phase 4 itself, those of Phase 5 lost 21 of 5,274 words in 60,000 random texts, all glued together without meaning.

The list was completed on 2026-12-26 from the closing audit (F5), each form tried against the code, and shortened in Phase 5 by the forms that are now found. It names what was tried; other forms can exist.

It also removes some harmless text: "basic authentication", `max_token=4096`, "authorization: required for all".

## Limits

- Every pattern is linear. The slowest hostile text found, 262,144 characters, takes about 0.2 s on the home laptop; the test allows 3 s.
- Redaction can make a text longer. The API refuses an event with `payload_too_large` when it is over the event limit **after** redaction (audit F10).
- The API checks and redacts events in threads of their own, not on the event loop. Python runs one pattern at a time, so a hostile event can still hold up other requests for the time of one pattern.
