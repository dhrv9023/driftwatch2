"""Answer quality of the candidate models (docs/phase-3/MODEL-SELECTION.md, sections 3 and 4).

    uv run python scripts/select_model.py embedding
    uv run python scripts/select_model.py chat --embedding-model <the chosen one>

It runs the application's own pipeline against a throwaway PostgreSQL and the Ollama of this
computer. It covers the filters F1 to F3 and the score. The filters that need a quiet computer
(F4 to F7) belong to the measurement block. An answer is scored in memory and never written.
"""

import argparse
import json
import re
import statistics
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

from driftwatch_core.settings import Settings  # noqa: E402
from driftwatch_providers import ProviderError, make_provider  # noqa: E402
from driftwatch_sample_rag.corpus import Question, load_questions  # noqa: E402
from driftwatch_sample_rag.pipeline import Pipeline  # noqa: E402
from driftwatch_sample_rag.store import PgStore, make_engine  # noqa: E402
from driftwatch_sample_rag.telemetry import EventSender, Tracing  # noqa: E402
from pydantic import SecretStr  # noqa: E402
from sample_client import http, until  # noqa: E402
from stack import Stack  # noqa: E402

OUT = ROOT / "docs" / "evidence" / "phase-3" / "outputs"
OLLAMA = "http://127.0.0.1:11434"
LICENCES = {  # From the models' own licence files (PLAN section 3.3).
    "granite4:3b": "Apache-2.0",
    "phi4-mini": "MIT",
    "qwen2.5:1.5b": "Apache-2.0",
    "qwen2.5:7b": "Apache-2.0",
    "qwen2.5:3b": "Qwen Research",
}
ACCEPTED_LICENCES = {"Apache-2.0", "MIT", "BSD-3-Clause"}  # F1
MIN_GPU_SHARE = 0.99  # F2
MIN_WELL_FORMED = 57  # F3, of 60
REPETITIONS = 3
EMBEDDING_MODELS = ("nomic-embed-text:v1.5", "all-minilm:l6-v2")


@dataclass(frozen=True, slots=True)
class Scored:
    question_id: str
    well_formed: bool
    facts: float
    cited: bool
    seconds: float


def facts_found(answer: str, required: Sequence[Sequence[str]]) -> float:
    """The share of required facts whose text, in any accepted spelling, is in the answer."""
    text = _normal(answer)
    return sum(any(_normal(form) in text for form in forms) for forms in required) / len(required)


def _normal(text: str) -> str:
    return re.sub(r"\s+", " ", text).casefold().strip()


def score(results: Sequence[Scored]) -> float:
    """0.7 x facts + 0.3 x citations. A failed or malformed answer counts as 0 on both."""
    facts = statistics.mean(r.facts for r in results)
    cited = statistics.mean(r.cited for r in results)
    return round(0.7 * facts + 0.3 * cited, 4)


def judge(question: Question, status: int, body: dict[str, Any], seconds: float) -> Scored:
    if status != 200:
        return Scored(question.question_id, False, 0.0, False, seconds)
    documents = {citation["document_id"] for citation in body["citations"]}
    return Scored(
        question.question_id,
        True,
        facts_found(body["answer"], question.required_facts),
        bool(documents & set(question.expected_documents)),
        seconds,
    )


# ----- Ollama


def resident() -> dict[str, float]:
    models = http(f"{OLLAMA}/api/ps")[1]["models"]
    return {m["name"]: round(m["size_vram"] / m["size"], 3) for m in models}


def details(model: str) -> dict[str, Any]:
    name = model if ":" in model else f"{model}:latest"
    for item in http(f"{OLLAMA}/api/tags")[1]["models"]:
        if item["name"] == name:
            return {"tag": model, "digest": item["digest"], "size_bytes": item["size"]}
    raise SystemExit(f"{model} is not installed")


def unload(model: str) -> None:
    path, field = ("embed", "input") if model in EMBEDDING_MODELS else ("generate", "prompt")
    http(f"{OLLAMA}/api/{path}", {"model": model, field: "", "keep_alive": 0})
    deadline = time.monotonic() + 30
    while any(name.startswith(model) for name in resident()) and time.monotonic() < deadline:
        time.sleep(0.5)


def speed(model: str) -> dict[str, float]:
    """Load time and generation speed with the fixed prompt of P2-17. Informational."""
    body = {
        "model": model,
        "prompt": "Count from 1 to 20, separated by commas.",
        "stream": False,
        "keep_alive": "10m",
        "options": {"num_ctx": 4096, "num_predict": 128, "temperature": 0, "seed": 42},
    }
    reply = http(f"{OLLAMA}/api/generate", body)[1]
    return {
        "load_s": round(reply["load_duration"] / 1e9, 2),
        "tokens_per_s": round(reply["eval_count"] / (reply["eval_duration"] / 1e9), 1),
    }


# ----- the application's pipeline


def settings_for(stack: Stack, chat: str, embedding: str) -> Settings:
    return Settings(
        database_host="127.0.0.1",
        database_port=stack.postgres_port,
        database_password=SecretStr(stack.database_password),
        model_provider="ollama",
        chat_model=chat,
        embedding_model=embedding,
    )


