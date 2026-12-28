"""Register a release of the sample application: uv run --locked poe release-register --prompt FILE

Reads the prompt from FILE, the model and the embedding model from the provider in the settings,
and the retrieval settings; stores each as a version in PostgreSQL, then the release that names
the three (ADR-0022 D4 to D6). Registering the same again gives the same versions back.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from driftwatch_cli import releases
from driftwatch_cli.evaluation import valid_project
from driftwatch_core.settings import ConfigurationError, load_settings
from driftwatch_evaluations.dataset import Id
from driftwatch_evaluations.files import Refused
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_ingest.registry import Registry
from driftwatch_providers import ProviderError, make_provider
from pydantic import TypeAdapter, ValidationError


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--prompt", type=Path, required=True, help="a file of release/prompts")
    parser.add_argument("--name", default="sample-rag", help="default: %(default)s")
    parser.add_argument("--project", default=None, help="default: DRIFTWATCH_SAMPLE_PROJECT_ID")
    given = parser.parse_args(arguments)
    try:
        _register(given.prompt, given.name, given.project)
    except (ConfigurationError, Refused) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 4
    except (ProviderError, WriteFailed) as error:
        print(f"not ready: {error}", file=sys.stderr)
        return 3
    return 0


def _register(prompt: Path, name: str, project: str | None) -> None:
    settings = load_settings()
    try:
        TypeAdapter(Id).validate_python(name)
    except ValidationError:
        raise Refused("--name: not a valid name") from None
    owner = valid_project(project or settings.sample_project_id)
    content = releases.load_prompt(prompt)
    engine = make_engine(settings)
    provider = make_provider(settings)
    try:
        release, new = releases.register(
            Registry(engine),
            owner,
            name,
            content,
            releases.model_in_use(settings, provider),
            releases.retrieval_in_use(settings, provider),
        )
    finally:
        provider.close()
        engine.dispose()
    parts = {
        "prompt": release.content.prompt,
        "model": release.content.model,
        "retrieval": release.content.retrieval,
        "release": release.part,
    }
    for kind, part in parts.items():
        state = "new" if kind in new else "known"
        print(f"{kind} {part.reference}  {part.content_sha256}  {state}")
    if release.model.digest is None or release.retrieval.embedding_digest is None:
        print("digest unknown: this release can be registered, but it cannot pass the gate")


if __name__ == "__main__":
    sys.exit(main())
