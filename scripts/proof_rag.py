"""The Phase 3 integration proof: questions in, events and traces out (docs/phase-3/PLAN.md).

    uv run --locked poe proof-rag           # stub provider, no model needed
    uv run --locked poe proof-rag-live      # the real models in Ollama on this computer

It starts a throwaway Compose stack with the ``sample`` profile, asks the 20 seeded questions,
and compares every answer with its rows in PostgreSQL and its trace in Jaeger. Then it breaks
things on purpose. The record holds ids, counts, versions and checks: never a question, an answer
or a passage. The stack is removed afterwards; a model is unloaded only if this script loaded it.
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

from driftwatch_core.settings import Settings  # noqa: E402
from driftwatch_ingest.connections import make_engine, make_redis  # noqa: E402
from driftwatch_ingest.keys import StreamKeys  # noqa: E402
from driftwatch_ingest.reconcile import read_counts  # noqa: E402
from driftwatch_sample_rag.corpus import load_questions  # noqa: E402
from pydantic import SecretStr  # noqa: E402
from sample_client import (  # noqa: E402
    SAMPLE_SERVICES,
    ask,
    http,
    read_logs,
    ready,
    rows_of,
    tags_of,
    trace_of,
    until,
)
from stack import PROJECT_ID, Stack, free_port  # noqa: E402

OUT = ROOT / "docs" / "evidence" / "phase-3" / "outputs"
OLLAMA = "http://127.0.0.1:11434"
MARKER = "ibex-5508"  # In no document; it must not appear in a trace or a log.
ADDRESS = "someone@example.org"
EVENT_SPANS = {"request": "POST /v1/ask", "retrieval": "retrieval", "model_invocation": "chat "}


class Proof:
    def __init__(self) -> None:
        self.checks: dict[str, bool] = {}

    def check(self, name: str, passed: bool) -> None:
        self.checks[name] = self.checks.get(name, True) and passed
        if not passed:
            print(f"  FAILED: {name}")

    # ----- one answered question

    def question(self, stack: Stack, question_id: str, text: str) -> dict[str, Any]:
        status, body = ask(stack, text)
        record: dict[str, Any] = {"question_id": question_id, "status": status}
        record |= {name: body.get(name) for name in ("request_id", "trace_id", "error")}
        self.check("every question is answered", status == 200)
        if status != 200:
            return record
        rows = rows_of(stack, body["request_id"])
        spans = {span["operationName"]: span for span in trace_of(stack, body["trace_id"])}
        same = True
        for event_type, start in EVENT_SPANS.items():
            span = next(span for name, span in spans.items() if name.startswith(start))
            row = rows[event_type]
            same = same and row["span_id"] == span["spanID"]
            same = same and row["trace_id"] == body["trace_id"] == span["traceID"]
            same = same and tags_of(span)["driftwatch.request_id"] == row["request_id"]
        self.check("rows and spans have the same request, trace and span ids", same)
        call = rows["model_invocation"]
        tokens = call["input_tokens"], call["output_tokens"], call["total_tokens"]
        self.check("token counts are recorded", None not in tokens and min(tokens) > 0)
        self.check(
            "the event names the model that answered",
            (call["model_id"], call["model_version"])
            == (body["model"]["model"], body["model"]["digest"]),
        )
        retrieved = [passage["source_id"] for passage in body["retrieved"]]
        cited = [citation["source_id"] for citation in body["citations"]]
        self.check("only retrieved passages are cited", set(cited) <= set(retrieved))
        return record | {
            "retrieved": retrieved,
            "cited": cited,
            "tokens": dict(zip(("input", "output", "total"), tokens, strict=True)),
            "duration_ms": {name: float(row["duration_ms"]) for name, row in rows.items()},
        }

    # ----- content

    def content(self, stack: Stack) -> None:
        status, body = ask(stack, f"{MARKER} for {ADDRESS}: what is an alerting rule?")
        self.check("a question with an address is answered", status == 200)
        rows = rows_of(stack, body["request_id"])
        content = rows["request"]["content"] or {}
        text = str(content.get("input_text"))
        self.check(
            "captured content is stored and redacted",
            MARKER in text and ADDRESS not in text and "[REDACTED:email]" in text,
        )
        trace, logs = json.dumps(trace_of(stack, body["trace_id"])), read_logs(stack)
        answer = body["answer"][:40]
        leaked = any(word in trace + logs for word in (MARKER, ADDRESS, answer))
        self.check("no content in traces and logs", not leaked)

        stack.capture = ()
        stack.up("api", "worker", "sample-app")
        _wait_ready(stack)
        status, body = ask(stack, f"{MARKER} what is an alerting rule?")
        rows = rows_of(stack, body["request_id"])
        self.check(
            "without the allowlist no content is stored",
            status == 200 and MARKER not in json.dumps(rows),
        )

    # ----- failures

    def failure(self, stack: Stack, name: str, extra: dict[str, str], kind: str) -> dict[str, Any]:
        """One question against a provider that cannot answer."""
        before = stack.extra
        stack.extra = before | extra
        stack.up("sample-app")
        status, body = ask(stack)
        found = {"case": name, "status": status, "error": body.get("error")}
        found |= {name: body.get(name) for name in ("request_id", "trace_id")}
        expected = {"model_not_installed": 503, "unavailable": 503, "timeout": 504}[kind]
        rows = until(lambda: _any_rows(stack, body["request_id"]), "the error event")
        row = rows["request"]
        found |= {"event_status": row["status"], "event_error_type": row["error_type"]}
        self.check(f"failure: {name}", (status, row["error_type"]) == (expected, kind))
        stack.extra = before
        return found


def _any_rows(stack: Stack, request_id: str) -> dict[str, dict[str, Any]] | None:
    for expected in (3, 2):
        try:
            return rows_of(stack, request_id, expected, timeout=5)
        except TimeoutError:
            continue
    return None


def _wait_ready(stack: Stack) -> None:
    until(lambda: ready(stack)["state"] == "ready" or None, "the sample application", timeout=300)


def _reconcile(stack: Stack) -> dict[str, Any]:
    settings = Settings(
        redis_host="127.0.0.1",
        redis_port=stack.redis_port,
        redis_password=SecretStr(stack.redis_password),
        database_host="127.0.0.1",
        database_port=stack.postgres_port,
        database_password=SecretStr(stack.database_password),
    )
    client, engine = make_redis(settings), make_engine(settings)
    keys = StreamKeys.from_prefix(settings.stream_prefix)
    try:
        until(lambda: read_counts(client, keys, engine).in_stream == 0 or None, "drain")
        counts = read_counts(client, keys, engine)
    finally:
        client.close()
        engine.dispose()
    return {
        "accepted": counts.accepted,
        "persisted": counts.persisted,
        "dead_lettered": counts.dead_lettered,
        "rows": counts.rows,
        "balanced": counts.balanced,
    }


def _loaded() -> dict[str, float]:
    """Resident models and the share of each that is in GPU memory."""
    models = http(f"{OLLAMA}/api/ps")[1]["models"]
    return {m["name"]: round(m["size_vram"] / m["size"], 3) for m in models}


def _unload(mine: set[str]) -> None:
    """Asks until they are gone: a request that was cut off can still be loading its model."""
    deadline = time.monotonic() + 60
    quiet = 0
    while quiet < 3 and time.monotonic() < deadline:
        left = {name for name in _loaded() if name.removesuffix(":latest") in mine}
        for name in left:
            path = "embed" if "embed" in name or "minilm" in name else "generate"
            http(f"{OLLAMA}/api/{path}", {"model": name, "keep_alive": 0, "input": ""})
        quiet = 0 if left else quiet + 1
        time.sleep(1)
    if quiet < 3:
        print("WARNING: a model of this proof is still loaded", file=sys.stderr)


def _commit() -> str:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout

    changed = [line for line in git("status", "--porcelain").splitlines() if "evidence" not in line]
    return git("rev-parse", "--short", "HEAD").strip() + ("+changes" if changed else "")


def _connectivity(stack: Stack) -> int:
    """HTTP status of Ollama, asked from inside the application's container (gate P3-10)."""
    code = (
        "import urllib.request as u;"
        "print(u.urlopen('http://host.docker.internal:11434/api/version', timeout=5).status)"
    )
    return int(stack.compose("exec", "-T", "sample-app", "python", "-c", code))


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase 3 integration proof")
    parser.add_argument("--live", action="store_true", help="use Ollama instead of the stub")
    parser.add_argument("--chat-model", default="qwen2.5:1.5b")
    parser.add_argument("--embedding-model", default="nomic-embed-text:v1.5")
    options = parser.parse_args()
    kind = "live-model" if options.live else "stub"
    extra = {"DW_MODEL_PROVIDER": "ollama" if options.live else "stub"}
    if options.live:
        extra |= {"DW_CHAT_MODEL": options.chat_model}
        extra |= {"DW_EMBEDDING_MODEL": options.embedding_model}
    before = _loaded() if options.live else {}
    proof = Proof()
    record: dict[str, Any] = {
        "evidence_kind": kind,
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": _commit(),
        "models_resident_before": before,
    }
    try:
        with Stack(services=SAMPLE_SERVICES, capture=(PROJECT_ID,), extra=extra) as stack:
            _wait_ready(stack)
            questions = load_questions()
            record["questions"] = [
                proof.question(stack, q.question_id, q.question) for q in questions
            ]
            _, body = ask(stack)
            record["model"] = body["model"]
            record["retrieval_config_version"] = body["retrieval_config_version"]
            trace = trace_of(stack, body["trace_id"])
            if options.live:
                record["gpu_share"] = _loaded()
                record["ollama_status_from_container"] = _connectivity(stack)
                proof.check(
                    "the container reaches Ollama on the host",
                    record["ollama_status_from_container"] == 200,
                )
            proof.content(stack)
            missing = {"DW_MODEL_PROVIDER": "ollama", "DW_CHAT_MODEL": "driftwatch-none:missing"}
            closed = {
                "DW_MODEL_PROVIDER": "ollama",
                "DW_OLLAMA_URL": f"http://host.docker.internal:{free_port()}",
            }
            cases = [("Ollama is not running", closed, "unavailable")]
            if options.live:
                cases.append(("the model is not installed", missing, "model_not_installed"))
                cases.append(("the model is too slow", {"DW_MODEL_TIMEOUT_MS": "300"}, "timeout"))
            record["failures"] = [proof.failure(stack, *case) for case in cases]
            record["reconciliation"] = _reconcile(stack)
            proof.check("counts are balanced", record["reconciliation"]["balanced"])
            proof.check("nothing was dead-lettered", not record["reconciliation"]["dead_lettered"])
    finally:
        if options.live:
            _unload({options.chat_model, options.embedding_model} - set(before))
    record["checks"] = proof.checks
    record["passed"] = all(proof.checks.values())
    OUT.mkdir(parents=True, exist_ok=True)
    for name, value in ((f"proof-{kind}.json", record), (f"trace-{kind}.json", trace)):
        (OUT / name).write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name, passed in proof.checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(f"{kind}: {'PASSED' if record['passed'] else 'FAILED'}")
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
