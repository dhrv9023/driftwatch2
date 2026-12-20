"""Structured logging to stdout with redaction built in (gate P1-8, ADR-0017 L1 to L3).

Redaction is a safety net: it recognises key names, not content. Never log prompts, responses,
documents or secrets, and never put them in a message string, where no key identifies them.
"""

import logging
import math
import sys
from collections.abc import Mapping
from typing import Any, Final, TextIO

import structlog
from structlog.tracebacks import Trace, extract
from structlog.typing import EventDict, Processor, WrappedLogger

from driftwatch_core.settings import Settings

REDACTED: Final = "[REDACTED]"
REDACTED_KEYS: Final = frozenset(
    {"input_text", "output_text", "retrieved_passages", "documents", "content"}
)
# This also covers input_tokens and similar counts, by decision (ADR-0017 L2).
REDACTED_KEY_PARTS: Final = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "credential",
)

# Stops cyclic structures. Deeper data does not belong in a log line.
_MAX_DEPTH: Final = 10


def configure_logging(settings: Settings) -> None:
    """Send structlog and standard-library records through one pipeline. Safe to call again."""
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

    handler = _Handler(sys.stdout)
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
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        # Loggers created before a second call must pick up the new configuration.
        cache_logger_on_first_use=False,
    )


class _Handler(logging.StreamHandler[TextIO]):
    def handleError(self, record: logging.LogRecord) -> None:
        """Report a failed record by error type. The default prints its raw arguments."""
        error = sys.exc_info()[0]
        name = error.__name__ if error else "unknown error"
        sys.stderr.write(f"log record could not be written: {name}\n")


def redact(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    """Replace the value of every denylisted key, at any depth."""
    return _clean_mapping(event_dict, 0)


def _is_denied(key: str) -> bool:
    name = key.casefold()
    return name in REDACTED_KEYS or any(part in name for part in REDACTED_KEY_PARTS)


def _clean_mapping(mapping: Mapping[Any, Any], depth: int) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in mapping.items():
        if isinstance(key, str):
            cleaned[key] = REDACTED if _is_denied(key) else _clean(value, depth + 1)
        elif key is None or isinstance(key, int | float):
            cleaned[str(key)] = _clean(value, depth + 1)
        else:  # A key such as b"password" cannot be judged, so neither part is shown.
            cleaned[_type_name(key)] = REDACTED
    return cleaned


def _clean(value: Any, depth: int) -> Any:
    if value is None or isinstance(value, str | int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)  # NaN is not valid JSON.
    if depth > _MAX_DEPTH:
        return "<nested too deeply>"
    if isinstance(value, Mapping):
        return _clean_mapping(value, depth)
    if isinstance(value, list | tuple | set | frozenset):
        return [_clean(item, depth + 1) for item in value]
    # The repr of an event or settings object would print what it holds.
    return _type_name(value)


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
        event_dict["exception"] = _describe(extract(*exc_info, show_locals=False))
    return event_dict


def _describe(trace: Trace) -> list[dict[str, Any]]:
    described = []
    for stack in trace.stacks:
        entry: dict[str, Any] = {
            "type": stack.exc_type,
            "frames": [
                {"file": frame.filename, "line": frame.lineno, "function": frame.name}
                for frame in stack.frames
            ],
        }
        if stack.exceptions:
            entry["group"] = [item for nested in stack.exceptions for item in _describe(nested)]
        described.append(entry)
    return described


def _exception_as_text(logger: WrappedLogger, name: str, event_dict: EventDict) -> EventDict:
    """The same data for ConsoleRenderer, which expects a string."""
    event_dict = _exception_as_data(logger, name, event_dict)
    if "exception" in event_dict:
        event_dict["exception"] = "\n".join(_text_lines(event_dict["exception"], ""))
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
