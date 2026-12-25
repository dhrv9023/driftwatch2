"""Pattern redaction of captured content (gate P3-6, ADR-0019 D15).

It runs before an event with content is written, queued or exported. It is best effort: it finds
common shapes of credentials and addresses, not every secret. Content capture stays off unless a
project is in the allowlist; this is the second line, not the first.
"""

import json
import re
from typing import Any, Final

# Every pattern is linear: bounded repeats, and no repeat inside a repeat. Order matters: a longer
# shape (a key block, a header) comes before a shape that could match a part of it.
_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        "private_key",
        re.compile(
            r"-----BEGIN [A-Z ]{0,40}PRIVATE KEY-----[^-]{0,20000}"
            r"(?:-----END [A-Z ]{0,40}PRIVATE KEY-----)?"
        ),
    ),
    ("credentials", re.compile(r"(?i)\b(?:bearer|basic)[ \t]{1,4}[A-Za-z0-9+/._~=-]{8,2048}")),
    (
        "credentials",
        re.compile(
            r"(?i)\b(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key)"
            r"[\"']?[ \t]{0,4}[:=][ \t]{0,4}[\"']?[^\s\"',;<>]{4,512}"
        ),
    ),
    (
        "api_key",
        re.compile(
            r"\b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{16,256}\b|\bgh[pousr]_[A-Za-z0-9]{20,255}\b"
            r"|\bgithub_pat_[A-Za-z0-9_]{20,255}\b|\bAKIA[A-Z0-9]{16}\b|\bxox[abprs]-[A-Za-z0-9-]{10,255}"
            r"|\beyJ[A-Za-z0-9_-]{8,2048}\.[A-Za-z0-9_-]{8,4096}\.[A-Za-z0-9_-]{8,2048}"
        ),
    ),
    ("url_credentials", re.compile(r"(?<=://)[^\s/:@]{1,128}:[^\s/@]{1,256}(?=@)")),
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
