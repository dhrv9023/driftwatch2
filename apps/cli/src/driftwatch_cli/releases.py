"""Releases of the sample application: what one consists of, registering it, finding it again.

A release is a prompt, a model and a retrieval configuration (ADR-0022 D4, D5). What the provider
does not report stays None; nothing is made up.
"""

from pathlib import Path
from typing import Any, Final

from driftwatch_core.settings import Settings
from driftwatch_evaluations.files import Refused, parse_json, read_text
from driftwatch_evaluations.release.versions import (
    Kind,
    ModelContent,
    Parameters,
    Part,
    PromptContent,
    PromptFile,
    Release,
    ReleaseContent,
    RetrievalContent,
    Strict,
    checked,
    content_text,
    without_secret,
)
from driftwatch_ingest.registry import Corrupt, NotRegistrable, Registry
from driftwatch_providers import ModelProvider
from driftwatch_sample_rag import prompt
from driftwatch_sample_rag.chunkset import chunking_id
from driftwatch_sample_rag.config import RetrievalConfig
from driftwatch_sample_rag.store import Passage

from driftwatch_cli.target import parameters

RETRIEVAL_NAME: Final = "sample-rag-retrieval"
MAX_PROMPT_BYTES: Final = 256 * 1024


def user_form() -> str:
    """The user message as the application builds it, with names in place of the texts."""
    return prompt.build_prompt("{question}", [Passage("{source_id}", "", "{text}", 0.0)])


def load_prompt(path: Path) -> PromptContent:
    value = parse_json(read_text(path, MAX_PROMPT_BYTES), path.name)
    file = without_secret(checked(PromptFile, value, path.name), path.name)
    return PromptContent(
        prompt_id=file.prompt_id, label=file.label, system=file.system, user_form=user_form()
    )


def model_in_use(settings: Settings, provider: ModelProvider) -> ModelContent:
    """Asks the provider. Raises ProviderError when the model is missing."""
    found = provider.identity(provider.chat_model)
    return ModelContent(
        provider=found.provider,
        model=found.model,
        digest=found.digest,
        runtime=provider.runtime(),
        parameters=Parameters(**parameters(settings)),
    )


def retrieval_in_use(settings: Settings, provider: ModelProvider) -> RetrievalContent:
    embedding = provider.identity(provider.embedding_model)
    config = RetrievalConfig.from_settings(settings, embedding)
    return RetrievalContent(
        config_version=config.version,
        chunking_id=chunking_id(settings.chunk_max_chars, settings.chunk_overlap_chars),
        chunk_max_chars=config.chunk_max_chars,
        chunk_overlap_chars=config.chunk_overlap_chars,
        top_k=config.top_k,
        min_similarity_percent=settings.retrieval_min_similarity_percent,
        embedding_model=embedding.model,
        embedding_digest=embedding.digest,
    )


def register(
    registry: Registry,
    project_id: str,
    name: str,
    prompt_used: PromptContent,
    model: ModelContent,
    retrieval: RetrievalContent,
) -> tuple[Release, list[str]]:
    """The release and the kinds that got a new version. Doing it twice changes nothing."""
    new: list[str] = []

    def one(kind: Kind, name: str, content: Strict) -> Part:
        try:
            made, is_new = registry.register(project_id, kind, name, content_text(content))
        except NotRegistrable as error:
            raise Refused(f"{kind}: {error}") from None
        if is_new:
            new.append(kind)
        return Part(name=name, version=made.version, content_sha256=made.content_sha256)

    content = ReleaseContent(
        prompt=one("prompt", prompt_used.prompt_id, prompt_used),
        model=one("model", model.model, model),
        retrieval=one("retrieval", RETRIEVAL_NAME, retrieval),
    )
    return Release(one("release", name, content), content, prompt_used, model, retrieval), new


def find(registry: Registry, project_id: str, name: str, version: int) -> Release | None:
    """None: this project has no such release. Every part must be the one the release names."""
    stored = registry.get(project_id, "release", name, version)
    if stored is None:
        return None
    content = _content(ReleaseContent, stored.content)

    def part[M: Strict](kind: Kind, wanted: Part, model: type[M]) -> M:
        found = registry.get(project_id, kind, wanted.name, wanted.version)
        if found is None or found.content_sha256 != wanted.content_sha256:
            raise Corrupt(f"the {kind} of a release is not the registered one")
        return _content(model, found.content)

    return Release(
        Part(name=name, version=version, content_sha256=stored.content_sha256),
        content,
        part("prompt", content.prompt, PromptContent),
        part("model", content.model, ModelContent),
        part("retrieval", content.retrieval, RetrievalContent),
    )


def _content[M: Strict](model: type[M], text: str) -> M:
    """Content is written by ``register`` only, so another form means a row from elsewhere."""
    try:
        value: Any = parse_json(text, "registry")
        return checked(model, value, "registry")
    except Refused:
        raise Corrupt("a registered version does not have the form of its kind") from None
