"""Settings. No test reads the real DRIFTWATCH_ variables or the repository's .env."""

import json
import os
import secrets
import traceback
from pathlib import Path

import pytest
from driftwatch_core.errors import ErrorCode
from driftwatch_core.settings import ENV_PREFIX, ConfigurationError, Settings, load_settings
from driftwatch_core.validation import validate_json_text
from pydantic import ValidationError

EXAMPLE = Path(__file__).parents[2] / ".env.example"
NAMES = [f"{ENV_PREFIX}{field}".upper() for field in Settings.model_fields]


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in list(os.environ):
        if name.upper().startswith(ENV_PREFIX):
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)


def _canary() -> str:
    return "canary" + secrets.token_hex(12)


def _problems() -> dict[str, str]:
    with pytest.raises(ConfigurationError) as caught:
        load_settings()
    return dict(caught.value.problems)


def test_defaults_are_safe() -> None:
    settings = load_settings()
    assert settings == Settings()
    assert settings.model_dump() == {
        "environment": "development",
        "capture_allowlist": frozenset(),
        "log_level": "INFO",
        "log_format": "json",
    }


@pytest.mark.parametrize(
    ("field", "text", "expected"),
    [
        *[("environment", value, value) for value in ("development", "test", "production")],
        *[
            ("log_level", value, value)
            for value in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
        ],
        *[("log_format", value, value) for value in ("json", "console")],
        ("capture_allowlist", "[]", frozenset()),
        ("capture_allowlist", '["project-a"]', frozenset({"project-a"})),
        ("capture_allowlist", '["b", "a", "b"]', frozenset({"a", "b"})),
        ("capture_allowlist", json.dumps(["p" * 128]), frozenset({"p" * 128})),
    ],
)
@pytest.mark.parametrize("source", ["environment", "file"])
def test_each_setting_is_read_from_both_sources(
    field: str, text: str, expected: object, source: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    name = f"{ENV_PREFIX}{field}".upper()
    if source == "environment":
        monkeypatch.setenv(name, text)
    else:
        Path(".env").write_text(f"{name}={text}\n", encoding="utf-8")
    assert getattr(load_settings(), field) == expected


INVALID = [
    ("DRIFTWATCH_ENVIRONMENT", "staging"),
    ("DRIFTWATCH_ENVIRONMENT", "Production"),
    ("DRIFTWATCH_ENVIRONMENT", ""),
    ("DRIFTWATCH_LOG_LEVEL", "TRACE"),
    ("DRIFTWATCH_LOG_LEVEL", "info"),
    ("DRIFTWATCH_LOG_LEVEL", ""),
    ("DRIFTWATCH_LOG_FORMAT", "xml"),
    ("DRIFTWATCH_LOG_FORMAT", ""),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", ""),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", "project-a"),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", '"project-a"'),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", "null"),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", '{"project-a": true}'),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", '["project-a", "-bad"]'),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", '["project-a\\n"]'),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", '["*"]'),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", '[""]'),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", "[1]"),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", "[null]"),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", '[["project-a"]]'),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", json.dumps(["p" * 129])),
    ("DRIFTWATCH_CAPTURE_ALLOWLIST", json.dumps(["p" * 20_000])),
]


