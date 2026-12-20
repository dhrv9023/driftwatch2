"""Logging: shape, redaction, exceptions and standard-library routing."""

import json
import logging
import re
import secrets
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
import structlog
from driftwatch_core.log_config import (
    REDACTED,
    REDACTED_KEY_PARTS,
    REDACTED_KEYS,
    configure_logging,
)
from driftwatch_core.settings import LogFormat, Settings
from driftwatch_core.validation import validate_json_text

type Capture = pytest.CaptureFixture[str]


@pytest.fixture(autouse=True)
def _restore_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)
    structlog.reset_defaults()
    structlog.contextvars.clear_contextvars()


def _canary() -> str:
    return "canary" + secrets.token_hex(12)


def _lines(capsys: Capture) -> list[dict[str, Any]]:
    captured = capsys.readouterr()
    assert captured.err == ""
    return [json.loads(line) for line in captured.out.splitlines()]


def test_json_output_shape(capsys: Capture) -> None:
    configure_logging(Settings())
    structlog.get_logger("driftwatch.test").info("started", count=2)
    logging.getLogger("library").warning("slow %s", "query")
    first, second = _lines(capsys)
    for line in (first, second):
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z", line.pop("timestamp"))
    assert first == {
        "level": "info",
        "logger": "driftwatch.test",
        "event": "started",
        "count": 2,
    }
    assert second == {"level": "warning", "logger": "library", "event": "slow query"}


def test_each_record_is_one_line_of_valid_json(capsys: Capture) -> None:
    configure_logging(Settings())
    structlog.get_logger("t").info("a\nb", value=float("nan"), text="c\r\nd\u2028")
    (line,) = capsys.readouterr().out.splitlines()

    def _reject(constant: str) -> None:
        raise AssertionError(constant)

    assert json.loads(line, parse_constant=_reject)["value"] == "nan"


def test_console_format(capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings(log_format="console"))
    structlog.get_logger("driftwatch.test").info("started", count=2, password=canary)
    out = capsys.readouterr().out
    assert "started" in out
    assert "count=2" in out
    assert "driftwatch.test" in out
    assert canary not in out


def test_configuring_twice_does_not_duplicate_output(capsys: Capture) -> None:
    logger = structlog.get_logger("early")
    for _ in range(3):
        configure_logging(Settings())
    assert len(logging.getLogger().handlers) == 1
    logger.info("one")
    logging.getLogger("library").info("two")
    assert [line["event"] for line in _lines(capsys)] == ["one", "two"]


def test_a_second_call_applies_the_new_settings(capsys: Capture) -> None:
    logger = structlog.get_logger("early")
    configure_logging(Settings())
    logger.info("first")
    configure_logging(Settings(log_level="ERROR"))
    logger.info("hidden")
    logging.getLogger("library").warning("hidden")
    logger.error("second")
    assert [line["event"] for line in _lines(capsys)] == ["first", "second"]


def test_existing_root_handlers_cannot_bypass_redaction(capsys: Capture) -> None:
    logging.getLogger().addHandler(logging.StreamHandler())
    configure_logging(Settings())
    logging.getLogger("library").warning("once")
    assert [line["event"] for line in _lines(capsys)] == ["once"]


def test_bound_correlation_ids_reach_both_kinds_of_logger(capsys: Capture) -> None:
    configure_logging(Settings())
    with structlog.contextvars.bound_contextvars(request_id="req-1", trace_id="ab"):
        structlog.get_logger("t").info("one")
        logging.getLogger("library").info("two")
    structlog.get_logger("t").info("three")
    one, two, three = _lines(capsys)
    assert (one["request_id"], one["trace_id"]) == ("req-1", "ab")
    assert (two["request_id"], two["trace_id"]) == ("req-1", "ab")
    assert "request_id" not in three


def test_the_denylist_is_the_approved_one() -> None:
    assert {
        "input_text",
        "output_text",
        "retrieved_passages",
        "documents",
        "content",
    } == REDACTED_KEYS
    assert set(REDACTED_KEY_PARTS) == {
        "password",
        "secret",
        "token",
        "api_key",
        "apikey",
        "authorization",
        "credential",
    }


DENIED = [
    "input_text",
    "output_text",
    "retrieved_passages",
    "documents",
    "content",
    "Content",
    "password",
    "DB_PASSWORD",
    "client_secret",
    "access_token",
    "input_tokens",
    "X_API_KEY",
    "OpenApiKey",
    "Authorization",
    "aws_credentials",
]


@pytest.mark.parametrize("key", DENIED)
def test_denied_keys_are_redacted_at_any_depth(key: str, capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings())
    nested = {"list": [{"ok": 1, key: canary}, ({key: [canary]},)], "map": {"deep": {key: canary}}}
    structlog.get_logger("t").info("x", **{key: {"inner": canary}}, data=nested)
    logging.getLogger("library").info("x", extra={key: canary, "data": nested})
    out = capsys.readouterr().out
    assert canary not in out
    for line in map(json.loads, out.splitlines()):
        assert line[key] == REDACTED
        assert line["data"] == {
            "list": [{"ok": 1, key: REDACTED}, [{key: REDACTED}]],
            "map": {"deep": {key: REDACTED}},
        }


