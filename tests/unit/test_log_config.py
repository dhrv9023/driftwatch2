"""Logging: shape, redaction, exceptions and standard-library routing."""

import getpass
import io
import json
import logging
import re
import runpy
import secrets
import tempfile
from collections import namedtuple
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest
import structlog
from driftwatch_core import log_config
from driftwatch_core.events import Content
from driftwatch_core.log_config import (
    REDACTED,
    REDACTED_KEY_PARTS,
    REDACTED_KEYS,
    configure_logging,
)
from driftwatch_core.settings import LogFormat, Settings
from driftwatch_core.validation import load_event_schema, validate_json_text
from jsonschema import Draft202012Validator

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
        "prompt",
        "completion",
        "messages",
        "message_content",
        "page_content",
    } == REDACTED_KEYS
    assert set(REDACTED_KEY_PARTS) == {
        "password",
        "passwd",
        "pwd",
        "passphrase",
        "secret",
        "token",
        "api_key",
        "apikey",
        "private_key",
        "access_key",
        "authorization",
        "bearer",
        "credential",
        "cookie",
        "session_id",
        "sessionid",
        "dsn",
        "connection_string",
        "database_url",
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
    "session_tokens",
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
    assert canary not in captured.out + captured.err
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "event": "log_record_failed",
        "level": "info",
        "logger": "library",
        "error_type": "TypeError",
    }


class _BrokenStream(io.StringIO):
    def write(self, text: str) -> int:
        raise OSError(text)


def test_a_failed_write_reports_only_the_error_type(capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings())
    handler = logging.getLogger().handlers[0]
    assert isinstance(handler, logging.StreamHandler)
    handler.setStream(_BrokenStream())
    logging.getLogger("library").info("x %s", canary)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "log record could not be written: OSError\n"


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


# Named tuples (F1).

_Creds = namedtuple("_Creds", "user password content")