@pytest.mark.parametrize(
    ("name", "text"), INVALID, ids=[f"{name}-{text[:20]!r}" for name, text in INVALID]
)
@pytest.mark.parametrize("source", ["environment", "file"])
def test_an_invalid_value_stops_startup(
    name: str, text: str, source: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    if source == "environment":
        monkeypatch.setenv(name, text)
    else:
        Path(".env").write_text(f"{name}={text}\n", encoding="utf-8")
    assert list(_problems()) == [name]


@pytest.mark.parametrize("source", ["environment", "file"])
def test_an_unknown_prefixed_name_stops_startup(
    source: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    if source == "environment":
        monkeypatch.setenv("DRIFTWATCH_LOG_LEVLE", "DEBUG")
    else:
        Path(".env").write_text("DRIFTWATCH_LOG_LEVLE=DEBUG\n", encoding="utf-8")
    assert _problems() == {"DRIFTWATCH_LOG_LEVLE": "is not a known setting"}


def test_names_without_the_prefix_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("ENVIRONMENT", "production")
    Path(".env").write_text("LOG_FORMAT=console\nOTHER=1\n", encoding="utf-8")
    assert load_settings() == Settings()


def test_the_environment_wins_over_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    Path(".env").write_text(
        "DRIFTWATCH_LOG_LEVEL=DEBUG\nDRIFTWATCH_LOG_FORMAT=console\n", encoding="utf-8"
    )
    monkeypatch.setenv("DRIFTWATCH_LOG_LEVEL", "ERROR")
    assert load_settings() == Settings(log_level="ERROR", log_format="console")


def test_all_problems_are_reported_together(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DRIFTWATCH_LOG_LEVEL", "x")
    monkeypatch.setenv("DRIFTWATCH_TYPO", "x")
    Path(".env").write_text("DRIFTWATCH_LOG_FORMAT=x\n", encoding="utf-8")
    assert set(_problems()) == {
        "DRIFTWATCH_LOG_LEVEL",
        "DRIFTWATCH_LOG_FORMAT",
        "DRIFTWATCH_TYPO",
    }


def test_file_details_do_not_silently_drop_a_setting() -> None:
    file = Path(".env")
    file.write_text("DRIFTWATCH_LOG_LEVEL=DEBUG\r\n", encoding="utf-8-sig", newline="")
    assert load_settings().log_level == "DEBUG"
    file.write_text("DRIFTWATCH_LOG_LEVEL\n", encoding="utf-8")
    assert _problems() == {"DRIFTWATCH_LOG_LEVEL": "has no value"}
    file.write_text("DRIFTWATCH_LOG_LEVEL=DEBUG\n", encoding="utf-16")
    assert _problems() == {".env": "is not valid UTF-8"}


@pytest.mark.parametrize(
    "line",
    [
        "DRIFTWATCH_LOG_LEVEL {}",
        "DRIFTWATCH_LOG_LEVEL: {}",
        "DRIFTWATCH_LOG_LEVEL:{}",
        "DRIFTWATCH_LOG_LEVEL='{}",
        "export DRIFTWATCH_LOG_LEVEL {}",
    ],
)
def test_a_malformed_file_line_stops_startup_without_showing_it(line: str) -> None:
    canary = _canary()
    Path(".env").write_text(f"# comment\n{line.format(canary)}\n", encoding="utf-8")
    with pytest.raises(ConfigurationError) as caught:
        load_settings()
    assert dict(caught.value.problems)["DRIFTWATCH_LOG_LEVEL"]
    assert canary not in str(caught.value).lower()


def test_another_file_or_none_can_be_chosen(tmp_path: Path) -> None:
    Path(".env").write_text("DRIFTWATCH_LOG_LEVEL=DEBUG\n", encoding="utf-8")
    other = tmp_path / "other.env"
    other.write_text("DRIFTWATCH_LOG_LEVEL=ERROR\n", encoding="utf-8")
    assert load_settings(other).log_level == "ERROR"
    assert load_settings(None).log_level == "INFO"


def test_settings_are_immutable() -> None:
    settings = load_settings()
    with pytest.raises(ValidationError):
        settings.log_level = "DEBUG"  # type: ignore[misc]  # The assignment is the test.
    assert isinstance(settings.capture_allowlist, frozenset)


def test_constructing_settings_directly_reads_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DRIFTWATCH_LOG_LEVEL", "DEBUG")
    assert Settings().log_level == "INFO"


@pytest.mark.parametrize("name", [*NAMES, "DRIFTWATCH_UNKNOWN"])
@pytest.mark.parametrize("template", ["{}", '["{}!"]', '["{}', '{{"{}": 1}}'])
def test_an_error_never_contains_the_value(
    name: str, template: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    canary = _canary()
    monkeypatch.setenv(name, template.format(canary))
    with pytest.raises(ConfigurationError) as caught:
        load_settings()
    error = caught.value
    assert name in str(error)
    assert canary not in "".join(traceback.format_exception(error)) + repr(error)
    # Nothing is chained that a debugger or error reporter could print.
    assert error.__cause__ is None
    assert error.__context__ is None


def test_the_example_file_lists_every_setting_with_its_default() -> None:
    lines = EXAMPLE.read_text(encoding="utf-8").splitlines()
    names = [line.split("=")[0] for line in lines if line and not line.startswith("#")]
    assert names == NAMES
    assert load_settings(EXAMPLE) == Settings()


# The validator takes its allowlist from settings (ADR-0017 S5).


def _event_with_content(**extra: object) -> str:
    return json.dumps(
        {
            "event_id": "3f2b8c1e-5d4a-4b6f-9e7d-0a1b2c3d4e5f",
            "schema_version": "1.0",
            "event_type": "request",
            "occurred_at": "2026-12-20T10:15:30Z",
            "project_id": "project-a",
            "request_id": "req-1",
            "environment": "test",
            "operation": "chat.answer",
            "status": "success",
            "content": {"input_text": "a"},
        }
        | extra
    )


def test_settings_supply_the_capture_allowlist(monkeypatch: pytest.MonkeyPatch) -> None:
    event = _event_with_content()

    refused = validate_json_text(event, capture_allowlist=load_settings().capture_allowlist)
    assert [(issue.code, issue.path) for issue in refused.errors] == [
        (ErrorCode.CONTENT_CAPTURE_DISABLED, "/content/input_text")
    ]

    monkeypatch.setenv("DRIFTWATCH_CAPTURE_ALLOWLIST", '["project-a"]')
    assert validate_json_text(event, capture_allowlist=load_settings().capture_allowlist).valid


@pytest.mark.parametrize("field", ["capture_allowlist", "DRIFTWATCH_CAPTURE_ALLOWLIST"])
def test_a_payload_cannot_change_the_allowlist(field: str) -> None:
    settings = load_settings()
    event = _event_with_content(**{field: ["project-a"]})
    result = validate_json_text(event, capture_allowlist=settings.capture_allowlist)
    assert [issue.code for issue in result.errors] == [ErrorCode.UNKNOWN_FIELD]
    assert settings.capture_allowlist == load_settings().capture_allowlist == frozenset()


# A byte order mark, as some Windows editors write. python-dotenv removes it for its own parser,
# but the check for skipped lines reads the file itself, so every case is run with and without.

WITH_AND_WITHOUT_MARK = pytest.mark.parametrize(
    "mark", [b"\xef\xbb\xbf", b""], ids=["mark", "no-mark"]
)


def _write_env(mark: bytes, text: str) -> None:
    Path(".env").write_bytes(mark + text.encode("utf-8"))


@WITH_AND_WITHOUT_MARK
def test_a_file_with_or_without_a_mark_loads(mark: bytes) -> None:
    _write_env(mark, "DRIFTWATCH_LOG_LEVEL=DEBUG\nDRIFTWATCH_LOG_FORMAT=console\n")
    assert load_settings() == Settings(log_level="DEBUG", log_format="console")


@WITH_AND_WITHOUT_MARK
@pytest.mark.parametrize(
    "line",
    [
        'DRIFTWATCH_LOG_LEVEL="{}',
        "DRIFTWATCH_LOG_LEVEL='{}",
        "DRIFTWATCH_LOG_LEVEL {}",
        "export DRIFTWATCH_LOG_LEVEL {}",
    ],
)
def test_a_malformed_first_line_stops_startup(
    line: str, mark: bytes, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    canary = _canary()
    _write_env(mark, f"{line.format(canary)}\n")
    with pytest.raises(ConfigurationError) as caught:
        load_settings()
    error = caught.value
    assert dict(error.problems) == {"DRIFTWATCH_LOG_LEVEL": "could not be parsed"}
    captured = capsys.readouterr()
    shown = "".join(traceback.format_exception(error)) + repr(error) + caplog.text
    assert canary not in (shown + captured.out + captured.err).lower()


@WITH_AND_WITHOUT_MARK
def test_an_unknown_name_on_the_first_line_stops_startup(mark: bytes) -> None:
    canary = _canary()
    _write_env(mark, f"DRIFTWATCH_LOG_LEVLE={canary}\n")
    with pytest.raises(ConfigurationError) as caught:
        load_settings()
    assert dict(caught.value.problems) == {"DRIFTWATCH_LOG_LEVLE": "is not a known setting"}
    assert canary not in str(caught.value).lower()


# A line that python-dotenv cannot parse, when the same name also parsed elsewhere (closing audit
# M1). The earlier value must not stay in force.


@WITH_AND_WITHOUT_MARK
@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
@pytest.mark.parametrize(
    ("lines", "number"),
    [
        (('DRIFTWATCH_CAPTURE_ALLOWLIST=["{}"]', 'DRIFTWATCH_CAPTURE_ALLOWLIST="[]'), 2),
        (("DRIFTWATCH_LOG_LEVEL=DEBUG", 'DRIFTWATCH_LOG_LEVEL="{}'), 2),
        (('DRIFTWATCH_CAPTURE_ALLOWLIST=["{}"]', 'driftwatch_capture_allowlist="[]'), 2),
        (("DRIFTWATCH_LOG_LEVEL {}", "DRIFTWATCH_LOG_LEVEL=DEBUG"), 1),
        (("DRIFTWATCH_LOG_LEVEL=DEBUG", "", "", "export DRIFTWATCH_LOG_LEVEL {}"), 4),
        (("DRIFTWATCH_LOG_LEVEL=DEBUG", "'DRIFTWATCH_LOG_LEVEL' {}"), 2),
        # Swallowed by the failed statement of an unrelated name.
        (("DRIFTWATCH_LOG_LEVEL=DEBUG", 'OTHER="{}', "DRIFTWATCH_LOG_LEVEL=ERROR", 'X="y'), 3),
    ],
    ids=["capture", "log-level", "lower-case", "malformed-first", "export", "quoted", "swallowed"],
)
def test_a_malformed_redefinition_stops_startup(
    lines: tuple[str, ...],
    number: int,
    newline: str,
    mark: bytes,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    canary = _canary()
    text = newline.join(lines).replace("{}", canary)
    _write_env(mark, text + newline)
    with pytest.raises(ConfigurationError) as caught:
        load_settings()
    error = caught.value
    assert (f".env line {number}", "could not be parsed") in error.problems
    shown = "".join(traceback.format_exception(error)) + repr(error) + caplog.text
    captured = capsys.readouterr()
    shown += captured.out + captured.err
    assert canary not in shown
    # No part of the line's text, such as its quoted value or "[]".
    assert '"[]' not in shown
    assert error.__cause__ is None
    assert error.__context__ is None


@WITH_AND_WITHOUT_MARK
def test_unrelated_malformed_lines_are_still_ignored(mark: bytes) -> None:
    _write_env(mark, 'OTHER "x\nDRIFTWATCH_LOG_LEVEL=DEBUG\nnot a statement\nY="z\n')
    assert load_settings() == Settings(log_level="DEBUG")


def test_a_well_formed_repeated_name_uses_the_last_value() -> None:
    _write_env(b"", 'DRIFTWATCH_CAPTURE_ALLOWLIST=["project-a"]\nDRIFTWATCH_CAPTURE_ALLOWLIST=[]\n')
    assert load_settings() == Settings()


@pytest.mark.parametrize("content", [None, b"", b"\n\n", b"\xef\xbb\xbf"])
def test_an_empty_or_absent_file_starts_normally(content: bytes | None) -> None:
    if content is not None:
        Path(".env").write_bytes(content)
    assert load_settings() == Settings()
