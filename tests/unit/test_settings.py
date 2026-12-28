"""Settings. No test reads the real DRIFTWATCH_ variables or the repository's .env."""

import json
import os
import secrets
import traceback
from pathlib import Path

import pytest
from driftwatch_core.errors import ErrorCode
from driftwatch_core.settings import (
    ENV_PREFIX,
    ConfigurationError,
    Settings,
    load_settings,
    require_secrets,
)
from driftwatch_core.validation import validate_json_text
from pydantic import ValidationError

EXAMPLE = Path(__file__).parents[2] / ".env.example"
NAMES = [f"{ENV_PREFIX}{field}".upper() for field in Settings.model_fields]
# A password accepts any text of 16 characters or more, so the generic invalid-value tests and the
# example file (which holds no secret) leave these out. Their own tests are at the end.
SECRET_NAMES = [
    "DRIFTWATCH_REDIS_PASSWORD",
    "DRIFTWATCH_DATABASE_OWNER_PASSWORD",
    "DRIFTWATCH_DATABASE_PASSWORD",
    "DRIFTWATCH_SAMPLE_API_TOKEN",
]
PLAIN_NAMES = [name for name in NAMES if name not in SECRET_NAMES]
# A bare word is a valid value for these, so only the templates that break the pattern apply.
WORD_NAMES = {
    f"{ENV_PREFIX}{field}".upper()
    for field in (
        "redis_host",
        "database_host",
        "database_name",
        "database_owner_user",
        "database_user",
        "stream_prefix",
        "judge_model",
        "api_host",
        "chat_model",
        "embedding_model",
        "sample_project_id",
    )
}
TEMPLATES = ["{}", '["{}!"]', '["{}', '{{"{}": 1}}']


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
        "redis_host": "127.0.0.1",
        "redis_port": 6379,
        "redis_password": None,
        "database_host": "127.0.0.1",
        "database_port": 5432,
        "database_name": "driftwatch",
        "database_owner_user": "driftwatch",
        "database_owner_password": None,
        "database_user": "driftwatch_app",
        "database_password": None,
        "redis_fsync_wait": "off",
        "auth_mode": "token",
        "project_token_hashes": {},
        "max_body_bytes": 1_048_576,
        "max_batch_events": 50,
        "max_event_bytes": 262_144,
        "rate_limit_events_per_second": 500,
        "stream_prefix": "driftwatch:v1",
        "stream_max_entries": 100_000,
        "worker_max_attempts": 5,
        "retry_backoff_base_ms": 1000,
        "retry_backoff_cap_ms": 30_000,
        "pending_idle_ms": 30_000,
        "outage_probe_interval_ms": 5000,
        "worker_batch_size": 100,
        "api_host": "127.0.0.1",
        "api_port": 8000,
        "worker_metrics_port": 9101,
        "detector_interval_s": 30,
        "detector_metrics_port": 9102,
        "content_retention_days": 30,
        "model_provider": "stub",
        "ollama_url": "http://127.0.0.1:11434",
        "chat_model": "qwen2.5:1.5b",
        "embedding_model": "nomic-embed-text:v1.5",
        "model_timeout_ms": 120_000,
        "model_context_tokens": 4096,
        "model_max_output_tokens": 512,
        "judge_model": "none",
        "judge_timeout_ms": 120_000,
        "judge_context_tokens": 8192,
        "eval_max_claims": 20,
        "chunk_max_chars": 1200,
        "chunk_overlap_chars": 150,
        "retrieval_top_k": 4,
        "retrieval_min_similarity_percent": 0,
        "sample_project_id": "sample-rag",
        "sample_api_url": "http://127.0.0.1:8000",
        "sample_api_token": None,
        "sample_port": 8100,
        "trace_export": "off",
        "otlp_url": "http://127.0.0.1:4318",
        "query_rate_limit_per_second": 20,
        "query_timeout_ms": 3000,
        "trace_ui_url": "none",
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


@pytest.mark.parametrize(
    ("name", "template"),
    [
        (name, template)
        for name in [*PLAIN_NAMES, "DRIFTWATCH_UNKNOWN"]
        for template in TEMPLATES
        if not (name in WORD_NAMES and template == "{}")
    ],
)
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
    assert names == PLAIN_NAMES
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


# Phase 2 settings (ADR-0018 D21): limits, queue, database, authentication and the worker.

