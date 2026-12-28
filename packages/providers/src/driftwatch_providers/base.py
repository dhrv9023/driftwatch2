"""The provider interface (ADR-0010, ADR-0019 D2).

An application depends on this module only. The kinds of ``ProviderError`` are the contract's
``error_type`` values, so a failure needs no translation before it enters an event.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from driftwatch_core.events import ErrorType

Purpose = Literal["document", "query"]


class ProviderError(Exception):
    """A normalised failure. The message holds a model name and a fixed reason, never content."""

    def __init__(self, kind: ErrorType, model: str, reason: str) -> None:
        super().__init__(f"{kind}: {reason} (model {model})")
        self.kind: ErrorType = kind
        self.model = model
        self.reason = reason


@dataclass(frozen=True, slots=True)
class ModelIdentity:
    """What produced a result. A None digest means that the provider did not report one."""

    provider: str
    model: str
    digest: str | None
    capabilities: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class Usage:
    """Token counts as reported by the provider. None is unknown, never zero (ADR-0010)."""

    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class ChatResult:
    text: str
    usage: Usage
    finish_reason: str | None


@dataclass(frozen=True, slots=True)
class EmbeddingResult:
    vectors: tuple[tuple[float, ...], ...]
    usage: Usage


class ModelProvider(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def chat_model(self) -> str: ...

    @property
    def embedding_model(self) -> str: ...

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        """One answer as JSON text that should match ``schema``. The caller must check it."""
        ...

    def embed(self, texts: Sequence[str], purpose: Purpose) -> EmbeddingResult:
        """One vector per text, all of the same length."""
        ...

    def identity(self, model: str) -> ModelIdentity:
        """The model's identity. ``model_not_installed`` if the provider does not have it."""
        ...

    def runtime(self) -> str | None:
        """The version of the program that runs the model. None: it does not say."""
        ...

    def close(self) -> None: ...
