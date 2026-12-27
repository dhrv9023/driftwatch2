"""Structured logging to stdout with redaction built in (gate P1-8, ADR-0017 L1 to L3).

Redaction is a safety net: it recognises key names, not content. Never log prompts, responses,
documents or secrets, and never put them in a message string, where no key identifies them.
"""

import asyncio
import copy
import logging
import math
import numbers
import re
import sys
import sysconfig
import threading
from collections.abc import Mapping
from pathlib import Path
from types import TracebackType
from typing import Any, Final, TextIO

import structlog
from structlog.tracebacks import Trace, extract
from structlog.typing import EventDict, Processor, WrappedLogger

from driftwatch_core.settings import Settings

REDACTED: Final = "[REDACTED]"
CYCLE: Final = "[cycle]"
TRUNCATED: Final = "[truncated]"
# Keys are compared in lower case with separators removed (ADR-0017 L2, L4 and the eighth addendum).
REDACTED_KEYS: Final = frozenset(
    {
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
    }
)
# "token" also covers input_tokens and similar counts, by decision (ADR-0017 L2).
REDACTED_KEY_PARTS: Final = (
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
)

# Exactly these names are shown although a rule above matches them, and only when the value is a
# whole number of 0 or more: a count is no secret (ADR-0020 B13).
_COUNT_KEYS: Final = frozenset(
    {
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "completion_tokens",
        "records_not_found",
        "seconds_needed",
        "threads_needed",
    }
)

# Bounds on one record (ADR-0017 L4).
_MAX_DEPTH: Final = 10  # Deeper data does not belong in a log line, and could exhaust the stack.
_MAX_ITEMS: Final = 100  # Entries kept from one container.
_MAX_NODES: Final = 10_000  # Values visited in one record.
_MAX_GROUPS: Final = 20  # Exception groups inside each other that are described (ADR-0020 B15).
# ADR-0018 D19: top-level keys per record, and characters in one string of the output.
_MAX_KEYS: Final = 64
_MAX_STRING: Final = 2_048
DROPPED_KEYS: Final = "_dropped_keys"
UNREADABLE_VALUES: Final = "_unreadable_values"

# Text the record itself is made of. The node budget never truncates it.
_RECORD_KEYS: Final = frozenset({"event", "level", "logger", "timestamp"})

# What formatting or converting caller data can raise. Anything else is a fault to surface.
_FORMAT_ERRORS: Final = (
    ArithmeticError,
    AttributeError,
    LookupError,
    RecursionError,
    TypeError,
    ValueError,
)

_SEPARATORS: Final = re.compile(r"[-_. ]")

# Set by this module on the records of its own structlog chain. A caller cannot name it through
# ``extra=``, so no other record can claim to be cleaned already.
_CLEANED: Final = object()
_CLEANED_ATTRIBUTE: Final = "_driftwatch_cleaned"

_POSITIONAL: Final = structlog.stdlib.PositionalArgumentsFormatter()


def _squash(name: str) -> str:
    """``private_key``, ``private-key`` and ``privateKey`` become the same name."""
    return _SEPARATORS.sub("", str.casefold(name))  # A subclass cannot override casefold.


def _clip(text: str) -> str:
    """At most _MAX_STRING characters, then a note of how many were cut (ADR-0018 D19)."""
    text = str.__str__(text)
    if len(text) <= _MAX_STRING:
        return text
    return f"{text[:_MAX_STRING]}...[+{len(text) - _MAX_STRING} chars]"


_DENIED_KEYS: Final = frozenset(map(_squash, REDACTED_KEYS))
_DENIED_PARTS: Final = tuple(map(_squash, REDACTED_KEY_PARTS))


class _Described(list[dict[str, Any]]):
    """Exception data made here, as opposed to a caller's field called ``exception``."""


def configure_logging(settings: Settings, stream: TextIO | None = None) -> None:
    """Send structlog and standard-library records through one pipeline. Safe to call again.

    Services log to the standard output; a command line that prints results there names another.
    """
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,  # Correlation IDs bound by the caller.
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    renderer: Processor = (
        structlog.processors.JSONRenderer()
        if settings.log_format == "json"
        else structlog.dev.ConsoleRenderer(colors=False)
    )
    render_exception = _exception_as_data if settings.log_format == "json" else _exception_as_text

    handler = _Handler(stream or sys.stdout, renderer)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=[structlog.stdlib.ExtraAdder(), *shared],
            # Every record passes here last, whichever library produced it.
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                render_exception,
                redact,
                renderer,
            ],
        )
    )
    root = logging.getLogger()
    # Any other root handler would print the same records without redaction.
    for existing in root.handlers[:]:
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(settings.log_level)

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *shared,
            _format_arguments,
            _hand_to_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        # Loggers created before a second call must pick up the new configuration.
        cache_logger_on_first_use=False,
    )


