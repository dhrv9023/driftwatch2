"""Joins the parts of ``eval run``: settings, dataset, target, evaluators, judge and results."""

import json
from pathlib import Path
from typing import Any

from driftwatch_core.events import Identifier
from driftwatch_core.settings import Settings
from driftwatch_evaluations import heldout, judge, runner
from driftwatch_evaluations.dataset import Dataset, Split, load
from driftwatch_evaluations.evaluators import Evaluator, deterministic
from driftwatch_evaluations.files import Refused, parse_json, read_text, write_text
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.evaluations import EvaluationWriter
from driftwatch_providers import (
    ModelProvider,
    OllamaProvider,
    ProviderError,
    StubProvider,
    make_provider,
)
from driftwatch_sample_rag.chunkset import chunking_id
from pydantic import TypeAdapter, ValidationError

from driftwatch_cli.target import SampleTarget


def judge_provider(settings: Settings) -> ModelProvider | None:
    """The judge has a context and an output limit of its own. None: no judge is configured."""
    if settings.judge_model == "none":
        return None
    if settings.model_provider == "stub":
        return StubProvider()
    return OllamaProvider(
        settings.ollama_url,
        chat_model=settings.judge_model,
        embedding_model=settings.embedding_model,
        timeout_s=settings.judge_timeout_ms / 1000,
        context_tokens=settings.judge_context_tokens,
        max_output_tokens=judge.MAX_OUTPUT_TOKENS,
    )


def latest_prompt(folder: Path) -> judge.Prompt:
    """The frozen prompt version, or version 1 as long as nothing is frozen."""
    path = folder / heldout.FREEZE
    version = "1"
    if path.exists():
        frozen: Any = parse_json(read_text(path), path.name)
        version = str(frozen.get("prompt_version")) if isinstance(frozen, dict) else ""
    if version not in judge.PROMPTS:
        raise Refused(f"{heldout.FREEZE}: unknown prompt version")
    return judge.PROMPTS[version]


def _held_out_hash(dataset: Dataset) -> str | None:
    files = dataset.manifest.files
    return next((f.sha256 for f in files if (f.kind, f.split) == ("judge_items", "held_out")), None)


def _with_judge(
    settings: Settings, dataset: Dataset, provider: ModelProvider | None
) -> tuple[dict[str, Any], Evaluator | None]:
    """How the judge is described in the run, and its evaluator. A missing model is no error."""
    if provider is None:
        return {"state": "off"}, None
    prompt = latest_prompt(dataset.folder)
    described: dict[str, Any] = {
        "state": "on",
        "provider": provider.name,
        "model": provider.chat_model,
        "prompt_id": judge.PROMPT_ID,
        "prompt_version": prompt.version,
    }
    try:
        identity = provider.identity(provider.chat_model)
    except ProviderError as error:
        described |= {"state": "unavailable", "reason": error.kind, "status": "ADVISORY"}
        advisory = True
    else:
        bound = judge.binding(identity, prompt, settings.judge_context_tokens)
        status = heldout.judge_status(dataset.folder, bound, _held_out_hash(dataset))
        advisory = status != "TRUSTED"
        described |= {"binding": bound.as_dict(), "status": status}
    return described, judge.JudgeGroundedness(
        provider, prompt, settings.eval_max_claims, advisory=advisory
    )


def run(
    settings: Settings,
    *,
    folder: Path,
    split: Split,
    repeats: int,
    project: str | None,
    output: Path,
    store: bool,
) -> runner.Run:
    """One complete run. Everything that can be refused is refused before the first model call."""
    _apart(output, folder)
    dataset = load(
        folder,
        chunking_id=chunking_id(settings.chunk_max_chars, settings.chunk_overlap_chars),
    )
    cases = dataset.cases(split)
    project_id = _project(project or settings.sample_project_id)
    writer = None
    engine = make_engine(settings) if store else None
    if engine is not None:
        writer = EvaluationWriter(engine)
    provider = make_provider(settings)
    judging = judge_provider(settings)
    target = SampleTarget(settings, provider)
    try:
        described = target.describe()  # Raises when the model of the application is missing.
        about_judge, judged = _with_judge(settings, dataset, judging)
        evaluators = [*deterministic(settings.eval_max_claims)]
        if judged is not None:
            evaluators.append(judged)
        advisory = [judged.name] if judged and about_judge["status"] != "TRUSTED" else []
        started = runner.start(
            project_id=project_id,
            kind="stub" if provider.name == "stub" else "live-model",
            dataset=runner.dataset_reference(dataset, split),
            target=described,
            judge=about_judge,
            evaluators=evaluators,
            cases=len(cases),
            repeats=repeats,
            advisory=advisory,
        )
        _write(output, started)  # An output that cannot be written is found before the work.
        if writer is None:
            runner.execute(started, cases, target, evaluators)
        else:
            writer.begin(started.as_dict(), [case.case_id for case in cases])
            runner.execute(
                started,
                cases,
                target,
                evaluators,
                sink=lambda item: writer.add(started.run_id, item.as_dict()),
            )
            writer.finish(
                started.run_id, started.finished_at or started.started_at, started.results_sha256
            )
        _write(output, started)
        return started
    finally:
        target.close()
        provider.close()
        if judging is not None:
            judging.close()
        if engine is not None:
            engine.dispose()


def _project(name: str) -> str:
    try:
        return TypeAdapter(Identifier).validate_python(name)
    except ValidationError:
        raise Refused("--project: not a valid project id") from None


def _apart(output: Path, folder: Path) -> None:
    """An output among the files of the dataset could replace one, or the record of the judge."""
    try:
        inside = output.resolve().is_relative_to(folder.resolve())
    except (OSError, ValueError) as error:
        raise Refused(f"--output: cannot be written ({type(error).__name__})") from None
    if inside:
        raise Refused("--output: must not be inside the dataset folder")


def _write(output: Path, run: runner.Run) -> None:
    try:
        write_text(output, json.dumps(run.as_dict(), indent=1, ensure_ascii=False) + "\n")
    except (OSError, ValueError) as error:  # ValueError: a path without a file name.
        raise Refused(f"--output: cannot be written ({type(error).__name__})") from None
