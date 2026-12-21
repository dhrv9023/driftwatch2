"""Typed settings that fail closed (gate P1-7, ADR-0017 S1 to S5).

``Settings`` is a plain model, so constructing it never reads the environment. ``load_settings``
is the only code that does.
"""

import io
import json
import re
from pathlib import Path
from typing import Annotated, Final, Literal

from dotenv.parser import parse_stream
from pydantic import BaseModel, BeforeValidator, ConfigDict, ValidationError
from pydantic_settings import (
    BaseSettings,
    DotEnvSettingsSource,
    EnvSettingsSource,
    NoDecode,
    SettingsConfigDict,
)

from driftwatch_core.events import Environment, Identifier

ENV_PREFIX: Final = "DRIFTWATCH_"
# A line that begins with a prefixed name, after an optional "export" and quote.
_PREFIXED_LINE: Final = re.compile(
    rf"""^[^\S\n]*(?:export[^\S\n]+)?'?({ENV_PREFIX}\w*)""", re.IGNORECASE | re.MULTILINE
)

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LogFormat = Literal["json", "console"]


class ConfigurationError(Exception):
    """Startup configuration is invalid. Holds setting names and reasons, never a value."""

    def __init__(self, problems: list[tuple[str, str]]) -> None:
        self.problems = tuple(dict.fromkeys(problems))
        details = "; ".join(f"{name}: {reason}" for name, reason in self.problems)
        super().__init__(f"invalid configuration: {details}")


def _json_list(value: object) -> object:
    """Decode the text form of a list. The error must not quote the text."""
    if not isinstance(value, str):
        return value
    try:
        decoded = json.loads(value)
    except ValueError, RecursionError:
        decoded = None
    if not isinstance(decoded, list):
        raise ValueError('must be a JSON list of project_ids, for example ["project-a"]')
    return decoded


class Settings(BaseModel):
    """The complete Phase 1 configuration."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    environment: Environment = "development"
    # Projects whose content may be accepted (ADR-0017 G5). NoDecode leaves the JSON to _json_list,
    # so that a syntax error is reported like any other invalid value.
    capture_allowlist: Annotated[frozenset[Identifier], NoDecode, BeforeValidator(_json_list)] = (
        frozenset()
    )
    log_level: LogLevel = "INFO"
    log_format: LogFormat = "json"


class _Source(BaseSettings, Settings):
    """Tells the pydantic-settings sources which names to read. It is never instantiated."""

    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, extra="ignore")


def load_settings(env_file: Path | None = Path(".env")) -> Settings:
    """Read the environment and an optional ``.env`` file; the environment wins.

    Raises ConfigurationError for an invalid value or an unknown ``DRIFTWATCH_`` name.
    """
    problems: list[tuple[str, str]] = []
    settings: Settings | None = None
    try:
        # utf-8-sig: a byte order mark would otherwise hide the first name in the file.
        file_source = DotEnvSettingsSource(
            _Source,
            env_file=env_file,
            env_file_encoding="utf-8-sig",
            dotenv_filtering="only_existing",  # _name_problems reports the other names.
        )
        env_source = EnvSettingsSource(_Source)
        for source in (file_source, env_source):
            problems += _name_problems(source)
        problems += _unparsed_names(env_file, file_source)
        settings = Settings.model_validate(file_source() | env_source())
    except UnicodeDecodeError:
        problems.append((".env", "is not valid UTF-8"))
    except ValidationError as error:
        problems += [
            (f"{ENV_PREFIX}{detail['loc'][0]}".upper(), detail["msg"])
            for detail in error.errors(
                include_url=False, include_context=False, include_input=False
            )
        ]
    # Raised outside the handlers, so that the original error and its values are not chained.
    if problems or settings is None:
        raise ConfigurationError(problems)
    return settings


def _name_problems(source: EnvSettingsSource) -> list[tuple[str, str]]:
    """Find prefixed names that pydantic-settings would silently ignore."""
    problems = []
    for name, value in source.env_vars.items():  # Names are lower-cased by the source.
        if not name.startswith(ENV_PREFIX.lower()):
            continue
        if name.removeprefix(ENV_PREFIX.lower()) not in Settings.model_fields:
            # In a line such as NAME:value the "name" includes the value, so cut it there.
            shown = re.split(r"\W", name, maxsplit=1)[0]
            problems.append((shown.upper(), "is not a known setting"))
        elif value is None:
            problems.append((name.upper(), "has no value"))
    return problems


def _unparsed_names(env_file: Path | None, source: EnvSettingsSource) -> list[tuple[str, str]]:
    """Find prefixed names on lines that python-dotenv skips with only a warning."""
    if env_file is None or not env_file.is_file():
        return []
    text = env_file.read_text(encoding="utf-8-sig")
    problems = [
        (name.upper(), "could not be parsed")
        for name in _PREFIXED_LINE.findall(text)
        if name.lower() not in source.env_vars
    ]
    # A name that also parsed elsewhere would keep that line's value (closing audit M1), so the
    # failed statements are checked too. Only the line number is reported, never the text.
    for statement in parse_stream(io.StringIO(text)):
        if statement.error:
            failed = statement.original.string
            for match in _PREFIXED_LINE.finditer(failed):
                if match.group(1).lower() not in source.env_vars:
                    continue  # Already reported by name above.
                number = statement.original.line + failed.count("\n", 0, match.start(1))
                problems.append((f".env line {number}", "could not be parsed"))
    return problems
