"""Pattern redaction of captured content (P3-6). Every fake secret is made at run time."""

import json
import secrets
import string
import time
from typing import Any

import pytest
from driftwatch_core.redaction import (
    redact_attributes,
    redact_content,
    redact_event,
    redact_text,
)
from secret_shapes import SHAPES


def _word(length: int = 24) -> str:
    return "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(length))


def _secrets() -> dict[str, tuple[str, str]]:
    """kind and case: (the text, the part that must be gone)."""
    word = _word()
    jwt = f"eyJ{_word()}.{_word()}.{_word()}"
    marker = "PRIVATE " + "KEY-----"
    return {
        "email": (f"write to {word}@example.org now", word),
        "email-subdomain": (f"{word}@mail.example.co.uk", word),
        "credentials-bearer": (f"Authorization: Bearer {word}", word),
        "credentials-basic": (f"basic {word}==", word),
        "credentials-password": (f"password={word}", word),
        "credentials-json": (f'{{"api_key": "{word}"}}', word),
        "credentials-yaml": (f"token: {word}", word),
        "api_key-sk": (f"use sk-{word} here", word),
        "api_key-gh": (f"ghp_{word}", word),
        "api_key-jwt": (jwt, jwt),
        "url_credentials": (f"http://user:{word}@db.example.org/x", word),
        "ip_address": ("reach 203.0.113.77 now", "203.0.113.77"),
        "private_key": (f"-----BEGIN RSA {marker}\n{word}\n-----END RSA {marker}", word),
        "private_key-cut-off": (f"-----BEGIN {marker}\n{word}", word),
    }


@pytest.mark.parametrize("case", list(_secrets()))
def test_each_kind_is_removed_and_named(case: str) -> None:
    text, secret = _secrets()[case]
    clean = redact_text(text)
    assert secret not in clean
    assert f"[REDACTED:{case.partition('-')[0]}]" in clean
    assert redact_text(clean) == clean  # The app and the API both apply it.


@pytest.mark.parametrize(
    "text",
    [
        "",
        "How long does Prometheus keep data by default?",
        "rate(http_requests_total[5m]) > 0.5 and version 3.17.0",
        "listen on 127.0.0.1:9090 or 0.0.0.0:9090",
        "a token is a unit of text; the password policy applies",
        "Grüße, 質問, \U0001f600 e\u0301",
        "x@y",
        "1.2.3.4.5 and 999.1.1.1",
    ],
)
def test_ordinary_text_is_unchanged(text: str) -> None:
    assert redact_text(text) == text


def test_every_content_field_is_cleaned_and_citations_stay() -> None:
    word = _word()
    leak = f"password={word}"
    passage = {"source_id": "prom/a#1", "text": leak}
    content: dict[str, Any] = {
        "input_text": leak,
        "output_text": leak,
        "retrieved_passages": [passage],
        "documents": [passage],
        "citations": [{"source_id": "prom/a#1"}],
    }
    clean = redact_content(content)
    assert word not in json.dumps(clean)
    assert clean["citations"] == content["citations"]
    assert clean["retrieved_passages"][0]["source_id"] == "prom/a#1"
    assert content["input_text"] == leak  # The caller's object is not changed.


def test_null_fields_are_allowed() -> None:
    content = {"input_text": None, "output_text": None, "retrieved_passages": None}
    assert redact_content(content) == content


def test_an_event_without_a_finding_keeps_its_exact_text() -> None:
    for event in ({"a": 1}, {"content": None}, {"content": {"input_text": "hello"}}):
        text = json.dumps(event, indent=3)
        assert redact_event(event, text) == text


def test_an_event_with_a_finding_is_rewritten() -> None:
    word = _word()
    event = {"event_id": "e", "content": {"input_text": f"é password={word}"}}
    clean = redact_event(event, json.dumps(event))
    assert word not in clean
    assert json.loads(clean) == {
        "event_id": "e",
        "content": {"input_text": "é [REDACTED:credentials]"},
    }


@pytest.mark.parametrize(
    "unit",
    [
        "a",
        "a@",
        "a.",
        "1.",
        pytest.param("-----BEGIN PRIVATE KEY-----", id="pem"),
        "password=",
        "bearer ",
        "eyJa.",
        "://a:",
    ],
)
def test_hostile_text_takes_linear_time(unit: str) -> None:
    text = (unit * 262_144)[:262_144]  # The event limit.
    began = time.perf_counter()
    redact_text(text)
    assert time.perf_counter() - began < 3.0  # Room for a slow CI runner.


# ----- attributes (Phase 4 closing audit F3, ADR-0021 D21)


@pytest.mark.parametrize("name", SHAPES)
def test_an_attribute_loses_every_known_shape(name: str) -> None:
    word = _word(16)
    value = SHAPES[name].format(s=word)[:256]
    event = {"attributes": {"note": value, "count": 3, "flag": True}}
    clean = json.loads(redact_event(event, json.dumps(event)))["attributes"]
    assert word not in clean["note"]
    assert (clean["count"], clean["flag"]) == (3, True)
    assert redact_attributes(clean) == clean


@pytest.mark.parametrize("name", ["db_password", "token", "api_key", "client.secret", "auth_key"])
def test_the_name_of_an_attribute_announces_its_value(name: str) -> None:
    assert redact_attributes({name: "short"}) == {name: "[REDACTED:credentials]"}
    assert redact_attributes({name: 12}) == {name: 12}  # A count of tokens, for example.


@pytest.mark.parametrize("name", ["tokenizer", "password_policy", "keyboard", "index_version"])
def test_other_names_do_not(name: str) -> None:
    assert redact_attributes({name: "short"}) == {name: "short"}


@pytest.mark.parametrize("length", [255, 256])
def test_a_redacted_attribute_stays_within_the_contract(length: int) -> None:
    """A marker is longer than a short address, so the value could pass the limit of 256."""
    value = ("a@b.co " * 40)[:length]
    clean = redact_attributes({"note": value})["note"]
    assert clean == "[REDACTED]"
    fits = redact_attributes({"note": "a@b.co " + "x" * 200})["note"]
    assert fits.startswith("[REDACTED:email] x")


def test_an_attribute_without_a_finding_keeps_the_exact_text_of_the_event() -> None:
    event = {"attributes": {"note": "Gr\u00fc\u00dfe", "n": 1.50}, "content": None}
    text = json.dumps(event, indent=2)
    assert redact_event(event, text) == text


@pytest.mark.parametrize(
    "name",
    [
        "authorization",
        "Authorization",
        "proxy-authorization",
        "http.authorization",
        "cookie",
        "Set-Cookie",
        "session_cookies",
        "secret_id",
        "vault.secretId",
        "passwords",
        "bearer",
        "credit_card",
        "creditCard",
        "credit_card_number",
        "card_number",
        "client_secrets",
        "api_keys",
        "authorization_header",
    ],
)
def test_a_name_whose_value_has_no_shape_is_enough(name: str) -> None:
    """P5-F7: these were stored as sent."""
    assert redact_attributes({name: "x1"}) == {name: "[REDACTED:credentials]"}


@pytest.mark.parametrize(
    "name",
    [
        "cookie_count",
        "authorization_mode",
        "forbearer",
        "tokens",
        "total_tokens",
        "card",
        "credit_score",
        "secret_idea",
        "bearer_type",
        "preauthorization_id",
    ],
)
def test_a_name_that_only_looks_like_one_keeps_its_value(name: str) -> None:
    assert redact_attributes({name: "x1"}) == {name: "x1"}