WHOLE_NUMBERS = [
    # name, lowest accepted, highest accepted
    ("redis_port", 1, 65535),
    ("database_port", 1, 65535),
    ("max_body_bytes", 1024, 16_777_216),
    ("max_batch_events", 1, 1000),
    ("max_event_bytes", 1024, 16_777_216),
    ("rate_limit_events_per_second", 1, 1_000_000),
    ("stream_max_entries", 1, 10_000_000),
    ("worker_max_attempts", 1, 100),
    ("retry_backoff_base_ms", 1, 60_000),
    ("retry_backoff_cap_ms", 1, 600_000),
    ("pending_idle_ms", 100, 3_600_000),
    ("outage_probe_interval_ms", 100, 600_000),
    ("worker_batch_size", 1, 1000),
    ("api_port", 1, 65535),
    ("worker_metrics_port", 1, 65535),
    ("detector_interval_s", 1, 60),
    ("detector_metrics_port", 1, 65535),
    ("content_retention_days", 1, 3650),
    ("model_timeout_ms", 100, 600_000),
    ("model_context_tokens", 512, 131_072),
    ("model_max_output_tokens", 1, 8192),
    ("judge_timeout_ms", 1000, 600_000),
    ("judge_context_tokens", 2048, 32_768),
    ("eval_max_claims", 1, 100),
    ("chunk_max_chars", 200, 8000),
    ("chunk_overlap_chars", 0, 2000),
    ("retrieval_top_k", 1, 20),
    ("retrieval_min_similarity_percent", 0, 100),
    ("sample_port", 1, 65535),
    ("query_rate_limit_per_second", 1, 1000),
    ("query_timeout_ms", 100, 30_000),
]
BOUND_CASES = [
    (name, value)
    for name, low, high in WHOLE_NUMBERS
    for value in (low, high)
    # The event limit may not exceed the body limit, and the cap may not be below the base.
    if (name, value) not in {("max_event_bytes", 16_777_216), ("retry_backoff_cap_ms", 1)}
]


def _set(monkeypatch: pytest.MonkeyPatch, **values: object) -> None:
    for field, value in values.items():
        monkeypatch.setenv(f"{ENV_PREFIX}{field}".upper(), str(value))


