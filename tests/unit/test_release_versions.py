"""What a registered version holds, and a release made of three (gate P6-1, ADR-0022 D4 to D7)."""

import json
import secrets
from pathlib import Path
from typing import Any

import httpx
import pytest
import register_release
from driftwatch_cli import releases
from driftwatch_core.settings import Settings, load_settings
from driftwatch_evaluations.files import Refused, text_hash
from driftwatch_evaluations.release.versions import (
    MAX_PROMPT_CHARS,
    ModelContent,
    content_hash,
    content_text,
    parse_reference,
)
from driftwatch_ingest.registry import Corrupt, NotRegistrable, Registry, Version
from driftwatch_providers import ModelIdentity, OllamaProvider, ProviderError, StubProvider
from driftwatch_sample_rag import prompt

ROOT = Path(__file__).parents[2]
PROMPTS = ROOT / "release" / "prompts"


class MemoryRegistry(Registry):
    """The rules of the numbers without a database. PostgreSQL has its own integration tests."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str, str], list[Version]] = {}

    def register(self, project_id: str, kind: str, name: str, content: str) -> tuple[Version, bool]:
        if len(content) > 65_536:
            raise NotRegistrable("content larger than 65536 bytes")
        rows = self.rows.setdefault((project_id, kind, name), [])
        for row in rows:
            if row.content == content:
                return row, False
        rows.append(Version(kind, name, len(rows) + 1, content, text_hash(content)))
        return rows[-1], True

    def get(self, project_id: str, kind: str, name: str, version: int) -> Version | None:
        rows = self.rows.get((project_id, kind, name), [])
        return rows[version - 1] if 1 <= version <= len(rows) else None


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("DRIFTWATCH_MODEL_PROVIDER", "stub")
    return load_settings(env_file=None)


def _prompt(tmp_path: Path, **changes: Any) -> Path:
    value = {"format": "driftwatch-prompt/1", "prompt_id": "p", "label": "1", "system": "Answer."}
    path = tmp_path / "prompt.json"
    path.write_text(json.dumps(value | changes), encoding="utf-8")
    return path


def _register(
    registry: Registry,
    settings: Settings,
    path: Path,
    *,
    provider: Any = None,
    project: str = "one",
) -> tuple[Any, list[str]]:
    provider = provider or StubProvider()
    return releases.register(
        registry,
        project,
        "sample-rag",
        releases.load_prompt(path),
        releases.model_in_use(settings, provider),
        releases.retrieval_in_use(settings, provider),
    )


# ----- content


def test_the_baseline_file_is_the_prompt_of_the_application() -> None:
    content = releases.load_prompt(PROMPTS / "baseline.json")
    assert (content.prompt_id, content.label, content.system) == (
        prompt.PROMPT_ID,
        prompt.VERSION,
        prompt.SYSTEM,
    )
    assert content.user_form == (
        '<passage id="{source_id}">\n{text}\n</passage>\n\nQuestion: {question}'
    )


@pytest.mark.parametrize("name", ["baseline", "degraded", "reworded"])
def test_every_prompt_file_of_the_repository_can_be_registered(name: str) -> None:
    assert releases.load_prompt(PROMPTS / f"{name}.json").system


def test_the_hash_does_not_depend_on_line_ends_or_the_order_of_fields(tmp_path: Path) -> None:
    path = _prompt(tmp_path, system="One.\nTwo é.")
    first = releases.load_prompt(path)
    value = json.loads(path.read_text(encoding="utf-8"))
    text = json.dumps(dict(reversed(value.items())), indent=4, ensure_ascii=False)
    path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    assert content_hash(releases.load_prompt(path)) == content_hash(first)
    assert json.loads(content_text(first)) == first.as_dict()


@pytest.mark.parametrize(
    ("changes", "place"),
    [
        ({"extra": 1}, "extra"),
        ({"format": "driftwatch-prompt/2"}, "format"),
        ({"prompt_id": ""}, "prompt_id"),
        ({"prompt_id": "a b"}, "prompt_id"),
        ({"label": 1}, "label"),
        ({"system": "  "}, "system"),
        ({"system": None}, "system"),
        ({"system": "x" * (MAX_PROMPT_CHARS + 1)}, "system"),
    ],
)
def test_a_prompt_of_another_form_is_refused(
    tmp_path: Path, changes: dict[str, Any], place: str
) -> None:
    with pytest.raises(Refused, match=f"prompt.json: {place}: "):
        releases.load_prompt(_prompt(tmp_path, **changes))


@pytest.mark.parametrize("length", [1, MAX_PROMPT_CHARS - 1, MAX_PROMPT_CHARS])
def test_a_prompt_up_to_the_limit_is_taken(tmp_path: Path, length: int) -> None:
    assert len(releases.load_prompt(_prompt(tmp_path, system="x" * length)).system) == length


def _canaries() -> list[str]:
    """Built here, never written down: shapes that the redaction of Phase 4 knows."""
    word = secrets.token_hex(16)
    return [
        "password" + "=" + word,
        "Authorization: " + "Bearer " + word,
        "someone" + "@" + "example" + ".org",
    ]


@pytest.mark.parametrize("which", range(3))
def test_a_prompt_with_a_credential_or_address_is_refused_and_not_shown(
    tmp_path: Path, which: int
) -> None:
    canary = _canaries()[which]
    with pytest.raises(Refused, match="credential or address") as refusal:
        releases.load_prompt(_prompt(tmp_path, system=f"Use {canary} here."))
    assert canary not in str(refusal.value)


# ----- references


@pytest.mark.parametrize(
    ("text", "expected"),
    [("a@1", ("a", 1)), ("qwen2.5:3b@12", ("qwen2.5:3b", 12)), ("x@999999999", ("x", 999999999))],
)
def test_a_reference_is_a_name_and_a_number(text: str, expected: tuple[str, int]) -> None:
    assert parse_reference(text, "--baseline") == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "a",
        "a@",
        "@1",
        "a@0",
        "a@01",
        "a@-1",
        "a@1\n",
        "a@1000000000",
        "a@1@2",
        "é@1",
        "a@\u0661",
    ],
)
def test_anything_else_is_refused_without_showing_it(text: str) -> None:
    with pytest.raises(Refused) as refusal:
        parse_reference(text, "--baseline")
    assert str(refusal.value) == "--baseline: must be a name, @ and a version number"


# ----- a release


def test_a_release_is_registered_once_and_found_again(settings: Settings, tmp_path: Path) -> None:
    registry = MemoryRegistry()
    path = _prompt(tmp_path)
    first, new = _register(registry, settings, path)
    assert new == ["prompt", "model", "retrieval", "release"]
    assert _register(registry, settings, path) == (first, [])
    assert releases.find(registry, "one", "sample-rag", 1) == first
    second, new = _register(registry, settings, _prompt(tmp_path, system="Other."))
    assert new == ["prompt", "release"]
    assert second.part.reference == "sample-rag@2"
    assert releases.find(registry, "one", "sample-rag", 1) == first


def test_a_release_of_another_project_is_unknown(settings: Settings, tmp_path: Path) -> None:
    registry = MemoryRegistry()
    _register(registry, settings, _prompt(tmp_path))
    assert releases.find(registry, "two", "sample-rag", 1) is None
    assert releases.find(registry, "one", "sample-rag", 2) is None


class Changing(StubProvider):
    digest: str | None = "one"
    version: str | None = "0.1"

    def identity(self, model: str) -> ModelIdentity:
        return ModelIdentity(self.name, model, self.digest)

    def runtime(self) -> str | None:
        return self.version


def test_a_model_pulled_again_or_a_new_runtime_is_a_new_version(
    settings: Settings, tmp_path: Path
) -> None:
    registry, provider, path = MemoryRegistry(), Changing(), _prompt(tmp_path)
    _register(registry, settings, path, provider=provider)
    provider.digest = "two"
    release, new = _register(registry, settings, path, provider=provider)
    assert new == ["model", "retrieval", "release"]
    assert release.content.model.version == 2
    provider.version = "0.2"
    assert _register(registry, settings, path, provider=provider)[1] == ["model", "release"]


def test_what_the_provider_does_not_say_is_recorded_as_unknown(
    settings: Settings, tmp_path: Path
) -> None:
    registry, provider = MemoryRegistry(), Changing()
    provider.digest = provider.version = None
    release = _register(registry, settings, _prompt(tmp_path), provider=provider)[0]
    assert (release.model.digest, release.model.runtime) == (None, None)
    assert release.retrieval.embedding_digest is None
    assert '"digest":null' in content_text(release.model)


def test_a_missing_model_is_not_registered(settings: Settings) -> None:
    class Without(StubProvider):
        chat_model = "missing"

        def identity(self, model: str) -> ModelIdentity:
            raise ProviderError("model_not_installed", model, "no")

    with pytest.raises(ProviderError):
        releases.model_in_use(settings, Without())


@pytest.mark.parametrize("kind", ["prompt", "model", "retrieval"])
def test_a_part_that_is_gone_or_different_is_corrupt(
    settings: Settings, tmp_path: Path, kind: str
) -> None:
    registry = MemoryRegistry()
    _register(registry, settings, _prompt(tmp_path))
    key = next(key for key in registry.rows if key[1] == kind)
    kept = registry.rows.pop(key)
    with pytest.raises(Corrupt):
        releases.find(registry, "one", "sample-rag", 1)
    registry.rows[key] = [Version(kind, key[2], 1, kept[0].content, "0" * 64)]
    with pytest.raises(Corrupt):
        releases.find(registry, "one", "sample-rag", 1)
    registry.rows[key] = [Version(kind, key[2], 1, "[]", kept[0].content_sha256)]
    with pytest.raises(Corrupt):
        releases.find(registry, "one", "sample-rag", 1)


def test_content_that_is_too_large_is_refused(settings: Settings, tmp_path: Path) -> None:
    class Small(MemoryRegistry):
        def register(self, *_: Any) -> tuple[Version, bool]:
            raise NotRegistrable("content larger than 65536 bytes")

    with pytest.raises(Refused, match="prompt: content larger"):
        _register(Small(), settings, _prompt(tmp_path))


# ----- the runtime's version, through the real client


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ({"version": "0.40.26"}, "0.40.26"),
        ({}, None),
        ({"version": 1}, None),
        ({"version": ""}, None),
    ],
)
def test_ollama_says_its_version_or_nothing(reply: dict[str, Any], expected: str | None) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        assert (request.method, request.url.path) == ("GET", "/api/version")
        return httpx.Response(200, json=reply)

    provider = OllamaProvider(
        "http://127.0.0.1:1",
        chat_model="a",
        embedding_model="b",
        timeout_s=1,
        context_tokens=1,
        max_output_tokens=1,
        transport=httpx.MockTransport(answer),
    )
    assert provider.runtime() == expected
    provider.close()


# ----- the script


def test_the_script_refuses_before_it_needs_a_service(
    settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    path = str(_prompt(tmp_path))
    assert register_release.main(["--prompt", "missing.json"]) == 4
    assert register_release.main(["--prompt", path, "--name", "a b"]) == 4
    assert register_release.main(["--prompt", path, "--project", "a b"]) == 4
    out = capsys.readouterr()
    assert out.out == ""
    assert "a b" not in out.err


def test_the_content_of_a_model_is_strict() -> None:
    value = {
        "provider": "stub",
        "model": "m",
        "digest": None,
        "runtime": None,
        "parameters": {"temperature": 0, "seed": 1, "context_tokens": 1, "max_output_tokens": 1},
    }
    assert ModelContent.model_validate(value).digest is None
    del value["digest"]
    with pytest.raises(ValueError, match="digest"):
        ModelContent.model_validate(value)  # Unknown must be said, not left out.
