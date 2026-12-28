"""Typed settings that fail closed (gate P1-7, ADR-0017 S1 to S5, ADR-0018 D21).

``Settings`` is a plain model, so constructing it never reads the environment. ``load_settings``
is the only code that does.
"""

import io
import json
import re
from pathlib import Path
from typing import Annotated, Any, Final, Literal

from dotenv.parser import parse_stream
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    ValidationError,
    ValidationInfo,
    field_validator,
)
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
AuthMode = Literal["token", "disabled"]
FsyncWait = Literal["off", "local"]
ProviderName = Literal["stub", "ollama"]
Switch = Literal["off", "on"]

_HOST: Final = StringConstraints(pattern=r"^[A-Za-z0-9._-]{1,253}$")
_SQL_NAME: Final = StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")
_PREFIX: Final = StringConstraints(pattern=r"^[a-z][a-z0-9:_-]{0,63}$")
_HTTP_URL: Final = StringConstraints(pattern=r"^http://[A-Za-z0-9._-]{1,253}(:[0-9]{1,5})?$")
# Prompts go to this address, so a typing error must not send them to another machine (Phase 3 D4).
_LOCAL_URL: Final = StringConstraints(
    pattern=r"^http://(127\.0\.0\.1|localhost|\[::1\]|host\.docker\.internal)(:[0-9]{1,5})?$"
)
_URL_OR_NONE: Final = StringConstraints(
    pattern=r"^(none|http://[A-Za-z0-9._-]{1,253}(:[0-9]{1,5})?)$"
)
_MODEL_TAG: Final = StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_SHA256_HEX: Final = StringConstraints(pattern=r"^[0-9a-f]{64}$")
# A password or key is generated at run time; a short one is a mistake (ADR-0018 D21).
_SECRET_MIN_LENGTH: Final = 16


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


def _whole_number(value: object) -> object:
    """Accept an integer, or text of digits only. The error must not quote the text."""
    if isinstance(value, bool):
        raise ValueError("must be a whole number")
    if isinstance(value, str):
        if not value.isascii() or not value.isdecimal():
            raise ValueError("must be a whole number")
        return int(value)
    return value


def _json_object(value: object) -> object:
    """Decode the text form of an object. The error must not quote the text."""
    if not isinstance(value, str):
        return value
    try:
        decoded = json.loads(value)
    except ValueError, RecursionError:
        decoded = None
    if not isinstance(decoded, dict):
        raise ValueError('must be a JSON object, for example {"project-a": "<64 hex digits>"}')
    return decoded


def _number(low: int, high: int, default: int) -> Any:
    """A whole-number setting with limits."""
    return Field(default=default, ge=low, le=high)


_Whole = Annotated[int, BeforeValidator(_whole_number)]
_Secret = Annotated[SecretStr, Field(min_length=_SECRET_MIN_LENGTH)]