class _Handler(logging.StreamHandler[TextIO]):
    def __init__(self, stream: TextIO, renderer: Processor) -> None:
        super().__init__(stream)
        self._render = renderer

    def format(self, record: logging.LogRecord) -> str:
        try:
            # Only records of the structlog chain above are cleaned already.
            if getattr(record, _CLEANED_ATTRIBUTE, None) is not _CLEANED:
                record = _cleaned_record(record)
            return super().format(record)
        except _FORMAT_ERRORS as error:
            failure = _failure(record.name, record.levelname.lower(), error)
            return str(self._render(None, "", failure))

    def handleError(self, record: logging.LogRecord) -> None:
        """Report a failed record by error type. The default prints its raw arguments."""
        error = sys.exc_info()[0]
        name = error.__name__ if error else "unknown error"
        sys.stderr.write(f"log record could not be written: {name}\n")


def _failure(logger: object, level: object, error: Exception) -> EventDict:
    """The fixed record written instead of one that cannot be formatted. It holds no data."""
    return {
        "event": "log_record_failed",
        "level": level,
        "logger": logger,
        "error_type": type(error).__name__,
    }


class _Walk:
    """One bounded pass over the data of one record.

    ``arguments`` is for values about to be formatted into the message: numbers stay numbers.
    """

    def __init__(self, *, arguments: bool = False) -> None:
        self.arguments = arguments
        self.nodes = 0
        self.unreadable = 0
        self.path: set[int] = set()  # Containers being visited, to find cycles.

    def value(self, value: Any, depth: int) -> Any:
        """One value, cleaned. An object whose own code fails while it is read is replaced by
        ``[unreadable: <type>]`` and counted: logging must never fail, and never show its repr.
        """
        try:
            return self._value(value, depth)
        except Exception:
            self.unreadable += 1
            return f"[unreadable: {type(value).__name__}]"

    def _value(self, value: Any, depth: int) -> Any:
        self.nodes += 1
        if self.nodes > _MAX_NODES:
            return TRUNCATED
        if self.arguments and isinstance(value, str):
            return str.__str__(value)  # "%" would call a subclass's __repr__.
        if isinstance(value, str):
            return _clip(value)
        if value is None or isinstance(value, int):
            return value
        if isinstance(value, float):
            return value if math.isfinite(value) else str(value)  # NaN is not valid JSON.
        if self.arguments and isinstance(value, numbers.Number):
            return value
        if type(value) is _Described:  # Made here and already bounded by _MAX_GROUPS.
            depth = -2 * _MAX_GROUPS
        if depth > _MAX_DEPTH:
            return "<nested too deeply>"
        as_dict = getattr(type(value), "_asdict", None)  # A named tuple has field names.
        if as_dict is None and not isinstance(value, Mapping | list | tuple | set | frozenset):
            # The repr of an event or settings object would print what it holds.
            return _type_name(value)
        if id(value) in self.path:
            return CYCLE
        self.path.add(id(value))
        try:
            if as_dict is not None:
                try:
                    fields = as_dict(value)
                except _FORMAT_ERRORS:
                    return _type_name(value)
                if not isinstance(fields, Mapping):
                    return _type_name(value)
                return self.mapping(fields, depth)
            if isinstance(value, Mapping):
                return self.mapping(value, depth)
            return self.sequence(value, depth)
        finally:
            self.path.discard(id(value))

    def mapping(self, mapping: Mapping[Any, Any], depth: int) -> dict[str, Any]:
        cleaned: dict[str, Any] = {}
        for index, (key, value) in enumerate(mapping.items()):
            if index == _MAX_ITEMS:
                cleaned[TRUNCATED] = TRUNCATED
                break
            self.entry(cleaned, key, value, depth)
        return cleaned

    def entry(self, cleaned: dict[str, Any], key: Any, value: Any, depth: int) -> None:
        if isinstance(key, str):
            if self.arguments:
                key = str.__str__(key)
            hidden = _is_denied(key) and not _is_count(key, value)
            cleaned[key] = REDACTED if hidden else self.value(value, depth + 1)
        elif key is None or isinstance(key, int | float):
            cleaned[str(key)] = self.value(value, depth + 1)
        else:  # A key such as b"password" cannot be judged, so neither part is shown.
            cleaned[_type_name(key)] = REDACTED

    def sequence(self, items: Any, depth: int) -> list[Any]:
        cleaned = []
        for index, item in enumerate(items):
            if index == _MAX_ITEMS:
                cleaned.append(TRUNCATED)
                break
            cleaned.append(self.value(item, depth + 1))
        return cleaned

    def argument(self, value: Any) -> Any:
        """Clean one value that is about to be formatted into the message text."""
        if isinstance(value, str):
            return str.__str__(value)  # A subclass could override __str__.
        if value is None or isinstance(value, numbers.Number):
            return value  # "%d" and "%.2f" need the number itself, Decimal and Fraction included.
        return self.value(value, 0)


