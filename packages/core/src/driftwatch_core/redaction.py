"""Pattern redaction of captured content (gate P3-6, ADR-0019 D15).

It runs before an event with content is written, queued or exported, and again when content is read
(ADR-0020 D19). It is best effort: it finds common shapes of credentials and addresses, not every
secret. docs/phase-4/redaction.md lists the shapes and what is not found. Content capture stays
off unless a project is in the allowlist; this is the second line, not the first.
"""

import json
import re
from typing import Any, Final

# A name such as DB_PASSWORD or clientSecret ends in one of these words. Nothing is required before
# the word, because "\b" does not match after an underscore (closing audit F1); what stands before
# it stays readable. A short list of endings may follow it. "pass" alone needs a boundary: "bypass".
_LABEL: Final = (
    r"(?:pass(?:word|wd|phrase)|(?<![A-Za-z])pass|pwd|secret|token|credentials?"
    r"|(?:api|access|private|signing|encryption|account)[ _-]?key)"
    r"(?:[_-]?key)?(?:[_-]?\d{1,4}|[_-](?:value|hash|base|prod|dev|test|old|new))?"
)
# Where another name with its own value begins, a match stops, so that this value is found as well.
_NOT_A_PAIR: Final = (
    rf"(?!(?:\\?[\"'])?(?:[A-Za-z]{{1,16}}[_-]){{0,3}}{_LABEL}(?:\\?[\"'])?[ \t]{{0,4}}[:=])"
)
# A quote that directly follows a further name, as in password="abc password="def", opens the value
# of that name. If it were taken as the closing quote, the second value would stay.
_OPENS: Final = rf"[\s,;](?:\\?[\"'])?[\w.-]{{0,64}}?{_LABEL}[ \t]{{0,4}}(?::=|=>|[:=])[ \t]{{0,4}}"


def _quoted(quote: str, plain: str) -> str:
    """A value in quotes, or up to a further name whose value the next quote opens."""
    opens = rf"(?={_OPENS}{quote})"
    return rf"{quote}(?>(?:(?!{opens}){plain}){{1,4096}})(?:{quote}|{opens})"


# A quoted value may hold spaces, line breaks and escaped quotes; inside JSON that is itself text,
# the outer quotes are the escaped ones. An unquoted value ends at a space or a quote, and may be a
# YAML block on the next line. It has no upper length, so that no tail of a long secret is left; it
# stops before ",name=" so that the next pair is found as well, and goes on past a further ":" or
# "=". The groups are atomic, so a missing closing quote cannot make the search start over.
_VALUE: Final = (
    "(?:"
    + _quoted(r"\\\"", r"(?:[^\"\\]|\\[^\"])")
    + "|"
    + _quoted('"', r"(?:[^\"\\]|\\[\s\S])")
    + "|"
    + _quoted("'", r"(?:[^'\\]|\\[\s\S])")
    + r"|(?:\\?[\"']|[|>][+-]?\s{1,80})?[^\s\"',;<>]"
    r"(?:[^\s\"',;<>]|[,;<>](?![\w.-]{0,64}(?: key)?[\"']?[ \t]{0,4}[:=])){3,}"
    rf"(?:(?:(?<=[:=])[ \t]{{1,4}}|[ \t]{{1,4}}[:=][ \t]{{0,4}}){_NOT_A_PAIR}"
    r"(?:\\?[\"'])?[^\s\"',;<>]{4,})*)"
)

# Every pattern is linear: no repeat inside a repeat that can fail, and a bound on every repeat
# that something must follow. Order matters: a longer shape (a key block, a header) comes before a
# shape that could match a part of it.
_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        # PEM and PGP. The body may hold hyphens (Proc-Type, DEK-Info, Version), so it ends only
        # at the next run of five. A block without an end is removed up to the end of the text.
        "private_key",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?-----(?>(?:[^-]|-(?!----))*)"
            r"(?:-----END [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?-----)?"
        ),
    ),
    (
        # Not when a name and its value follow: the next pattern removes that value.
        "credentials",
        re.compile(
            rf"(?i)(?<![A-Za-z0-9])(?:bearer|basic)[ \t]{{1,4}}{_NOT_A_PAIR}"
            r"[A-Za-z0-9+/._~=-]{8,}"
        ),
    ),
    (
        "credentials",
        re.compile(
            rf"(?i){_LABEL}(?:\\?[\"'])?[ \t]{{0,4}}(?::=|=>|[:=])[ \t]{{0,4}}"
            rf"{_VALUE}"
        ),
    ),
    (
        "api_key",
        re.compile(
            r"(?<![A-Za-z0-9])(?:(?:sk|pk|rk)[-_][A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}"
            r"|github_pat_[A-Za-z0-9_]{20,}|A[KS]IA[A-Z0-9]{16}(?![A-Za-z0-9])"
            r"|xox[abprs]-[A-Za-z0-9-]{10,}"
            r"|eyJ[A-Za-z0-9_-]{8,2048}\.[A-Za-z0-9_-]{8,4096}\.[A-Za-z0-9_-]{8,})"
        ),
    ),
    (
        # user:password, :password (Redis) and a long token alone, up to the last "@" of the host
        # part, because a password may hold an "@".
        "url_credentials",
        re.compile(r"(?<=://)(?:[^\s/:@]{0,256}:[^\s/]{1,1024}|[^\s/:@]{16,1024})(?=@)"),
    ),
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,8}\b"),
    ),
    (
        "ip_address",
        re.compile(
            r"(?<![\d.])(?!127\.|0\.0\.0\.0)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}"
            r"(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])"
        ),
    ),
)
_TEXT_FIELDS: Final = ("input_text", "output_text")
_PASSAGE_FIELDS: Final = ("retrieved_passages", "documents")


def redact_text(text: str) -> str:
    """The text with every match replaced by ``[REDACTED:<kind>]``. Applying it twice is safe."""
    for kind, pattern in _PATTERNS:
        text = pattern.sub(f"[REDACTED:{kind}]", text)
    return text


def redact_content(content: dict[str, Any]) -> dict[str, Any]:
    """A redacted copy of a contract ``content`` object. Citations hold identifiers and stay."""
    clean = dict(content)
    for name in _TEXT_FIELDS:
        if isinstance(clean.get(name), str):
            clean[name] = redact_text(clean[name])
    for name in _PASSAGE_FIELDS:
        if isinstance(clean.get(name), list):
            clean[name] = [
                passage | {"text": redact_text(passage["text"])} for passage in clean[name]
            ]
    return clean


def redact_event(event: dict[str, Any], text: str) -> str:
    """The JSON text of a validated event, redacted. Without content it is ``text`` unchanged."""
    content = event.get("content")
    if not content:
        return text
    clean = redact_content(content)
    if clean == content:
        return text  # Keep the exact accepted text when nothing was found.
    return json.dumps(event | {"content": clean}, ensure_ascii=False, separators=(",", ":"))
