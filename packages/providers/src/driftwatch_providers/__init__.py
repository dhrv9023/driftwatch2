"""DriftWatch model providers: one small interface, a stub, and Ollama."""

from driftwatch_core.settings import Settings

from driftwatch_providers.base import (
    ChatResult,
    EmbeddingResult,
    ModelIdentity,
    ModelProvider,
    ProviderError,
    Usage,
)
from driftwatch_providers.ollama import OllamaProvider
from driftwatch_providers.stub import StubProvider

__all__ = [
    "ChatResult",
    "EmbeddingResult",
    "ModelIdentity",
    "ModelProvider",
    "OllamaProvider",
    "ProviderError",
    "StubProvider",
    "Usage",
    "make_provider",
]


def make_provider(settings: Settings) -> ModelProvider:
    """The provider that the settings name. It opens no connection."""
    if settings.model_provider == "stub":
        return StubProvider()
    return OllamaProvider(
        settings.ollama_url,
        chat_model=settings.chat_model,
        embedding_model=settings.embedding_model,
        timeout_s=settings.model_timeout_ms / 1000,
        context_tokens=settings.model_context_tokens,
        max_output_tokens=settings.model_max_output_tokens,
    )