def with_pipeline[T](settings: Settings, work: Callable[[Pipeline], T]) -> T:
    provider, engine = make_provider(settings), make_engine(settings)
    tracing = Tracing(settings)  # Export is off: nothing leaves this process.
    try:
        sender = EventSender(settings, None)
        return work(Pipeline(settings, provider, PgStore(engine), tracing, sender))
    finally:
        tracing.shutdown()
        provider.close()
        engine.dispose()


def hits(settings: Settings) -> dict[str, list[str]]:
    """For each question, the documents of the four retrieved passages. No chat model is used."""

    def work(pipeline: Pipeline) -> dict[str, list[str]]:
        config = pipeline.ensure_index()
        found: dict[str, list[str]] = {}
        for question in load_questions():
            vector = pipeline._provider.embed([question.question], "query").vectors[0]
            passages = pipeline._store.search(
                config.index_version, vector, config.top_k, config.min_similarity
            )
            found[question.question_id] = [passage.document_id for passage in passages]
        return found

    return with_pipeline(settings, work)


def compare_embeddings(stack: Stack) -> dict[str, Any]:
    results: dict[str, Any] = {}
    for model in EMBEDDING_MODELS:
        entry = details(model)
        settings = settings_for(stack, "granite4:3b", model)
        try:
            first, second = hits(settings), hits(settings)
        except ProviderError as error:
            results[model] = entry | {"failed": f"{error.kind}: {error.reason}"}
            continue
        finally:
            unload(model)
        good = [
            q.question_id
            for q in load_questions()
            if set(q.expected_documents) & set(first[q.question_id])
        ]
        results[model] = entry | {
            "hit_rate_at_4": len(good) / len(first),
            "missed": sorted(set(first) - set(good)),
            "second_pass_identical": first == second,
        }
    return results


def try_chat_model(stack: Stack, model: str, embedding: str) -> dict[str, Any]:
    entry = details(model) | {"licence": LICENCES[model]}
    entry["F1_licence"] = LICENCES[model] in ACCEPTED_LICENCES
    entry |= speed(model)
    share = next(value for name, value in resident().items() if name.startswith(model))
    entry |= {"gpu_share": share, "F2_fits_gpu": share >= MIN_GPU_SHARE}
    if not entry["F2_fits_gpu"]:
        return entry | {"stopped": "does not fit the GPU (procedure section 1)"}

    def work(pipeline: Pipeline) -> list[list[Scored]]:
        pipeline.ensure_index()
        passes = []
        for _ in range(REPETITIONS):
            results = []
            for question in load_questions():
                began = time.perf_counter()
                outcome = pipeline.ask(question.question)
                seconds = time.perf_counter() - began
                results.append(judge(question, outcome.status, dict(outcome.body), seconds))
            passes.append(results)
        return passes

    passes = with_pipeline(settings_for(stack, model, embedding), work)
    everything = [result for results in passes for result in results]
    well_formed = sum(result.well_formed for result in everything)
    seconds = sorted(result.seconds for result in everything)
    return entry | {
        "gpu_share_with_embedding_model": resident(),
        "well_formed": f"{well_formed} of {len(everything)}",
        "F3_structured_output": well_formed >= MIN_WELL_FORMED,
        "score_per_repetition": [score(results) for results in passes],
        "score_median": statistics.median(score(results) for results in passes),
        "facts_per_repetition": [
            round(statistics.mean(r.facts for r in results), 4) for results in passes
        ],
        "citations_per_repetition": [
            round(statistics.mean(r.cited for r in results), 4) for results in passes
        ],
        "questions_below_full_facts": sorted({r.question_id for r in everything if r.facts < 1}),
        "seconds_informational": {
            "median": round(statistics.median(seconds), 2),
            "p95": round(seconds[round(0.95 * (len(seconds) - 1))], 2),
            "max": round(seconds[-1], 2),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase 3 model selection (gate P3-11)")
    parser.add_argument("part", choices=("embedding", "chat"))
    parser.add_argument("--embedding-model", choices=EMBEDDING_MODELS)
    options = parser.parse_args()
    if options.part == "chat" and options.embedding_model is None:
        parser.error("the embedding model is chosen first (section 3)")
    foreign = resident()
    if foreign:
        sys.exit("a model of another session is loaded; nothing was started")
    git = ["git", "rev-parse", "--short", "HEAD"]
    record: dict[str, Any] = {
        "evidence_kind": "live-model",
        "part": options.part,
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": subprocess.run(git, cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        "ollama": http(f"{OLLAMA}/api/version")[1]["version"],
        "resident_before": foreign,
    }
    with Stack(services=("postgres", "migrate")) as stack:
        # No service here depends on the migration, so Compose does not wait for its end.
        head = "SELECT version_num FROM alembic_version WHERE version_num >= '0002'"
        until(
            lambda: (
                (stack.compose("ps", "-q", "migrate").strip() == "" and stack.psql(head)) or None
            ),
            "db",
        )
        if options.part == "embedding":
            record["models"] = compare_embeddings(stack)
        else:
            record["embedding_model"] = options.embedding_model
            record["models"] = {}
            for model in LICENCES:
                print(f"{model} ...", flush=True)
                try:
                    record["models"][model] = try_chat_model(stack, model, options.embedding_model)
                finally:
                    unload(model)
                    unload(options.embedding_model)
    record["resident_after"] = resident()
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"model-selection-{options.part}.json"
    if target.exists():
        target = target.with_stem(f"{target.stem}-{int(time.time())}")  # Every run is kept.
    target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(record["models"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
