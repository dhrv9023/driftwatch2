# Redaction of captured content

Code: `packages/core/src/driftwatch_core/redaction.py`. Decisions: ADR-0019 D15, ADR-0020 (rows B2 and B8 of the [plan](PLAN.md)).

Content capture is off unless a project is on the allowlist. Redaction is the second line: it removes common **shapes** of credentials and addresses. It cannot know that a word is a secret.

It runs in the sample application before an event is built, in the API before the event is queued, and again when the query API returns stored content.

## What is found

| Kind in the marker | Shapes |
|---|---|
| `private_key` | PEM keys (also with `Proc-Type` and `DEK-Info` lines, OpenSSH keys, keys cut off before their end) and PGP private key blocks |
| `credentials` | `Bearer ...`, `Basic ...`; a name that ends in `password`, `passwd`, `passphrase`, `pass`, `pwd`, `secret`, `token`, `credential(s)`, or `api`, `access`, `private`, `signing`, `encryption` or `account` followed by `key`; then `=`, `:`, `:=` or `=>` and a value. Prefixes such as `DB_`, `AWS_SECRET_`, `client-` or camel case are allowed, as are endings such as `_2`, `_BASE` or `_PROD` |
| `api_key` | `sk-`, `pk-`, `rk-` keys, GitHub and Slack tokens, AWS access key ids, JSON web tokens |
| `url_credentials` | `scheme://user:password@host`, `scheme://:password@host`, and a token of 16 characters or more in place of the user |
| `email`, `ip_address` | email addresses; IPv4 addresses other than loopback and `0.0.0.0` |

A value may be quoted (then it may hold spaces, line breaks and escaped quotes), unquoted, or a YAML block on the next line. A quote that is never closed ends where the next name with a quoted value begins. The words before a name stay: `DB_PASSWORD=x...` becomes `DB_[REDACTED:credentials]`.

## What is not found

- A secret without a recognisable name or form: "the password is hunter22", a bare random word, `--password hunter22`, `<password>...</password>`.
- An unquoted value of fewer than 4 characters, or the part of an unquoted value after a space.
- The part after the first space of a quoted value longer than 4,096 characters.
- PuTTY keys and SSH2 key files, which use other frames.
- IPv6 addresses, names, telephone numbers, postal addresses.
- Text glued together so that one name covers another. Every tested shape is found directly beside every other shape, with eight separators. A comparison over 40,000 random texts allows one word in 2,000 that the old patterns found and the new ones do not.

It also removes some harmless text: "basic authentication", `max_token=4096`.

## Limits

- Every pattern is linear. The slowest hostile text found, 262,144 characters, takes about 0.2 s on the home laptop; the test allows 3 s.
- Redaction can make a text longer. The API refuses an event with `payload_too_large` when it is over the event limit **after** redaction (audit F10).
- The API checks and redacts events in threads of their own, not on the event loop. Python runs one pattern at a time, so a hostile event can still hold up other requests for the time of one pattern.
