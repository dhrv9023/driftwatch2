"""What a registered version holds (gate P6-1, P6-D1 to P6-D7).

The registry stores each content as canonical JSON text. An unknown digest or runtime is None: it
is never invented, and a release that has one cannot pass the gate.
"""

import re
from dataclasses import dataclass
from typing import Annotated, Any, Final, Literal

from driftwatch_core.redaction import redact_text
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from driftwatch_evaluations.dataset import Id
from driftwatch_evaluations.files import Refused, canonical, text_hash

Kind = Literal["prompt", "model", "retrieval", "release"]
PROMPT_FORMAT: Final = "driftwatch-prompt/1"
MAX_PROMPT_CHARS: Final = 20_000
MAX_VERSION: Final = 999_999_999
_REFERENCE: Final = re.compile(r"([A-Za-z0-9][A-Za-z0-9._:/#-]{0,199})@([1-9][0-9]{0,8})\Z")

Text = Annotated[str, StringConstraints(min_length=1, max_length=MAX_PROMPT_CHARS, pattern=r"\S")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Known = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class PromptFile(Strict):
    """A prompt as a developer writes it down, in ``release/prompts``."""

    format: Literal["driftwatch-prompt/1"]
    prompt_id: Id
    label: Id
    system: Text


class PromptContent(Strict):
    prompt_id: Id
    label: Id
    system: Text
    user_form: Text


class Parameters(Strict):
    temperature: Annotated[int, Field(ge=0, le=2)]
    seed: int
    context_tokens: Annotated[int, Field(ge=1)]
    max_output_tokens: Annotated[int, Field(ge=1)]


class ModelContent(Strict):
    provider: Known
    model: Known
    digest: Known | None
    runtime: Known | None
    parameters: Parameters


class RetrievalContent(Strict):
    config_version: Known
    chunking_id: Known
    chunk_max_chars: Annotated[int, Field(ge=1)]
    chunk_overlap_chars: Annotated[int, Field(ge=0)]
    top_k: Annotated[int, Field(ge=1)]
    min_similarity_percent: Annotated[int, Field(ge=0, le=100)]
    embedding_model: Known
    embedding_digest: Known | None


class Part(Strict):
    """One registered version, by its name and number, with the hash of its content."""

    name: Id
    version: Annotated[int, Field(ge=1, le=MAX_VERSION)]
    content_sha256: Sha256

    @property
    def reference(self) -> str:
        return f"{self.name}@{self.version}"


class ReleaseContent(Strict):
    prompt: Part
    model: Part
    retrieval: Part


@dataclass(frozen=True, slots=True)
class Release:
    """A release with the contents of its three parts, as the registry gave them."""

    part: Part
    content: ReleaseContent
    prompt: PromptContent
    model: ModelContent
    retrieval: RetrievalContent


def parse_reference(text: str, option: str) -> tuple[str, int]:
    """``name@version``."""
    found = _REFERENCE.match(text)
    if found is None:
        raise Refused(f"{option}: must be a name, @ and a version number")
    return found[1], int(found[2])


def content_text(content: Strict) -> str:
    """The canonical text that the registry stores and hashes."""
    return canonical(content.as_dict())


def content_hash(content: Strict) -> str:
    return text_hash(content_text(content))


def checked[M: Strict](model: type[M], value: Any, where: str) -> M:
    """The model, or a refusal that names the place and the rule, never the value."""
    try:
        return model.model_validate(value)
    except ValidationError as error:
        first = error.errors(include_input=False, include_url=False)[0]
        place = re.sub(r"[^\w.]", "?", ".".join(map(str, first["loc"])))[:80] or "the whole"
        raise Refused(f"{where}: {place}: {first['type']}") from None


def without_secret(prompt: PromptFile, where: str) -> PromptFile:
    """A registered prompt is the one that runs, so it is refused and not redacted (P6-D7)."""
    if redact_text(prompt.system) != prompt.system:
        raise Refused(f"{where}: system: holds something that looks like a credential or address")
    return prompt
