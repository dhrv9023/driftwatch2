"""The credential shapes of the Phase 3 closing audit, F1 (owner condition C1, ADR-0020 B2).

Every fake secret is made at run time.
"""

import random
import re
import secrets
import time

import pytest
from driftwatch_core.redaction import redact_text
from secret_shapes import KEY, SHAPES


def _word() -> str:
    return "Z" + secrets.token_hex(8)


@pytest.mark.parametrize("name", SHAPES)
def test_the_shape_is_removed_alone_and_inside_a_text(name: str) -> None:
    secret = _word()
    shape = SHAPES[name].format(s=secret)
    for text in (shape, f"Before it. {shape}", f"first line\n{shape}\nlast line"):
        clean = redact_text(text)
        assert secret not in clean
        assert "[REDACTED:" in clean
        assert redact_text(clean) == clean


@pytest.mark.parametrize("name", ["pem-legacy", "pgp", "openssh", "db-password", "redis"])
def test_the_text_around_a_secret_stays(name: str) -> None:
    clean = redact_text(f"before\n{SHAPES[name].format(s=_word())}\nafter the block")
    assert clean.startswith("before\n")
    assert clean.endswith("\nafter the block")


@pytest.mark.parametrize("length", [4095, 4096, 4097, 100_000])
def test_a_very_long_value_leaves_no_tail(length: int) -> None:
    value = "x" * (length - 8) + secrets.token_hex(4)
    tail = value[-8:]
    for text in (f"DB_PASSWORD={value}", f'password="{value}"', f"Bearer {value}", f"sk-{value}"):
        assert tail not in redact_text(text)


@pytest.mark.parametrize(
    "text",
    [
        "total_tokens: 1234, input_tokens=512 and completion_tokens: 77",
        "tokens_per_second: 45.2 with tokenizer: cl100k_base",
        "max_tokens=4096",
        "password_policy: strict; passwords: rotate them; password_length=16",
        "bypass: true, compass=north, passenger: Alice, secretary: Bob",
        "keyboard: qwerty, monkey=banana, primary_key=order_id, foreign key: customer",
        "token: a",  # A value this short is a word of the sentence.
        "http://db.example.org:9090/path?x=1 and https://example.org/a:b@c",
        "ssh://git@host/x",
        "-----BEGIN PUBLIC KEY-----\nMFkw\n-----END PUBLIC KEY-----",
        "-----BEGIN CERTIFICATE-----\nMFkw\n-----END CERTIFICATE-----",
        "-----BEGIN PGP PUBLIC KEY BLOCK-----\nabc\n-----END PGP PUBLIC KEY BLOCK-----",
        "task-runner_configuration_name_x and ask-something-long-here-now",
        "كلمة المرور سرية ولا تُكتب هنا",
        "a line\r\nanother line\r\n",
        "Accept the cookie: it is small. Cookies: two of them",
        "authorization: none; see the authorization chapter",
        "the npm_config and hf_hub names, SG.x and pypi-server",
        "https://hooks.slack.com/docs",
        "session: 12, author key: a, master: main",
    ],
)
def test_look_alikes_are_unchanged(text: str) -> None:
    assert redact_text(text) == text


# The patterns before this fix (commit 03efd7d), for the comparison below.
_OLD = tuple(
    re.compile(pattern)
    for pattern in (
        r"-----BEGIN [A-Z ]{0,40}PRIVATE KEY-----[^-]{0,20000}"
        r"(?:-----END [A-Z ]{0,40}PRIVATE KEY-----)?",
        r"(?i)\b(?:bearer|basic)[ \t]{1,4}[A-Za-z0-9+/._~=-]{8,2048}",
        r"(?i)\b(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key)"
        r"[\"']?[ \t]{0,4}[:=][ \t]{0,4}[\"']?[^\s\"',;<>]{4,512}",
        r"\b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{16,256}\b|\bgh[pousr]_[A-Za-z0-9]{20,255}\b"
        r"|\bgithub_pat_[A-Za-z0-9_]{20,255}\b|\bAKIA[A-Z0-9]{16}\b|\bxox[abprs]-[A-Za-z0-9-]{10,255}"
        r"|\beyJ[A-Za-z0-9_-]{8,2048}\.[A-Za-z0-9_-]{8,4096}\.[A-Za-z0-9_-]{8,2048}",
        r"(?<=://)[^\s/:@]{1,128}:[^\s/@]{1,256}(?=@)",
    )
)


def _old(text: str) -> str:
    for pattern in _OLD:
        text = pattern.sub("[X]", text)
    return text


