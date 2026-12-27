"""Selecting, freezing and validating the judge (docs/phase-5/JUDGE-VALIDATION.md).

    uv run python scripts/judge_validation.py tune --model qwen2.5:7b --prompt 1
    uv run python scripts/judge_validation.py freeze --model qwen2.5:7b --prompt 1
    uv run python scripts/judge_validation.py held-out

``tune`` reads development items only. ``freeze`` fixes the judge, the pre-registration and both
label files by their hashes. ``held-out`` runs once: it writes its line to the ledger before the
first call, and a second run needs a reason. Every call is written down as soon as it is made.
"""

from __future__ import annotations

import argparse
import importlib
import json
import re
import statistics as numbers
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import labelling_kit
from build_dataset import FOLDER
from driftwatch_core.redaction import redact_text
from driftwatch_core.settings import Settings
from driftwatch_evaluations import heldout, judge, statistics
from driftwatch_evaluations.dataset import Category, Dataset, JudgeItem, Split, load
from driftwatch_evaluations.evaluators import Passage
from driftwatch_evaluations.files import Refused, canonical, file_hash, read_text, write_text
from driftwatch_providers import ChatResult, ModelProvider, OllamaProvider, ProviderError
from driftwatch_sample_rag import chunkset

ROOT: Final = labelling_kit.ROOT
PRE_REGISTRATION: Final = ROOT / "docs" / "phase-5" / "JUDGE-VALIDATION.md"
EVIDENCE: Final = ROOT / "docs" / "evidence" / "phase-5" / "judge"
PASSES: Final = 3
MIN_WELL_FORMED: Final = 57  # J3, of 60
MAX_MEDIAN_S: Final = 20.0  # J4
MIN_AVAILABLE_MB: Final = 1000  # J2
MIN_SAMPLES: Final = 0.9
LICENCES: Final = {  # J1, from the models' own licence files.
    "granite4:3b": "Apache-2.0",
    "phi4-mini": "MIT",
    "qwen2.5:1.5b": "Apache-2.0",
    "qwen2.5:7b": "Apache-2.0",
}

AUTHOR: Final = "qwen2.5:1.5b"  # Wrote most of the claims, so it is not preferred.
TIE: Final = 0.02

Sink = Callable[[dict[str, Any]], None]


class _Listening:
    """Keeps the raw text of the last answer for the record; ``judge.ask`` returns the verdict."""

    def __init__(self, provider: ModelProvider) -> None:
        self._provider = provider
        self.raw: str | None = None

    def __getattr__(self, name: str) -> Any:
        return getattr(self._provider, name)

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        self.raw = None
        reply = self._provider.chat(system, user, schema)
        self.raw = redact_text(reply.text[: judge.MAX_OUTPUT_CHARS])
        return reply


def calls(
    provider: ModelProvider,
    prompt: judge.Prompt,
    items: Sequence[JudgeItem],
    passes: int,
    sink: Sink,
) -> list[dict[str, Any]]:
    """Every item once in each pass. A failed call is a row like any other; none is repeated."""
    texts = {c.source_id: Passage(c.source_id, c.document_id, c.text) for c in _chunks()}
    listening: Any = _Listening(provider)
    rows = []
    for number in range(1, passes + 1):
        for item in items:
            passages = [texts[source] for source in item.sources]
            began = time.perf_counter()
            judged = judge.ask(listening, prompt, item.claim, passages)
            row = {"item_id": item.item_id, "pass": number, **asdict(judged)}
            row |= {"seconds": round(time.perf_counter() - began, 3), "raw": listening.raw}
            sink(row)
            rows.append(row)
    return rows


def _chunks() -> Sequence[Any]:
    return chunkset.frozen_chunks()