def test_bound_and_context_values_are_redacted(capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings())
    with structlog.contextvars.bound_contextvars(session_token=canary):
        structlog.get_logger("t").bind(password=canary).info("x")
    (line,) = _lines(capsys)
    assert (line["session_token"], line["password"]) == (REDACTED, REDACTED)


def test_similar_but_allowed_keys_are_kept(capsys: Capture) -> None:
    configure_logging(Settings())
    structlog.get_logger("t").info("x", content_type="json", document_count=3, author="a")
    (line,) = _lines(capsys)
    assert (line["content_type"], line["document_count"], line["author"]) == ("json", 3, "a")


def test_the_caller_s_data_is_not_modified(capsys: Capture) -> None:
    configure_logging(Settings())
    data = {"password": "x", "list": [{"token": "y"}]}
    structlog.get_logger("t").info("x", data=data)
    assert data == {"password": "x", "list": [{"token": "y"}]}
    assert _lines(capsys)[0]["data"]["password"] == REDACTED


@dataclass
class _Holder:
    text: str


@pytest.mark.parametrize("log_format", ["json", "console"])
def test_unusual_values_neither_crash_nor_leak(log_format: LogFormat, capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    cyclic: dict[str, Any] = {}
    cyclic["self"] = cyclic
    structlog.get_logger("t").info(
        "x",
        data={
            1: "int key",
            None: "none key",
            b"password": canary,
            ("password", canary): canary,
            "bytes": canary.encode(),
            "object": _Holder(canary),
            "settings": Settings(capture_allowlist=frozenset({canary})),
            "set": {1},
        },
        cyclic=cyclic,
    )
    captured = capsys.readouterr()
    assert captured.err == ""
    assert canary not in captured.out
    if log_format == "json":
        assert json.loads(captured.out)["data"] == {
            "1": "int key",
            "None": "none key",
            "<bytes>": REDACTED,
            "<tuple>": REDACTED,
            "bytes": "<bytes>",
            "object": "<_Holder>",
            "settings": "<Settings>",
            "set": [1],
        }


def _fail(message: str, in_a_local: str) -> None:
    held = [in_a_local]
    raise ValueError(message, len(held))


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
def test_exceptions_show_type_and_frames_but_no_locals_or_message(
    log_format: LogFormat, kind: str, capsys: Capture
) -> None:
    in_message, in_local, in_note = _canary(), _canary(), _canary()
    configure_logging(Settings(log_format=log_format))
    logger: Any = structlog.get_logger("t") if kind == "structlog" else logging.getLogger("t")
    try:
        try:
            _fail(in_message, in_local)
        except ValueError as error:
            error.add_note(in_note)
            raise RuntimeError(in_message) from error
    except RuntimeError:
        logger.exception("failed", stack_info=True)
    captured = capsys.readouterr()
    assert captured.err == ""
    for canary in (in_message, in_local, in_note):
        assert canary not in captured.out
    for expected in ("RuntimeError", "ValueError", "_fail", "test_log_config.py"):
        assert expected in captured.out
    if log_format == "json":
        outer, cause = json.loads(captured.out)["exception"]
        assert (outer["type"], cause["type"]) == ("RuntimeError", "ValueError")
        assert set(cause["frames"][-1]) == {"file", "line", "function"}
        assert cause["frames"][-1]["function"] == "_fail"


def test_an_exception_object_and_a_group_are_described(capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings())
    group = ExceptionGroup(canary, [ValueError(canary), KeyError(canary)])
    structlog.get_logger("t").error("failed", exc_info=group)
    (line,) = _lines(capsys)
    assert canary not in json.dumps(line)
    assert [item["type"] for item in line["exception"][0]["group"]] == ["ValueError", "KeyError"]


def test_exception_without_an_active_exception_is_harmless(capsys: Capture) -> None:
    configure_logging(Settings())
    structlog.get_logger("t").exception("nothing raised")
    assert "exception" not in _lines(capsys)[0]


def test_a_record_that_cannot_be_written_does_not_print_its_arguments(capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings())
    logging.getLogger("library").info("%d", canary)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "log record could not be written: TypeError\n"


def test_a_validation_result_logs_code_and_path_only(capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings())
    result = validate_json_text(json.dumps({"operation": canary.upper(), canary: canary}))
    errors = [{"code": issue.code, "path": issue.path} for issue in result.errors]
    structlog.get_logger("t").warning("event_rejected", errors=errors, result=result)
    (line,) = _lines(capsys)
    assert canary not in json.dumps(line).lower()
    assert {"code": "unknown_field", "path": ""} in line["errors"]
    assert {"code": "invalid_value", "path": "/operation"} in line["errors"]
    assert all(set(error) == {"code", "path"} for error in line["errors"])
    assert line["result"] == "<ValidationResult>"