def redact(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    """Replace the value of every denylisted key, at any depth, within the record's bounds.

    At most _MAX_KEYS top-level keys are kept; the record's own keys always are (ADR-0018 D19).
    """
    walk = _Walk()
    cleaned: dict[str, Any] = {}
    room = _MAX_KEYS - sum(1 for key in _RECORD_KEYS if key in event_dict)
    dropped = 0
    for key, value in event_dict.items():
        if key in _RECORD_KEYS and isinstance(value, str):
            cleaned[key] = _clip(value)
        elif room > 0:
            room -= 1
            walk.entry(cleaned, key, value, 0)
        else:
            dropped += 1
    if dropped:
        cleaned[DROPPED_KEYS] = dropped
    if walk.unreadable:
        cleaned[UNREADABLE_VALUES] = walk.unreadable
    return cleaned


def _cleaned_record(record: logging.LogRecord) -> logging.LogRecord:
    """A copy of a standard-library record whose message and arguments are safe to format."""
    walk = _Walk(arguments=True)
    record = copy.copy(record)  # The caller's record and data are not changed.
    # ProcessorFormatter takes the first two as proof of a structlog record, and uses the third
    # itself. A caller's are dropped.
    for name in ("_logger", "_name", "_record"):
        record.__dict__.pop(name, None)
    record.msg = walk.argument(record.msg)
    args: Any = record.args
    if isinstance(args, Mapping):  # logging unwraps a single mapping argument.
        record.args = walk.mapping(args, 0)
    elif args:
        record.args = tuple(walk.argument(item) for item in args)
    return record


def _hand_to_formatter(
    logger: logging.Logger, name: str, event_dict: EventDict
) -> tuple[tuple[EventDict], dict[str, dict[str, Any]]]:
    """``wrap_for_formatter``, plus the mark that the record has been cleaned."""
    args, kwargs = structlog.stdlib.ProcessorFormatter.wrap_for_formatter(logger, name, event_dict)
    kwargs["extra"][_CLEANED_ATTRIBUTE] = _CLEANED
    return args, kwargs


def _format_arguments(logger: WrappedLogger, name: str, event_dict: EventDict) -> EventDict:
    """The structlog side of the same rule: clean, then apply "%" formatting. Never raises."""
    try:
        walk = _Walk(arguments=True)
        event_dict["event"] = walk.argument(event_dict.get("event"))
        args = event_dict.get("positional_args")
        if args:
            event_dict["positional_args"] = tuple(walk.argument(item) for item in args)
        return _POSITIONAL(logger, name, event_dict)
    except _FORMAT_ERRORS as error:
        return _failure(event_dict.get("logger"), event_dict.get("level"), error)


def install_exception_hooks() -> None:
    """Send uncaught exceptions through the pipeline: type and frames, never the message.

    Without this, Python prints an uncaught exception's message to stderr, and a message can
    quote the value that failed (ADR-0018 D19). Call after configure_logging, at each service
    entry point. Coroutines need ``asyncio_exception_handler`` on their loop as well.
    """
    log = structlog.get_logger("driftwatch.uncaught")

    def on_uncaught(
        kind: type[BaseException], error: BaseException, trace: TracebackType | None
    ) -> None:
        log.critical("uncaught_exception", exc_info=(kind, error, trace))

    def on_thread(args: threading.ExceptHookArgs) -> None:
        if args.exc_value is None:
            return
        log.critical(
            "uncaught_thread_exception",
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    sys.excepthook = on_uncaught
    threading.excepthook = on_thread


def asyncio_exception_handler(_: asyncio.AbstractEventLoop, context: dict[str, Any]) -> None:
    """For ``loop.set_exception_handler``: the exception's type and frames; asyncio's own
    message is dropped too, because it can include the repr of a task or a future."""
    error = context.get("exception")
    log = structlog.get_logger("driftwatch.uncaught")
    if isinstance(error, BaseException):
        log.error("asyncio_exception", exc_info=error)
    else:
        log.error("asyncio_error")


def _is_denied(key: str) -> bool:
    name = _squash(key)
    return name in _DENIED_KEYS or any(part in name for part in _DENIED_PARTS)


def _is_count(key: str, value: object) -> bool:
    return key in _COUNT_KEYS and type(value) is int and value >= 0


def _type_name(value: object) -> str:
    return f"<{type(value).__name__}>"


def _exception_as_data(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    """Turn ``exc_info`` into types and frames, without messages, source lines or locals."""
    event_dict.pop("stack_info", None)  # Text with source lines.
    exc_info = event_dict.pop("exc_info", None)
    if isinstance(exc_info, BaseException):
        exc_info = (type(exc_info), exc_info, exc_info.__traceback__)
    elif exc_info and not isinstance(exc_info, tuple):
        exc_info = sys.exc_info()
    if exc_info and exc_info[0] is not None:
        if "exception" in event_dict:  # The caller's own field is kept beside the traceback.
            event_dict["exception_field"] = event_dict.pop("exception")
        # show_locals would run the repr of every local, whether or not it is written.
        event_dict["exception"] = _Described(_describe(extract(*exc_info, show_locals=False)))
    return event_dict


def _describe(trace: Trace, level: int = 0) -> list[dict[str, Any]]:
    if level > _MAX_GROUPS:
        return [{"type": "<nested too deeply>", "frames": []}]
    described = []
    for stack in trace.stacks:
        entry: dict[str, Any] = {
            "type": stack.exc_type,
            "frames": [
                {"file": _frame_path(frame.filename), "line": frame.lineno, "function": frame.name}
                for frame in stack.frames[-_MAX_ITEMS:]  # The innermost frames say the most.
            ],
        }
        if stack.exceptions:
            entry["group"] = [
                item for nested in stack.exceptions for item in _describe(nested, level + 1)
            ]
        described.append(entry)
    return described


def _project_root() -> Path | None:
    """The checkout this package runs from. An installed wheel has none."""
    return next((p for p in Path(__file__).parents if (p / "uv.lock").is_file()), None)


_PROJECT_ROOT: Final = _project_root()
_STDLIB_ROOTS: Final = tuple({Path(sysconfig.get_path(n)) for n in ("stdlib", "platstdlib")})


def _known_source(name: str) -> bool:
    """``<string>``, ``<stdin>``, and the frozen modules of Python itself (ADR-0020 B14)."""
    frozen = re.fullmatch(r"<frozen ([a-z_]+)(\.[a-z_]+)*>", name)
    return name in ("<string>", "<stdin>") or (
        frozen is not None and frozen[1] in sys.stdlib_module_names
    )


def _frame_path(filename: str) -> str:
    """Shorten a frame's file name so that it shows no drive and no user folder (R1)."""
    if filename.startswith("<"):  # No file. Any text can stand here, so only known forms pass.
        return filename if _known_source(filename) else "<other>"
    path = Path(filename)
    for marker in ("site-packages", "dist-packages"):
        if marker in path.parts:
            return "/".join(path.parts[path.parts.index(marker) :])
    if path.is_absolute():
        roots = (*_STDLIB_ROOTS, _PROJECT_ROOT)
        for root in roots:
            if root is not None and path.is_relative_to(root):
                return path.relative_to(root).as_posix()
    return path.name


def _exception_as_text(logger: WrappedLogger, name: str, event_dict: EventDict) -> EventDict:
    """The same data for ConsoleRenderer, which expects a string."""
    event_dict = _exception_as_data(logger, name, event_dict)
    # ConsoleRenderer appends these two keys as raw text and fails on any other type.
    for key in ("exception", "stack"):
        if key not in event_dict:
            continue
        value = event_dict[key]
        if isinstance(value, _Described):
            event_dict[key] = "\n".join(_text_lines(value, ""))
        else:
            event_dict[f"{key}_field"] = event_dict.pop(key)
    return event_dict


def _text_lines(described: list[dict[str, Any]], indent: str) -> list[str]:
    lines = []
    for entry in described:
        lines.append(f"{indent}{entry['type']}")
        lines += [
            f"{indent}  {frame['file']}:{frame['line']} in {frame['function']}"
            for frame in entry["frames"]
        ]
        lines += _text_lines(entry.get("group", []), indent + "  ")
    return lines