# Shapes that the old patterns removed, to be combined in one text.
_KNOWN = (
    "password={s}",
    'token: "{s}"',
    "secret='{s}'",
    '"api_key": "{s}"',
    "access-key={s}",
    "Authorization: Bearer {s}",
    "token: Bearer {s}",
    "basic {s}==",
    "sk-{s}",
    "ghp_{s}{s}",
    "http://app:{s}@db/x",
    f"-----BEGIN RSA {KEY}-----\n{{s}}\n-----END RSA {KEY}-----",
)


@pytest.mark.parametrize("first", _KNOWN)
def test_two_secrets_side_by_side_are_both_still_removed(first: str) -> None:
    """The new values are longer, so they must not swallow the start of the next pair."""
    compared = 0
    for second in _KNOWN:
        for between in (" ", "\n", ",", ";", ", ", " and ", "&", "|", "<br>", "\t", ": ", " = "):
            one, two = _word(), _word()
            text = first.format(s=one) + between + second.format(s=two)
            old, new = _old(text), redact_text(text)
            for word in (one, two):
                if word not in old:
                    compared += 1
                    assert word not in new, (first, between, second)
    assert compared > 200


@pytest.mark.parametrize("between", ["\n", "\r\n", " ", ", ", ",", ";", "; ", "\t"])
def test_every_shape_beside_every_other_is_removed(between: str) -> None:
    """Found by the privacy matrix, when all shapes stood in one text: an open quote took the start
    of the next pair as its end, and ";access key:" lost its first word to the value before it."""
    left = []
    for first in SHAPES:
        for second in SHAPES:
            one, two = _word(), _word()
            text = redact_text(SHAPES[first].format(s=one) + between + SHAPES[second].format(s=two))
            left += [(first, second) for word in (one, two) if word in text]
    assert left == []


def test_all_shapes_in_one_text_in_any_order() -> None:
    source = random.Random(4)  # noqa: S311 - an order, reproducible
    for _ in range(300):
        names = source.sample(list(SHAPES), len(SHAPES))
        words = {name: _word() for name in names}
        text = redact_text("\n".join(SHAPES[name].format(s=words[name]) for name in names))
        assert [name for name in names if words[name] in text] == []


def test_random_texts_lose_nothing_that_the_old_patterns_removed() -> None:
    """Fragments glued at random. In a few of these texts, which mean nothing, an earlier match
    now covers the name that used to announce the word; one in two thousand is allowed."""
    source = random.Random(20261226)  # noqa: S311 - test data, reproducible
    parts = [
        *("password", "PASSWD", "pwd", "secret", "token", "api_key", "api-key", "access_key"),
        *("bearer ", "Basic ", "sk-", "pk_", "ghp_", "github_pat_", "xoxb-", "eyJ", "AKIA"),
        *("=", ":", ": ", " = ", '"', "'", " ", "\n", "\t", ",", ";", "<", ">", "\\", ".", "-"),
        *("://", "://app:", "@", "/", "_", "é", "a", "x1"),
        f"-----BEGIN RSA {KEY}-----",
        f"-----END RSA {KEY}-----",
    ]
    removed = missed = 0
    for _ in range(40_000):
        words = [f"W{source.getrandbits(80):020X}" for _ in range(3)]
        text = "".join(source.choice([*parts, *words]) for _ in range(12))
        old, new = _old(text), redact_text(text)
        for word in words:
            if word in text and word not in old:
                removed += 1
                missed += word in new
    assert removed > 5_000  # The comparison really compared something.
    assert missed <= removed / 2_000


@pytest.mark.parametrize(
    "unit",
    [
        *("secret", "access", "pass", "private ", "sk-", "://", "://a", "-----", " -", "password"),
        'password="',
        "password='\\",
        'password="\\"',
        'token:\\"a',
        'password="a ',
        "password: |\n",
        'password=" ',
        'password=" secret',
        "password='a " + "b" * 63 + " ",
        ",secret=>",
        "-eyJaaaaaaaa",
        "eyJaaaaaaaa.",
        "x" * 63 + "@",
        "://" + "a" * 250 + ":",
        pytest.param("-----BEGIN PGP " + KEY + " BLOCK-----", id="pgp"),
        *("cookie:", "cookie:a=", 'cookie:a="', "cookie: a='b ", "cookie: a=\\"),
        *("authorization:", "authorization: a ", 'authorization: Digest a="'),
        *(
            "password\u00a0",
            "password\uff1d",
            "SG.aaaaaaaaaaaaaaaaaaaa",
            "ya29.",
            "hooks.slack.com/",
        ),
    ],
)
def test_hostile_text_takes_linear_time(unit: str) -> None:
    text = (unit * 262_144)[:262_144]  # The event limit; about 0.1 to 0.3 s on the home laptop.
    began = time.perf_counter()
    redact_text(text)
    assert time.perf_counter() - began < 3.0  # Quadratic work would take minutes.