@pytest.mark.parametrize("log_format", ["json", "console"])
def test_named_tuples_are_redacted_by_field_name(log_format: LogFormat, capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    creds = _Creds("u", canary, canary)
    structlog.get_logger("t").info("x", creds=creds, nested=[{"a": creds}])
    logging.getLogger("library").info("x", extra={"creds": creds})
    logging.getLogger("library").info("x %s", creds)
    structlog.get_logger("t").info("x %s", creds)
    captured = capsys.readouterr()
    assert captured.err == ""
    assert canary not in captured.out
    assert captured.out.count(REDACTED) >= 8


# Arguments that are formatted into the message (F2).


class _Loud:
    def __init__(self, text: str) -> None:
        self.text = text

    def __repr__(self) -> str:
        return self.text


ARGUMENT_FORMS = {
    "positional dict": lambda log, c: log.info("p %s", {"password": c}),
    "two positional": lambda log, c: log.info("p %s %s", [{"token": c}], ({"content": c},)),
    "named mapping": lambda log, c: log.info("p %(password)s", {"password": c}),
    "dict message": lambda log, c: log.info({"password": c}),
    "content object": lambda log, c: log.info("v %s", Content(input_text=c)),
    "object message": lambda log, c: log.info(_Loud(c)),
    "exception argument": lambda log, c: log.info("failed %s", ValueError(c)),
}


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
@pytest.mark.parametrize("form", ARGUMENT_FORMS)
def test_arguments_are_cleaned_before_formatting(
    form: str, kind: str, log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    logger: Any = structlog.get_logger("t") if kind == "structlog" else logging.getLogger("t")
    ARGUMENT_FORMS[form](logger, canary)
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out
    assert canary not in captured.out
    assert "log_record_failed" not in captured.out


@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
def test_plain_arguments_still_format_and_data_is_unchanged(kind: str, capsys: Capture) -> None:
    configure_logging(Settings())
    logger: Any = structlog.get_logger("t") if kind == "structlog" else logging.getLogger("t")
    data = {"password": "x"}
    logger.info("%s %d %.1f %s", "a", 2, 3.0, data)
    assert data == {"password": "x"}
    assert _lines(capsys)[0]["event"] == f"a 2 3.0 {{'password': '{REDACTED}'}}"


# stack_info (F4).


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
def test_stack_info_adds_no_stack_and_no_source_line(
    log_format: LogFormat, kind: str, capsys: Capture
) -> None:
    configure_logging(Settings(log_format=log_format))
    logger: Any = structlog.get_logger("t") if kind == "structlog" else logging.getLogger("t")
    logger.info("x", stack_info=True)  # SOURCE-LINE-MARKER
    out = capsys.readouterr().out
    assert out
    for forbidden in ("stack_info", "Stack (most recent call last)", "SOURCE-LINE" + "-MARKER"):
        assert forbidden not in out


# Key names (F6).

NEW_KEYS = [
    *("passwd", "DB-Passwd", "pwd", "Db-Pwd", "passphrase", "X-PassPhrase"),
    *("private_key", "Private-Key", "access_key", "AWS-Access-Key"),
    *("cookie", "Set-Cookie", "session_id", "Session-Id", "sessionid", "X-SessionID"),
    *("bearer", "X-Bearer", "dsn", "Sentry-DSN", "connection_string", "Connection-String"),
    *("database_url", "Database-URL", "X-API-Key", "api-key"),
    *("prompt", "PROMPT", "completion", "Completion", "messages", "Messages"),
    *("message_content", "Message-Content", "page_content", "Page-Content"),
]


@pytest.mark.parametrize("key", NEW_KEYS)
def test_added_key_names_are_redacted_at_depth(key: str, capsys: Capture) -> None:
    canary = _canary()
    configure_logging(Settings())
    structlog.get_logger("t").info("x", data={"list": [{key: canary}]}, **{key: canary})
    out = capsys.readouterr().out
    assert canary not in out
    assert json.loads(out)["data"] == {"list": [{key: REDACTED}]}


def test_keys_left_out_on_purpose_are_kept(capsys: Capture) -> None:
    configure_logging(Settings())
    kept = dict.fromkeys(("text", "query", "input", "output", "response", "prompt_id"), "v")
    structlog.get_logger("t").info("x", data=kept)
    assert _lines(capsys)[0]["data"] == kept


# Logging never raises (F15).

BAD_CALLS: dict[str, tuple[Callable[[Any, str], None], str]] = {
    "wrong type": (lambda log, c: log.info("n %d", c), "TypeError"),
    "too few": (lambda log, c: log.info("n %s %s", c), "TypeError"),
    "missing name": (lambda log, c: log.info("%(absent)s", {"present": c}), "KeyError"),
    "huge integer argument": (lambda log, c: log.info("n %d", 10**5000), "ValueError"),
}


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
@pytest.mark.parametrize("call", BAD_CALLS)
def test_a_bad_format_gives_a_fixed_record(
    call: str, kind: str, log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    logger: Any = structlog.get_logger("t") if kind == "structlog" else logging.getLogger("t")
    act, error_type = BAD_CALLS[call]
    act(logger, canary)
    captured = capsys.readouterr()
    assert captured.err == ""
    assert canary not in captured.out
    for expected in ("log_record_failed", error_type, "info"):
        assert expected in captured.out
    if log_format == "json":
        assert set(json.loads(captured.out)) == {"event", "level", "logger", "error_type"}


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
def test_a_huge_integer_field_gives_a_fixed_record(
    kind: str, log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    if kind == "structlog":
        structlog.get_logger("t").info("x", n=10**5000, note=canary)
    else:
        logging.getLogger("t").info("x", extra={"n": 10**5000, "note": canary})
    captured = capsys.readouterr()
    assert captured.err == ""
    assert canary not in captured.out
    assert "log_record_failed" in captured.out
    assert "ValueError" in captured.out


# Bounded output (F16).


@pytest.mark.parametrize("keys", [2, 3, 4, 20])
def test_self_references_give_small_output(keys: int, capsys: Capture) -> None:
    ceiling = 2_000  # Bytes for one record.
    configure_logging(Settings())
    data: dict[str, Any] = {}
    for index in range(keys):
        data[f"k{index}"] = data
    structlog.get_logger("t").info("x", data=data)
    out = capsys.readouterr().out
    assert len(out) < ceiling
    assert set(json.loads(out)["data"].values()) == {"[cycle]"}


def test_a_shared_container_is_not_called_a_cycle(capsys: Capture) -> None:
    configure_logging(Settings())
    shared = [1]
    structlog.get_logger("t").info("x", data=[shared, shared])
    assert _lines(capsys)[0]["data"] == [[1], [1]]


def test_containers_are_capped_at_100_items(capsys: Capture) -> None:
    configure_logging(Settings())
    structlog.get_logger("t").info("x", a=list(range(500)), b={str(i): i for i in range(500)})
    (line,) = _lines(capsys)
    assert line["a"] == [*range(100), "[truncated]"]
    assert len(line["b"]) == 101
    assert line["b"]["[truncated]"] == "[truncated]"


def test_the_record_has_a_total_budget(capsys: Capture) -> None:
    configure_logging(Settings())
    wide = [[[0] * 100 for _ in range(100)] for _ in range(100)]  # One million values.
    structlog.get_logger("t").info("x", data=wide)
    out = capsys.readouterr().out
    assert len(out) < 250_000
    assert "[truncated]" in out
    line = json.loads(out)
    assert (line["event"], line["level"], line["logger"]) == ("x", "info", "t")


# Traceback frame paths (R1).


def _raise_in_project() -> None:
    load_event_schema("9.9")


def _raise_in_third_party() -> None:
    Draft202012Validator.check_schema({"type": 1})


def _raise_in_stdlib() -> None:
    json.loads("{")


def _forbidden_in_paths() -> list[str]:
    repository = Path(__file__).resolve().parents[2]
    values = [getpass.getuser(), tempfile.gettempdir(), str(repository), repository.as_posix()]
    values.append(str(Path.home()))
    return [form.lower() for value in values for form in (value, json.dumps(value)[1:-1])]


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize(
    ("action", "expected"),
    [
        (_raise_in_project, "packages/core/src/driftwatch_core/validation.py"),
        (_raise_in_third_party, "site-packages/jsonschema/"),
        (_raise_in_stdlib, "json/decoder.py"),
    ],
)
def test_frame_paths_show_no_local_folders(
    action: Any, expected: str, log_format: LogFormat, capsys: Capture
) -> None:
    configure_logging(Settings(log_format=log_format))
    try:
        action()
    except Exception:
        structlog.get_logger("t").exception("failed")
    out = capsys.readouterr().out
    assert expected in out
    assert "tests/unit/test_log_config.py" in out
    for value in _forbidden_in_paths():
        assert value not in out.lower()
    if log_format == "json":
        for entry in json.loads(out)["exception"]:
            for frame in entry["frames"]:
                assert "\\" not in frame["file"]
                assert ":" not in frame["file"]
                assert not frame["file"].startswith("/")


def test_a_file_outside_every_known_folder_is_logged_by_name_only(
    tmp_path: Path, capsys: Capture
) -> None:
    source = tmp_path / "elsewhere.py"
    code = compile("raise RuntimeError", str(source), "exec")
    configure_logging(Settings())
    try:
        exec(code, {})  # noqa: S102
    except RuntimeError:
        structlog.get_logger("t").exception("failed")
    (line,) = _lines(capsys)
    assert line["exception"][0]["frames"][-1]["file"] == "elsewhere.py"


# Numbers as arguments (self-audit N1).

NUMBER_FORMS: list[tuple[str, tuple[Any, ...], str]] = [
    ("%8.2f|", (Decimal("3.5"),), "    3.50|"),
    ("%-8.3f|", (Fraction(1, 3),), "0.333   |"),
    ("%d and %05.1f", (Decimal(7), Fraction(5, 2)), "7 and 002.5"),
    ("%d %s", (True, complex(1, 2)), "1 (1+2j)"),
    ("list %s", ([Decimal("1.5")],), "list [Decimal('1.5')]"),
    (
        "%(cost).2f for %(share).1f",
        ({"cost": Decimal(2), "share": Fraction(1, 2)},),
        "2.00 for 0.5",
    ),
]


def _logger(kind: str) -> Any:
    return structlog.get_logger("t") if kind == "structlog" else logging.getLogger("t")


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
@pytest.mark.parametrize(("message", "args", "expected"), NUMBER_FORMS)
def test_number_arguments_format_as_themselves(
    message: str,
    args: tuple[Any, ...],
    expected: str,
    kind: str,
    log_format: LogFormat,
    capsys: Capture,
) -> None:
    configure_logging(Settings(log_format=log_format))
    _logger(kind).warning(message, *args)
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "log_record_failed" not in captured.out
    assert expected in captured.out


# A str subclass chooses what its text looks like (self-audit N2).


def _hidden(text: str) -> str:
    class Hidden(str):
        def __str__(self) -> str:
            return text

        def __mod__(self, args: object) -> str:
            return text

    return Hidden("shown")


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
def test_a_str_subclass_argument_is_written_as_its_own_characters(
    kind: str, log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    _logger(kind).warning("v %s", _hidden(canary))
    out = capsys.readouterr().out
    assert canary not in out
    assert "v shown" in out


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("args", [(), (1,)], ids=["alone", "with arguments"])
def test_a_str_subclass_event_is_written_as_its_own_characters(
    args: tuple[int, ...], log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    message = _hidden(canary) if not args else _hidden(canary).__class__("shown %d")
    structlog.get_logger("t").warning(message, *args)
    out = capsys.readouterr().out
    assert canary not in out
    assert "shown" in out


# Spellings of the listed names (self-audit N3).

SPELLINGS = [
    "privateKey",
    "accessKey",
    "apiKey",
    "secretKey",
    "connectionString",
    "databaseUrl",
    "sessionId",
    "authToken",
    "inputText",
    "outputText",
    "messageContent",
    "pageContent",
    "retrievedPassages",
    "Private-Key",
    "API.Key",
    "Connection String",
    "Message-Content",
    "PAGE_CONTENT",
    "database.URL",
]


@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
@pytest.mark.parametrize("key", SPELLINGS)
def test_every_spelling_of_a_listed_name_is_redacted_at_depth(
    key: str, kind: str, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings())
    data = {"list": [{"deeper": {key: canary}}]}
    if kind == "structlog":
        structlog.get_logger("t").info("x", data=data)
    else:
        logging.getLogger("t").info("x", extra={"data": data})
    out = capsys.readouterr().out
    assert canary not in out
    assert json.loads(out)["data"] == {"list": [{"deeper": {key: REDACTED}}]}


def test_ordinary_neighbours_are_not_redacted(capsys: Capture) -> None:
    configure_logging(Settings())
    names = ("text", "query", "input", "output", "response", "Input", "queryText", "inputSize")
    kept = dict.fromkeys((*names, "content_type", "documentCount", "author", "promptId"), "v")
    structlog.get_logger("t").info("x", data=kept)
    assert _lines(capsys)[0]["data"] == kept


# Which records are already cleaned (self-audit N4).

FORGED = [
    {"_logger": 1},
    {"_logger": 1, "_name": "info"},
    {"_driftwatch_cleaned": True},
    {"_record": 1},
]


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("extra", FORGED, ids=["logger", "logger and name", "attribute", "record"])
def test_a_caller_cannot_mark_a_record_as_cleaned(
    extra: dict[str, object], log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    logging.getLogger("t").warning("m %s", {"password": canary}, extra=extra)
    captured = capsys.readouterr()
    assert captured.err == ""
    assert canary not in captured.out
    assert REDACTED in captured.out
    assert "log_record_failed" not in captured.out


def test_only_standard_library_records_are_cleaned_by_the_handler(
    monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    cleaned: list[str] = []
    real = log_config._cleaned_record

    def spy(record: logging.LogRecord) -> logging.LogRecord:
        cleaned.append(record.name)
        return real(record)

    monkeypatch.setattr(log_config, "_cleaned_record", spy)
    configure_logging(Settings())
    structlog.get_logger("from-structlog").info("x")
    logging.getLogger("from-stdlib").info("x")
    assert cleaned == ["from-stdlib"]
    assert len(_lines(capsys)) == 2


# A caller's field named like the renderer's own (self-audit N5).


def _field_values(canary: str) -> list[object]:
    return ["boom", {"password": canary, "a": 1}, _Loud(canary), ValueError(canary), None, 7]


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
@pytest.mark.parametrize("name", ["exception", "stack"])
@pytest.mark.parametrize("index", range(6))
def test_a_caller_field_never_destroys_the_record(
    index: int, name: str, kind: str, log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    value = _field_values(canary)[index]
    if kind == "structlog":
        structlog.get_logger("t").warning("important", **{name: value})
    else:
        logging.getLogger("t").warning("important", extra={name: value})
    captured = capsys.readouterr()
    assert captured.err == ""
    assert canary not in captured.out
    assert "important" in captured.out
    assert "log_record_failed" not in captured.out
    if log_format == "json":
        assert name in json.loads(captured.out)
    else:
        assert f"{name}_field=" in captured.out


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
def test_a_real_exception_and_a_caller_field_are_both_kept(
    kind: str, log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    try:
        raise KeyError(canary)
    except KeyError:
        if kind == "structlog":
            structlog.get_logger("t").exception("important", exception="mine")
        else:
            logging.getLogger("t").exception("important", extra={"exception": "mine"})
    out = capsys.readouterr().out
    assert canary not in out
    assert "KeyError" in out
    assert "mine" in out
    if log_format == "json":
        line = json.loads(out)
        assert line["exception_field"] == "mine"
        assert line["exception"][0]["type"] == "KeyError"


# Bounds and formats that no test asserted (self-audit N6).


def test_data_deeper_than_ten_levels_is_cut_off(capsys: Capture) -> None:
    configure_logging(Settings())

    def nested(levels: int) -> object:
        value: object = "bottom"
        for _ in range(levels):
            value = [value]
        return value

    structlog.get_logger("t").info("x", kept=nested(10), cut=nested(11))
    (line,) = _lines(capsys)
    assert json.dumps(line["kept"]) == "[" * 10 + '"bottom"' + "]" * 10
    assert json.dumps(line["cut"]) == "[" * 10 + '"<nested too deeply>"' + "]" * 10


def _descend(levels: int) -> None:
    if levels:
        _descend(levels - 1)
    else:
        _raise_in_stdlib()


def test_a_traceback_keeps_its_innermost_100_frames(capsys: Capture) -> None:
    configure_logging(Settings())
    try:
        _descend(150)
    except ValueError:
        structlog.get_logger("t").exception("failed")
    (line,) = _lines(capsys)
    frames = line["exception"][0]["frames"]
    assert len(frames) == 100
    assert frames[-1]["file"] == "json/decoder.py"


@pytest.mark.parametrize("marker", ["site-packages", "dist-packages"])
def test_a_package_installed_elsewhere_starts_at_its_marker(
    marker: str, tmp_path: Path, capsys: Capture
) -> None:
    # A package of this environment would not do: its path is below the environment's own
    # library folder, which shortens to the same text without the marker.
    source = tmp_path / "elsewhere" / marker / "vendor" / "mod.py"
    source.parent.mkdir(parents=True)
    source.write_text("def fail():\n    raise ValueError\n", encoding="utf-8")
    namespace = runpy.run_path(str(source))
    configure_logging(Settings())
    try:
        namespace["fail"]()
    except ValueError:
        structlog.get_logger("t").exception("failed")
    (line,) = _lines(capsys)
    assert line["exception"][0]["frames"][-1]["file"] == f"{marker}/vendor/mod.py"


# Locals are not merely left out of the record; they are never rendered.


@pytest.mark.parametrize("log_format", ["json", "console"])
def test_the_repr_of_a_local_is_never_run(log_format: LogFormat, capsys: Capture) -> None:
    rendered: list[bool] = []

    class Watched:
        def __repr__(self) -> str:
            rendered.append(True)
            return "watched"

    def fail() -> None:
        held = Watched()
        raise ValueError(len([held]))

    configure_logging(Settings(log_format=log_format))
    try:
        fail()
    except ValueError:
        structlog.get_logger("t").exception("failed")
    assert "ValueError" in capsys.readouterr().out
    assert rendered == []


# Redaction paths the closing audit found untested (M2).


@pytest.mark.parametrize("log_format", ["json", "console"])
def test_a_str_subclass_standard_library_message_is_written_as_its_own_characters(
    log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    logging.getLogger("library").warning(_hidden(canary))
    captured = capsys.readouterr()
    assert canary not in captured.out + captured.err
    assert "shown" in captured.out


@pytest.mark.parametrize("log_format", ["json", "console"])
def test_an_event_passed_through_extra_is_still_redacted(
    log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    logging.getLogger("library").warning("message", extra={"event": {"password": canary}})
    captured = capsys.readouterr()
    assert canary not in captured.out + captured.err
    assert REDACTED in captured.out


# A str subclass inside a container argument (M5): "%" calls the __repr__ of what it holds.


def _revealing(text: str) -> str:
    class Revealing(str):
        def __repr__(self) -> str:
            return text

        __str__ = __repr__

        def casefold(self) -> str:
            return text

    return Revealing("shown")


_Pair = namedtuple("_Pair", "name")


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize("kind", ["structlog", "stdlib"])
@pytest.mark.parametrize(
    "wrap",
    [
        lambda item: [item],
        lambda item: (item,),
        lambda item: {"key": item},
        lambda item: {item: 1},
        lambda item: {item},
        lambda item: _Pair(item),
        lambda item: {"a": [({"b": [item]},)]},
    ],
    ids=["list", "tuple", "dict-value", "dict-key", "set", "named-tuple", "nested"],
)
def test_a_str_subclass_inside_an_argument_is_written_as_its_own_characters(
    wrap: Callable[[str], object], kind: str, log_format: LogFormat, capsys: Capture
) -> None:
    canary = _canary()
    configure_logging(Settings(log_format=log_format))
    # Two arguments, so that a lone mapping is not unwrapped by the logging module.
    _logger(kind).warning("v %s %s", wrap(_revealing(canary)), 1)
    captured = capsys.readouterr()
    assert canary not in captured.out + captured.err
    assert "shown" in captured.out


# Counts, made-up source names and nested groups (ADR-0020 B13 to B15).

COUNTS = (
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "completion_tokens",
    "records_not_found",
    "seconds_needed",
    "threads_needed",
)


@pytest.mark.parametrize("key", COUNTS)
def test_a_count_is_shown_only_as_a_whole_number(key: str, capsys: Capture) -> None:
    configure_logging(Settings())
    refused = [-1, True, 1.5, "7", None, [7], {"n": 7}]
    log = structlog.get_logger("t")
    log.info("x", data=[{key: value} for value in (0, 7, 10**12)], **{key: 5})
    log.info("x", data=[{key: value} for value in refused])
    logging.getLogger("library").info("%s", {key: 7})
    shown, hidden, text = _lines(capsys)
    assert shown[key] == 5
    assert [item[key] for item in shown["data"]] == [0, 7, 10**12]
    assert {item[key] for item in hidden["data"]} == {REDACTED}
    assert "7" in text["event"]


@pytest.mark.parametrize("key", ["Input_Tokens", "input-tokens", "inputTokens", "cached_tokens"])
def test_only_the_exact_names_are_counts(key: str, capsys: Capture) -> None:
    configure_logging(Settings())
    structlog.get_logger("t").info("x", **{key: 7})
    assert _lines(capsys)[0][key] == REDACTED


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("<string>", "<string>"),
        ("<stdin>", "<stdin>"),
        ("<frozen importlib._bootstrap>", "<frozen importlib._bootstrap>"),
        ("<frozen private_project>", "<other>"),
        ("<frozen importlib._bootstrap> C:/private/x.py", "<other>"),
        ("<C:/private/x.py>", "<other>"),
        ("<", "<other>"),
        ("<string>\n", "<other>"),
    ],
)
def test_a_made_up_source_name_is_not_shown(name: str, shown: str, capsys: Capture) -> None:
    configure_logging(Settings())
    code = compile("raise ValueError", name, "exec")
    try:
        exec(code)  # noqa: S102 - the fixed line above
    except ValueError:
        structlog.get_logger("t").exception("failed")
    assert _lines(capsys)[0]["exception"][0]["frames"][-1]["file"] == shown


def _groups(levels: int) -> Exception:
    error: Exception = KeyError("innermost")
    for _ in range(levels):
        error = ExceptionGroup("g", [error])
    return error


@pytest.mark.parametrize(("levels", "last"), [(19, "KeyError"), (20, "KeyError"), (21, None)])
def test_nested_groups_keep_their_innermost_cause(
    levels: int, last: str | None, capsys: Capture
) -> None:
    configure_logging(Settings())
    structlog.get_logger("t").error("failed", exc_info=_groups(levels))
    (item,) = _lines(capsys)[0]["exception"]
    while "group" in item:
        (item,) = item["group"]
    assert item == {"type": last or "<nested too deeply>", "frames": []}


def test_a_callers_deep_data_beside_an_exception_is_still_cut(capsys: Capture) -> None:
    configure_logging(Settings())
    deep: object = "bottom"
    for _ in range(30):
        deep = [deep]
    structlog.get_logger("t").error("failed", exc_info=_groups(8), data=deep)
    line = _lines(capsys)[0]
    assert "bottom" not in json.dumps(line["data"])