def scored(
    items: Sequence[JudgeItem], rows: Sequence[dict[str, Any]]
) -> tuple[list[statistics.Scored], int]:
    """The verdict of the majority for each labelled item, and the number of ``unsure`` ones."""
    given: dict[str, list[Category | None]] = {item.item_id: [] for item in items}
    for row in rows:
        given[row["item_id"]].append(row["verdict"])
    found, unsure = [], 0
    for item in items:
        if item.label == "unsure":
            unsure += 1
        else:
            verdict = statistics.majority(given[item.item_id])
            found.append(statistics.Scored(item.question_id, item.label, verdict))
    return found, unsure


def summary(items: Sequence[JudgeItem], rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    found, unsure = scored(items, rows)
    failures: dict[str, int] = {}
    for row in rows:
        if row["failure"] is not None:
            failures[row["failure"]] = failures.get(row["failure"], 0) + 1
    by_item: dict[str, set[str | None]] = {}
    for row in rows:
        by_item.setdefault(row["item_id"], set()).add(row["verdict"])
    return statistics.report(found, unsure) | {
        "calls": len(rows),
        "failed_calls": failures,
        "items_with_different_verdicts": sum(len(v) > 1 for v in by_item.values()),
        "median_seconds": round(numbers.median(row["seconds"] for row in rows), 3),
    }


# ---------------------------------------------------------------- memory (filter J2)


@dataclass(slots=True)
class Memory:
    """Available memory of Windows once per second."""

    samples: list[float] = field(default_factory=list)
    seconds: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        expected = int(self.seconds)
        return {
            "samples_mb": self.samples,
            "expected": expected,
            "valid": len(self.samples) >= MIN_SAMPLES * expected,
            "lowest_mb": min(self.samples, default=None),
        }


@contextmanager
def watched(read: Callable[[], float]) -> Iterator[Memory]:
    memory, stop, began = Memory(), threading.Event(), time.monotonic()

    def watch() -> None:
        while not stop.is_set():
            memory.samples.append(round(read(), 1))
            # From the start, so that a slow reading does not push all later ones back.
            stop.wait(max(0.0, began + len(memory.samples) - time.monotonic()))

    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    try:
        yield memory
    finally:
        stop.set()
        thread.join()
        memory.seconds = time.monotonic() - began


# ---------------------------------------------------------------- the three commands


def dataset_in(folder: Path) -> Dataset:
    return load(folder, chunking_id=chunkset.chunking_id())


def inputs(
    dataset: Dataset, provider: ModelProvider, prompt: judge.Prompt, context: int
) -> heldout.Inputs:
    return heldout.Inputs(
        pre_registration_sha256=file_hash(PRE_REGISTRATION),
        development_sha256=dataset.file("judge_items", "development").sha256,
        held_out_sha256=dataset.file("judge_items", "held_out").sha256,
        binding=judge.binding(provider.identity(provider.chat_model), prompt, context),
    )


def tune(
    folder: Path,
    provider: ModelProvider,
    prompt: judge.Prompt,
    context: int,
    output: Path,
    *,
    reason: str | None = None,
    memory: Callable[[], float] | None = None,
) -> dict[str, Any]:
    """One pass over the development items: a candidate of section 3, or a prompt version."""
    items = dataset_in(folder).judge_items("development")
    development = labelling_kit.split()
    heldout.check_development(
        [item.item_id for item in items],
        [item.item_id for item in items if item.question_id not in development],
    )
    run_id = str(uuid.uuid4())
    heldout.begin_tuning(folder, run_id, reason)
    bound = judge.binding(provider.identity(provider.chat_model), prompt, context)
    header = _header(run_id, "tune", "development", bound, prompt, provider)
    with _lines(output, header) as sink:
        if memory is None:
            found = summary(items, calls(provider, prompt, items, 1, sink))
        else:
            with watched(memory) as seen:
                rows = calls(provider, prompt, items, 1, sink)
            found = summary(items, rows) | {"memory": seen.as_dict()}
        found["filters"] = _filters(provider.chat_model, found)
        sink({"summary": found})
    return found


def _filters(model: str, found: dict[str, Any]) -> dict[str, bool | None]:
    well_formed = found["calls"] - sum(found["failed_calls"].values())
    memory = found.get("memory")
    enough = None
    if memory is not None and memory["valid"]:
        enough = memory["lowest_mb"] >= MIN_AVAILABLE_MB
    return {
        "J1_licence": model in LICENCES,
        "J2_memory": enough,  # None: not measured, or the run is invalid.
        "J3_form": well_formed >= MIN_WELL_FORMED,
        "J4_speed": found["median_seconds"] <= MAX_MEDIAN_S,
    }


def choose(candidates: dict[str, tuple[dict[str, Any], int]]) -> str | None:
    """The rule of section 3: model name to (summary of its run, size in bytes)."""
    passed = {
        model: (found["balanced_accuracy"], size)
        for model, (found, size) in candidates.items()
        if all(value is True for value in found["filters"].values())
        and found["balanced_accuracy"] is not None
    }
    if not passed:
        return None
    best = max(score for score, _ in passed.values())
    near = [model for model, (score, _) in passed.items() if best - score <= TIE + 1e-9]
    return min(near, key=lambda model: (model == AUTHOR, passed[model][1]))


def freeze(
    folder: Path, provider: ModelProvider, prompt: judge.Prompt, context: int
) -> dict[str, Any]:
    """ADR-0006 item 2: the hash of the held-out file must stand in the pre-registration."""
    fixed = inputs(dataset_in(folder), provider, prompt, context)
    if fixed.held_out_sha256 not in read_text(PRE_REGISTRATION):
        raise Refused(f"{PRE_REGISTRATION.name}: the hash of the held-out file is not recorded")
    if fixed.binding.digest is None:
        raise Refused("the model has no digest")
    record = fixed.as_dict() | {
        "prompt_version": prompt.version,
        "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    write_text(folder / heldout.FREEZE, json.dumps(record, indent=1) + "\n")
    return record


def held_out(
    folder: Path,
    provider: ModelProvider,
    prompt: judge.Prompt,
    context: int,
    output: Path,
    *,
    reason: str | None = None,
    committed: Callable[[Sequence[Path]], bool] | None = None,
) -> dict[str, Any]:
    """The one run of section 4 and its record. Nothing here can change the rule or the labels."""
    dataset = dataset_in(folder)
    fixed = inputs(dataset, provider, prompt, context)
    needed = [PRE_REGISTRATION, folder / heldout.FREEZE, folder / "dataset.json"]
    needed += [folder / file.name for file in dataset.manifest.files]
    if not (committed or in_git)(needed):
        raise Refused("the freeze, the pre-registration or the labels are not committed")
    run_id = str(uuid.uuid4())
    heldout.begin_held_out(folder, run_id, fixed, reason)
    items = dataset.judge_items("held_out")
    header = _header(run_id, "held-out", "held_out", fixed.binding, prompt, provider)
    with _lines(output, header) as sink:
        found = summary(items, calls(provider, prompt, items, PASSES, sink))
        found["rule_outcome"] = found["status"]
        found["labelled_by"] = dataset.manifest.labelled_by
        if found["status"] == "TRUSTED" and found["labelled_by"] != "human":
            found["status"] = "ADVISORY"  # Addendum of 2026-12-27 to the pre-registration.
        sink({"summary": found})
    record = {
        "status": found["status"],
        "rule_outcome": found["rule_outcome"],
        "labelled_by": found["labelled_by"],
        "binding": fixed.binding.as_dict(),
        "held_out_sha256": fixed.held_out_sha256,
        "dataset_sha256": dataset.sha256,
        "run_id": run_id,
        "metrics": found["metrics"],
        "labelled": found["labelled"],
        "unsure": found["unsure"],
        "annotators": 1,
    }
    write_text(folder / heldout.VALIDATION, json.dumps(record, indent=1) + "\n")
    return found


def in_git(paths: Sequence[Path]) -> bool:
    """Every file is tracked and has no change that is not committed."""
    names = [str(path) for path in paths]
    for command in (
        ["git", "ls-files", "--error-unmatch", "--", *names],
        ["git", "diff", "--quiet", "HEAD", "--", *names],
    ):
        done = subprocess.run(command, cwd=ROOT, capture_output=True, check=False)
        if done.returncode != 0:
            return False
    return True


def _header(
    run_id: str,
    action: str,
    split: Split,
    bound: judge.Binding,
    prompt: judge.Prompt,
    provider: ModelProvider,
) -> dict[str, Any]:
    return {
        "kind": "stub" if provider.name == "stub" else "live-model",
        "note": "Output of a language model about a public corpus.",
        "action": action,
        "split": split,
        "run_id": run_id,
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "prompt_version": prompt.version,
        "binding": bound.as_dict(),
        "chunking_id": chunkset.CHUNKING_ID,
    }


@contextmanager
def _lines(output: Path, header: dict[str, Any]) -> Iterator[Sink]:
    """A new file; an older run is never overwritten."""
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        file = output.open("x", encoding="utf-8", newline="\n")
    except FileExistsError:
        raise Refused(f"{output.name} exists; every run keeps its own file") from None
    with file:

        def sink(row: dict[str, Any]) -> None:
            file.write(canonical(row) + "\n")
            file.flush()

        sink(header)
        yield sink


def _provider(settings: Settings, model: str) -> OllamaProvider:
    return OllamaProvider(
        settings.ollama_url,
        chat_model=model,
        embedding_model=settings.embedding_model,
        timeout_s=settings.judge_timeout_ms / 1000,
        context_tokens=settings.judge_context_tokens,
        max_output_tokens=judge.MAX_OUTPUT_TOKENS,
    )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("action", choices=("tune", "freeze", "held-out"))
    parser.add_argument("--model", default=None)
    parser.add_argument("--prompt", default="1", choices=sorted(judge.PROMPTS))
    parser.add_argument("--reason", default=None)
    parser.add_argument("--memory", action="store_true", help="sample the memory of Windows")
    given = parser.parse_args(arguments)
    settings = Settings(model_provider="ollama")
    context = settings.judge_context_tokens
    model, prompt = given.model, judge.PROMPTS[given.prompt]
    try:
        if given.action == "held-out":
            frozen = json.loads(read_text(FOLDER / heldout.FREEZE))
            model, prompt = frozen["binding"]["model"], judge.PROMPTS[frozen["prompt_version"]]
        if model is None:
            raise Refused("--model is needed")
        provider = _provider(settings, model)
        try:
            if given.action == "freeze":
                shown = freeze(FOLDER, provider, prompt, context)
            elif given.action == "held-out":
                name = f"held-out-{len(heldout.ledger(FOLDER)) + 1}.jsonl"
                shown = held_out(
                    FOLDER, provider, prompt, context, EVIDENCE / name, reason=given.reason
                )
            else:
                name = f"dev-{re.sub(r'[^a-z0-9]+', '-', model)}-p{prompt.version}.jsonl"
                shown = tune(
                    FOLDER,
                    provider,
                    prompt,
                    context,
                    EVIDENCE / name,
                    reason=given.reason,
                    memory=_windows_memory if given.memory else None,
                )
        finally:
            provider.close()
    except (Refused, ProviderError) as error:
        print(f"refused: {error}")
        return 1
    shown.pop("memory", None)  # The samples are in the file.
    print(json.dumps(shown, indent=1))
    return 0


def _windows_memory() -> float:
    """From the measurement of Phase 2, which exists on Windows only and stops elsewhere."""
    return float(importlib.import_module("measure_p2_17").available_mb())


if __name__ == "__main__":
    sys.exit(main())