class Settings(BaseModel):
    """The complete configuration of every service (ADR-0018 D21; Phase 3: ADR-0019)."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    environment: Environment = "development"
    # Projects whose content may be accepted (ADR-0017 G5). NoDecode leaves the JSON to _json_list,
    # so that a syntax error is reported like any other invalid value.
    capture_allowlist: Annotated[frozenset[Identifier], NoDecode, BeforeValidator(_json_list)] = (
        frozenset()
    )
    log_level: LogLevel = "INFO"
    log_format: LogFormat = "json"

    # Redis and PostgreSQL (D21). A password has no default: the API and worker call
    # require_secrets() at startup. A SecretStr is masked in repr, dumps and errors.
    redis_host: Annotated[str, _HOST] = "127.0.0.1"
    redis_port: _Whole = _number(1, 65535, 6379)
    redis_password: _Secret | None = None
    database_host: Annotated[str, _HOST] = "127.0.0.1"
    database_port: _Whole = _number(1, 65535, 5432)
    database_name: Annotated[str, _SQL_NAME] = "driftwatch"
    # The role that owns the tables (P6-D26). Only a migration uses it; no service has its password.
    database_owner_user: Annotated[str, _SQL_NAME] = "driftwatch"
    database_owner_password: _Secret | None = None
    # The role of every service and command. It cannot change a released version.
    database_user: Annotated[str, _SQL_NAME] = "driftwatch_app"
    database_password: _Secret | None = None
    # local: wait for the write to reach the disk before saying queued (WAITAOF, ADR-0018 D9).
    redis_fsync_wait: FsyncWait = "off"

    # Authentication (D5): per project, the SHA-256 of its token.
    auth_mode: AuthMode = "token"
    project_token_hashes: Annotated[
        dict[Identifier, Annotated[str, _SHA256_HEX]], NoDecode, BeforeValidator(_json_object)
    ] = Field(default_factory=dict)

    # Limits (D4, D6, D10).
    max_body_bytes: _Whole = _number(1024, 16_777_216, 1_048_576)
    max_batch_events: _Whole = _number(1, 1000, 50)
    max_event_bytes: _Whole = _number(1024, 16_777_216, 262_144)
    rate_limit_events_per_second: _Whole = _number(1, 1_000_000, 500)
    stream_prefix: Annotated[str, _PREFIX] = "driftwatch:v1"
    stream_max_entries: _Whole = _number(1, 10_000_000, 100_000)

    # Worker (D11, D12).
    worker_max_attempts: _Whole = _number(1, 100, 5)
    retry_backoff_base_ms: _Whole = _number(1, 60_000, 1000)
    retry_backoff_cap_ms: _Whole = _number(1, 600_000, 30_000)
    pending_idle_ms: _Whole = _number(100, 3_600_000, 30_000)
    outage_probe_interval_ms: _Whole = _number(100, 600_000, 5000)
    worker_batch_size: _Whole = _number(1, 1000, 100)

    # Where the services listen: api_host is the address of the API and of the worker's metrics
    # port. Loopback by default; a container sets 0.0.0.0 and publishes only to 127.0.0.1.
    api_host: Annotated[str, _HOST] = "127.0.0.1"
    api_port: _Whole = _number(1, 65535, 8000)
    worker_metrics_port: _Whole = _number(1, 65535, 9101)

    # The detector runner (A6-D25): how often it looks for finished windows, and its metrics port.
    # A heartbeat counts as stale after 120 s, so the pause between two looks is at most 60 s.
    detector_interval_s: _Whole = _number(1, 60, 30)
    detector_metrics_port: _Whole = _number(1, 65535, 9102)

    # Captured content older than this is cleared by the worker (ADR-0019 D17).
    content_retention_days: _Whole = _number(1, 3650, 30)

    # The query API (ADR-0020 D17, D20): queries per second and project, the longest a statement may
    # run, and the address of the trace viewer for links, or none.
    query_rate_limit_per_second: _Whole = _number(1, 1000, 20)
    query_timeout_ms: _Whole = _number(100, 30_000, 3000)
    trace_ui_url: Annotated[str, _URL_OR_NONE] = "none"

    # Models (ADR-0010, ADR-0019 D3 to D5). The stub needs no model and is the default.
    model_provider: ProviderName = "stub"
    ollama_url: Annotated[str, _LOCAL_URL] = "http://127.0.0.1:11434"
    chat_model: Annotated[str, _MODEL_TAG] = "qwen2.5:1.5b"
    embedding_model: Annotated[str, _MODEL_TAG] = "nomic-embed-text:v1.5"
    model_timeout_ms: _Whole = _number(100, 600_000, 120_000)
    model_context_tokens: _Whole = _number(512, 131_072, 4096)
    model_max_output_tokens: _Whole = _number(1, 8192, 512)

    # Offline evaluation (ADR-0021 3.1). The judge is optional; none means no judge.
    judge_model: Annotated[str, _MODEL_TAG] = "none"
    judge_timeout_ms: _Whole = _number(1000, 600_000, 120_000)
    judge_context_tokens: _Whole = _number(2048, 32_768, 8192)
    eval_max_claims: _Whole = _number(1, 100, 20)

    # Chunking and retrieval of the sample application (ADR-0019 D8, D9).
    chunk_max_chars: _Whole = _number(200, 8000, 1200)
    chunk_overlap_chars: _Whole = _number(0, 2000, 150)
    retrieval_top_k: _Whole = _number(1, 20, 4)
    retrieval_min_similarity_percent: _Whole = _number(0, 100, 0)

    # The sample application itself: its project, and where it sends events and traces.
    sample_project_id: Identifier = "sample-rag"
    sample_api_url: Annotated[str, _HTTP_URL] = "http://127.0.0.1:8000"
    sample_api_token: _Secret | None = None
    sample_port: _Whole = _number(1, 65535, 8100)
    trace_export: Switch = "off"
    otlp_url: Annotated[str, _HTTP_URL] = "http://127.0.0.1:4318"

    @field_validator("auth_mode")
    @classmethod
    def _no_open_door_in_production(cls, value: str, info: ValidationInfo) -> str:
        if value == "disabled" and info.data.get("environment") == "production":
            raise ValueError("must not be disabled when the environment is production")
        return value

    @field_validator("database_user")
    @classmethod
    def _the_application_is_not_the_owner(cls, value: str, info: ValidationInfo) -> str:
        if value == info.data.get("database_owner_user"):
            raise ValueError("must not be the role that owns the database")
        return value

    @field_validator("database_password")
    @classmethod
    def _two_different_passwords(
        cls, value: SecretStr | None, info: ValidationInfo
    ) -> SecretStr | None:
        owner = info.data.get("database_owner_password")
        if value is not None and value == owner:
            raise ValueError("must not be the password of the owner of the database")
        return value

    @field_validator("max_event_bytes")
    @classmethod
    def _event_fits_the_body(cls, value: int, info: ValidationInfo) -> int:
        if value > info.data.get("max_body_bytes", value):
            raise ValueError("must not be larger than the body limit")
        return value

    @field_validator("rate_limit_events_per_second")
    @classmethod
    def _a_full_batch_fits_the_rate(cls, value: int, info: ValidationInfo) -> int:
        if value < info.data.get("max_batch_events", value):
            raise ValueError(
                "must not be smaller than the batch limit, or a full batch never passes"
            )
        return value

    @field_validator("retry_backoff_cap_ms")
    @classmethod
    def _cap_not_below_base(cls, value: int, info: ValidationInfo) -> int:
        if value < info.data.get("retry_backoff_base_ms", value):
            raise ValueError("must not be smaller than the backoff base")
        return value

    @field_validator("chunk_overlap_chars")
    @classmethod
    def _overlap_below_half_a_chunk(cls, value: int, info: ValidationInfo) -> int:
        if value * 2 > info.data.get("chunk_max_chars", value * 2):
            raise ValueError("must not be larger than half of the chunk size")
        return value


class _Source(BaseSettings, Settings):
    """Tells the pydantic-settings sources which names to read. It is never instantiated."""

    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, extra="ignore")


def require_secrets(settings: Settings, *names: str) -> None:
    """Stop startup unless every named secret is set. Reports names only, never a value."""
    missing = [
        (f"{ENV_PREFIX}{name}".upper(), "is required")
        for name in names
        if getattr(settings, name) is None
    ]
    if missing:
        raise ConfigurationError(missing)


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