@pytest.mark.parametrize(("field", "value"), BOUND_CASES)
def test_a_limit_accepts_its_boundaries(
    field: str, value: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set(monkeypatch, **{field: value})
    # A larger body limit keeps max_event_bytes below it when the event limit is the one set.
    if field == "max_event_bytes":
        _set(monkeypatch, max_body_bytes=16_777_216)
    # The overlap may be at most half a chunk; the lowest chunk size needs a smaller overlap.
    if field == "chunk_overlap_chars":
        _set(monkeypatch, chunk_max_chars=8000)
    if field == "chunk_max_chars":
        _set(monkeypatch, chunk_overlap_chars=100)
    # A rate of 1 is only valid with a batch limit of 1: a full batch must be able to pass.
    if field == "rate_limit_events_per_second":
        _set(monkeypatch, max_batch_events=1)
    assert getattr(load_settings(), field) == value


def test_a_full_batch_must_fit_the_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, max_batch_events=50, rate_limit_events_per_second=49)
    with pytest.raises(ConfigurationError) as raised:
        load_settings()
    assert "DRIFTWATCH_RATE_LIMIT_EVENTS_PER_SECOND" in str(raised.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        *[(name, low - 1) for name, low, _ in WHOLE_NUMBERS],
        *[(name, high + 1) for name, _, high in WHOLE_NUMBERS],
    ],
)
def test_a_limit_rejects_values_outside_its_range(
    field: str, value: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set(monkeypatch, **{field: value})
    problems = _problems()
    assert f"{ENV_PREFIX}{field}".upper() in problems


@pytest.mark.parametrize(
    "text", ["12a", "1.5", "-1", "+5", " 5", "5 ", "1e3", "true", "\u0663", "\uff15"]
)  # Arabic-Indic and fullwidth digits
@pytest.mark.parametrize("field", ["redis_port", "max_body_bytes", "worker_batch_size"])
def test_a_whole_number_must_be_digits_only(
    field: str, text: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set(monkeypatch, **{field: text})
    problems = _problems()
    assert list(problems) == [f"{ENV_PREFIX}{field}".upper()]
    assert text not in problems[f"{ENV_PREFIX}{field}".upper()]


def test_an_event_may_not_be_larger_than_the_body(monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, max_body_bytes=2048, max_event_bytes=2049)
    assert list(_problems()) == ["DRIFTWATCH_MAX_EVENT_BYTES"]
    _set(monkeypatch, max_event_bytes=2048)
    assert load_settings().max_event_bytes == 2048


def test_the_backoff_cap_may_not_be_below_the_base(monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, retry_backoff_base_ms=500, retry_backoff_cap_ms=499)
    assert list(_problems()) == ["DRIFTWATCH_RETRY_BACKOFF_CAP_MS"]
    _set(monkeypatch, retry_backoff_cap_ms=500)
    assert load_settings().retry_backoff_cap_ms == 500


def test_authentication_cannot_be_disabled_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, environment="production", auth_mode="disabled")
    assert list(_problems()) == ["DRIFTWATCH_AUTH_MODE"]
    for environment in ("development", "test"):
        _set(monkeypatch, environment=environment, auth_mode="disabled")
        assert load_settings().auth_mode == "disabled"
    _set(monkeypatch, environment="production", auth_mode="token")
    assert load_settings().auth_mode == "token"


@pytest.mark.parametrize("value", ["", "none", "Token", "off", "true"])
def test_an_unknown_auth_mode_stops_startup(value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, auth_mode=value)
    assert "DRIFTWATCH_AUTH_MODE" in _problems()


GOOD_HASH = "a" * 64


def test_token_hashes_are_a_json_object_of_project_to_hash(monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, project_token_hashes=json.dumps({"project-a": GOOD_HASH, "b": "0" * 64}))
    assert load_settings().project_token_hashes == {"project-a": GOOD_HASH, "b": "0" * 64}


@pytest.mark.parametrize(
    "text",
    [
        "[]",
        '["project-a"]',
        "null",
        "7",
        "{",
        '{"project-a": 1}',
        '{"project-a": null}',
        json.dumps({"project-a": "A" * 64}),  # upper-case hexadecimal
        json.dumps({"project-a": "a" * 63}),
        json.dumps({"project-a": "a" * 65}),
        json.dumps({"project-a": "g" * 64}),
        json.dumps({"project a": GOOD_HASH}),  # not an identifier
        json.dumps({"": GOOD_HASH}),
    ],
)
def test_bad_token_hashes_stop_startup_without_quoting_them(
    text: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set(monkeypatch, project_token_hashes=text)
    problems = _problems()
    assert list(problems) == ["DRIFTWATCH_PROJECT_TOKEN_HASHES"]
    assert GOOD_HASH not in problems["DRIFTWATCH_PROJECT_TOKEN_HASHES"]


@pytest.mark.parametrize(
    ("field", "text"),
    [
        (field, text)
        for field in sorted(name.removeprefix(ENV_PREFIX).lower() for name in WORD_NAMES)
        for text in ["a b", "a/b", "a'b", 'a"b', "a;b", "a\\b", "é", "x" * 300]
        # A model tag may hold a slash, as in library/phi4-mini.
        if not (text == "a/b" and field in {"chat_model", "embedding_model", "judge_model"})
    ],
)
def test_names_and_hosts_reject_odd_characters(
    field: str, text: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set(monkeypatch, **{field: text})
    assert f"{ENV_PREFIX}{field}".upper() in _problems()


@pytest.mark.parametrize("field", ["database_name", "database_user"])
def test_a_database_name_must_start_with_a_letter(
    field: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set(monkeypatch, **{field: "1abc"})
    assert f"{ENV_PREFIX}{field}".upper() in _problems()


@pytest.mark.parametrize("field", ["redis_password", "database_password", "sample_api_token"])
def test_a_secret_is_masked_everywhere_and_too_short_ones_stop_startup(
    field: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "s" + secrets.token_hex(12)
    _set(monkeypatch, **{field: secret})
    settings = load_settings()
    value = getattr(settings, field)
    assert value.get_secret_value() == secret
    shown = " ".join(
        [
            repr(settings),
            str(settings),
            str(settings.model_dump()),
            settings.model_dump_json(),
            repr(value),
        ]
    )
    assert secret not in shown
    short = "x" * 15
    _set(monkeypatch, **{field: short})
    problems = _problems()
    assert list(problems) == [f"{ENV_PREFIX}{field}".upper()]
    assert short not in problems[f"{ENV_PREFIX}{field}".upper()]


def test_a_secret_never_appears_in_a_configuration_error(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "s" + secrets.token_hex(12)
    _set(monkeypatch, redis_password=secret, redis_port="not-a-number")
    with pytest.raises(ConfigurationError) as caught:
        load_settings()
    error = caught.value
    assert secret not in "".join(traceback.format_exception(error)) + repr(error)


def test_required_secrets_are_checked_by_name_only(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = load_settings()
    with pytest.raises(ConfigurationError) as caught:
        require_secrets(settings, "redis_password", "database_password")
    assert dict(caught.value.problems) == {
        "DRIFTWATCH_REDIS_PASSWORD": "is required",
        "DRIFTWATCH_DATABASE_PASSWORD": "is required",
    }
    _set(monkeypatch, redis_password="r" * 16)
    with pytest.raises(ConfigurationError) as only_database:
        require_secrets(load_settings(), "redis_password", "database_password")
    assert list(dict(only_database.value.problems)) == ["DRIFTWATCH_DATABASE_PASSWORD"]
    _set(monkeypatch, database_password="d" * 16)
    require_secrets(load_settings(), "redis_password", "database_password")


@pytest.mark.parametrize("name", SECRET_NAMES)
def test_an_empty_secret_stops_startup(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(name, "")
    assert name in _problems()


def test_the_application_is_not_the_owner_of_the_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """Audit finding F1: the services had the role that owns the tables (P6-D26)."""
    assert Settings().database_user != Settings().database_owner_user
    _set(monkeypatch, database_user="same_name", database_owner_user="same_name")
    problems = _problems()
    assert list(problems) == ["DRIFTWATCH_DATABASE_USER"]
    assert "same_name" not in str(problems)


def test_the_two_database_passwords_differ(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "p" + secrets.token_hex(12)
    _set(monkeypatch, database_password=secret, database_owner_password=secret)
    problems = _problems()
    assert list(problems) == ["DRIFTWATCH_DATABASE_PASSWORD"]
    assert secret not in str(problems)
    _set(monkeypatch, database_owner_password="s" * 15)
    assert list(_problems()) == ["DRIFTWATCH_DATABASE_OWNER_PASSWORD"]


def test_the_example_file_never_holds_a_secret() -> None:
    text = EXAMPLE.read_text(encoding="utf-8")
    for line in text.splitlines():
        if not line.startswith("#"):
            assert "PASSWORD" not in line.upper()
            assert "API_TOKEN" not in line.upper()
    assert all(f"{name}=" not in text for name in SECRET_NAMES)


@pytest.mark.parametrize("value", ["off", "local"])
def test_the_fsync_wait_values(value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, redis_fsync_wait=value)
    assert load_settings().redis_fsync_wait == value


def test_an_unknown_fsync_wait_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, redis_fsync_wait="always")
    with pytest.raises(ConfigurationError) as raised:
        load_settings()
    assert "DRIFTWATCH_REDIS_FSYNC_WAIT" in str(raised.value)


# Phase 3 settings (ADR-0019).


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:11434",
        "http://localhost:11434",
        "http://[::1]:11434",
        "http://host.docker.internal:11434",
    ],
)
def test_ollama_may_be_on_this_machine(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, ollama_url=url)
    assert load_settings().ollama_url == url


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com:11434",
        "https://127.0.0.1:11434",
        "http://127.0.0.1.example.com:11434",
        "http://localhost.example.com",
        "http://127.0.0.1:11434@example.com",
        "http://user@127.0.0.1:11434",
        "http://127.0.0.1:11434/path",
        "http://10.0.0.5:11434",
        "127.0.0.1:11434",
        "",
    ],
)
def test_ollama_anywhere_else_stops_startup(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Prompts go to this address, so it must not be able to name another machine (D4)."""
    _set(monkeypatch, ollama_url=url)
    problems = _problems()
    assert list(problems) == ["DRIFTWATCH_OLLAMA_URL"]
    assert not url or url not in problems["DRIFTWATCH_OLLAMA_URL"]


@pytest.mark.parametrize("field", ["sample_api_url", "otlp_url", "trace_ui_url"])
@pytest.mark.parametrize("url", ["ftp://api", "http://a b", "http://api/x", "http://u:p@api", ""])
def test_a_service_address_is_a_plain_http_origin(
    field: str, url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set(monkeypatch, **{field: url})
    assert list(_problems()) == [f"{ENV_PREFIX}{field}".upper()]


@pytest.mark.parametrize("url", ["none", "http://127.0.0.1:16686", "http://jaeger"])
def test_the_trace_viewer_is_an_origin_or_none(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, trace_ui_url=url)
    assert load_settings().trace_ui_url == url


@pytest.mark.parametrize("url", ["None", "off", "none\n", "javascript:alert(1)", "http://a/?q=b"])
def test_any_other_trace_viewer_stops_startup(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, trace_ui_url=url)
    assert list(_problems()) == ["DRIFTWATCH_TRACE_UI_URL"]


@pytest.mark.parametrize("tag", ["granite4:3b", "library/phi4-mini", "a", "m" * 128])
def test_a_model_tag_is_accepted(tag: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, chat_model=tag)
    assert load_settings().chat_model == tag


@pytest.mark.parametrize("tag", ["", " a", "a b", "-a", "a\n", "m" * 129, "a;b"])
def test_an_odd_model_tag_is_refused(tag: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, chat_model=tag)
    assert "DRIFTWATCH_CHAT_MODEL" in _problems()


def test_the_overlap_may_be_half_a_chunk_at_most(monkeypatch: pytest.MonkeyPatch) -> None:
    _set(monkeypatch, chunk_max_chars=400, chunk_overlap_chars=200)
    assert load_settings().chunk_overlap_chars == 200
    _set(monkeypatch, chunk_overlap_chars=201)
    assert list(_problems()) == ["DRIFTWATCH_CHUNK_OVERLAP_CHARS"]
