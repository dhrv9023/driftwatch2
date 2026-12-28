"""The Phase 6 proof: the release gate end to end, with outages and kills (PLAN section 7).

    uv run --locked poe proof-release

It starts a throwaway stack, registers three releases with the real script and runs the real
``driftwatch release check``. No model runs: the first check uses the stub, the others a small
server on this computer that speaks Ollama's API. The command cannot tell that server from
Ollama, so those decisions call themselves ``live-model``; this record says ``stub``. It holds
counts, codes and checks, never an answer or a passage. The stack is removed afterwards.

With GITHUB_STEP_SUMMARY set, the report of the first check goes there (gate P6-12).
"""

import hashlib
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Final, Self

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import httpx  # noqa: E402
import proof_rag as phase3  # noqa: E402
from driftwatch_core.database_role import APPEND_ONLY  # noqa: E402
from driftwatch_core.settings import Settings  # noqa: E402
from driftwatch_evaluations.release.saved import ARMS, sealed  # noqa: E402
from driftwatch_ingest.connections import make_engine  # noqa: E402
from driftwatch_providers import StubProvider  # noqa: E402
from pydantic import SecretStr  # noqa: E402
from sample_client import until  # noqa: E402
from sqlalchemy.exc import DBAPIError  # noqa: E402
from stack import PROJECT_ID, Stack  # noqa: E402

OUT: Final = ROOT / "docs" / "evidence" / "phase-6" / "outputs" / "proof-release.json"
DATASET: Final = ROOT / "datasets" / "rag"
POLICY: Final = ROOT / "release" / "policies" / "stub-2.json"
PROMPTS: Final = ROOT / "release" / "prompts"
COMMAND: Final = str(Path(sys.executable).with_name("driftwatch"))
OTHER: Final = "other-project"
MODELS: Final = {"fake-chat:1": "completion", "fake-embed:1": "embedding"}
UNKNOWN: Final = "00000000-0000-4000-8000-000000000000"


def _system(name: str) -> str:
    return str(json.loads((PROMPTS / f"{name}.json").read_text("utf-8"))["system"])


class FakeOllama:
    """The part of Ollama's API that the gate uses. Off the subject for the degraded prompt."""

    def __init__(self) -> None:
        self.chats = 0
        self.digest = "sha-1"
        self.fault: Callable[[int], int | None] = lambda _: None
        self.say: str | None = None  # Added to every answer.
        self.delay_s = 0.0
        stub, outer, degraded = StubProvider(), self, _system("degraded")

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return None

            def do_GET(self) -> None:
                if self.path == "/api/version":
                    return self.reply(200, {"version": "0.0-fake"})
                listed = [{"name": name, "digest": outer.digest} for name in MODELS]
                return self.reply(200, {"models": listed})

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/api/show":
                    return self.reply(200, {"capabilities": [MODELS[body["model"]]]})
                if self.path == "/api/embed":
                    vectors = stub.embed(body["input"], "document").vectors
                    return self.reply(200, {"embeddings": vectors, "prompt_eval_count": 1})
                outer.chats += 1
                status = outer.fault(outer.chats)
                if status is not None:
                    return self.reply(status, {"error": "fault"})
                time.sleep(outer.delay_s)
                system, user = (message["content"] for message in body["messages"])
                value = json.loads(stub.chat(system, user, body["format"]).text)
                if system == degraded:
                    value = {"answer": "Bananas are yellow fruit from trees.", "citations": []}
                if outer.say is not None:
                    value["answer"] += f" {outer.say}"
                message = {"message": {"role": "assistant", "content": json.dumps(value)}}
                counts = {"prompt_eval_count": 1, "eval_count": 1, "done_reason": "stop"}
                return self.reply(200, message | counts)

            def reply(self, status: int, value: dict[str, Any]) -> None:
                data = json.dumps(value).encode()
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:
                    pass  # The command was killed.

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._thread.join()
        self._server.server_close()

    @property
    def settings(self) -> dict[str, str]:
        return {
            "DRIFTWATCH_MODEL_PROVIDER": "ollama",
            "DRIFTWATCH_OLLAMA_URL": f"http://127.0.0.1:{self._server.server_address[1]}",
            "DRIFTWATCH_CHAT_MODEL": "fake-chat:1",
            "DRIFTWATCH_EMBEDDING_MODEL": "fake-embed:1",
        }


class Proof(phase3.Proof):
    def __init__(self, stack: Stack, other: str, folder: Path, ollama: FakeOllama) -> None:
        super().__init__()
        self.stack = stack
        self.folder = folder
        self.ollama = ollama
        self.mine = {"Authorization": f"Bearer {stack.token}"}
        self.other = {"Authorization": f"Bearer {other}"}
        self.scenarios: dict[str, Any] = {}
        self.log = folder / "commands.log"

    def scenario(self, name: str, act: Callable[[], dict[str, Any]]) -> None:
        print(f"- {name}", flush=True)
        self.ollama.chats, self.ollama.fault, self.ollama.delay_s = 0, lambda _: None, 0.0
        self.ollama.say = None
        self.scenarios[name] = act()

    # ----- the command

    def start(self, program: list[str], settings: dict[str, str]) -> subprocess.Popen[bytes]:
        base = {k: v for k, v in os.environ.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
        # To a file: a pipe that nobody reads would stop the command once it is full.
        with self.log.open("ab") as log:
            return subprocess.Popen(
                program,
                cwd=self.folder,  # Without the .env file of this computer.
                env=base | self.stack.settings_env() | self.ollama.settings | settings,
                stdout=log,
                stderr=subprocess.STDOUT,
            )

    def run(self, program: list[str], settings: dict[str, str]) -> int:
        return self.start(program, settings).wait(timeout=600)

    @property
    def said(self) -> str:
        """The output and the log of every command so far."""
        return self.log.read_text("utf-8", "replace")

    def register(self, prompt: str, *more: str, **settings: str) -> int:
        script = [sys.executable, str(ROOT / "scripts" / "register_release.py")]
        return self.run([*script, "--prompt", str(PROMPTS / f"{prompt}.json"), *more], settings)

    def arguments(self, output: str, *more: str) -> list[str]:
        given = ("--dataset", str(DATASET), "--policy", str(POLICY), "--output", output)
        return [COMMAND, "release", "check", *given, *more]

    def gate(self, output: str, number: int, **settings: str) -> int:
        releases = ("--baseline", "sample-rag@1", "--candidate", f"sample-rag@{number}")
        return self.run(self.arguments(output, *releases), settings)

    def artifact(self, output: str) -> dict[str, Any]:
        path = self.folder / output / "decision.json"
        found: dict[str, Any] = json.loads(path.read_text("utf-8"))
        return found

    def codes(self, output: str) -> list[str]:
        return [reason["code"] for reason in self.artifact(output)["reasons"]]

    def get(self, wanted: str, headers: dict[str, str] | None = None) -> httpx.Response:
        url = f"{self.stack.api}/v1/comparisons/{wanted}"
        return httpx.get(url, headers=headers or self.mine, timeout=30)

    # ----- what works

    def stub_gate(self) -> dict[str, Any]:
        """The whole path with the stub, whose decision says that it is one."""
        stub = {"DRIFTWATCH_MODEL_PROVIDER": "stub"}
        name = ("--name", "stubbed")
        for prompt in ("baseline", "reworded"):
            self.check("a release is registered", self.register(prompt, *name, **stub) == 0)
        both = ("--baseline", "stubbed@1", "--candidate", "stubbed@2")
        code = self.run(self.arguments("stub", *both), stub)
        artifact = self.artifact("stub")
        self.check("the stub's decision passes with exit code 0", code == 0)
        self.check("the decision says that no model ran", artifact["evidence_kind"] == "stub")
        self.check(
            "the command says that no model ran",
            "evidence kind: stub: a fixed program answered, no model" in self.said,
        )
        report = (self.folder / "stub" / "decision.md").read_text("utf-8")
        target = os.environ.get("GITHUB_STEP_SUMMARY")
        if target:
            with Path(target).open("a", encoding="utf-8") as summary:
                summary.write(report)
        return {"exit_code": code, "evidence_kind": artifact["evidence_kind"]}

    def outcomes(self) -> dict[str, Any]:
        for prompt in ("baseline", "reworded", "degraded"):
            self.check("a release is registered", self.register(prompt) == 0)
        within, degraded = self.gate("within", 2), self.gate("degraded", 3)
        self.check("a candidate within the policy passes: exit code 0", within == 0)
        self.check("a degraded prompt is a regression: exit code 10", degraded == 10)
        self.check("an unknown candidate is invalid: exit code 11", self.gate("unknown", 9) == 11)
        self.check("the reason is named", self.codes("unknown")[0] == "unknown_candidate")
        for output in ("within", "degraded", "unknown"):
            artifact = self.artifact(output)
            answer = self.get(artifact["decision_id"])
            self.check(
                "API and command give the same decision",
                answer.status_code == 200 and answer.json()["comparison"] == artifact,
            )
        foreign = self.get(self.artifact("within")["decision_id"], self.other)
        missing = self.get(UNKNOWN, self.other)
        self.check(
            "another project's decision is not found, exactly like one that does not exist",
            (foreign.status_code, foreign.content) == (404, missing.content),
        )
        return {"exit_codes": [within, degraded, 11], "reasons": self.codes("degraded")}

    def again(self) -> dict[str, Any]:
        """P6-9: two processes with other hash seeds, and no model."""
        hashes = set()
        for seed in ("1", "2"):
            for name, expected in (("within", 0), ("degraded", 10)):
                output = f"{name}-{seed}"
                run = ("--saved-run", str(self.folder / name / "saved-run.json"))
                gone = {"DRIFTWATCH_OLLAMA_URL": "http://127.0.0.1:1"}
                code = self.run(self.arguments(output, *run), gone | {"PYTHONHASHSEED": seed})
                same = all(
                    (self.folder / name / file).read_bytes()
                    == (self.folder / output / file).read_bytes()
                    for file in ("decision.json", "decision.md")
                )
                self.check("a decision made again is the same byte for byte", same)
                self.check("a decision made again has the same exit code", code == expected)
                raw = (self.folder / output / "decision.json").read_bytes()
                hashes.add(hashlib.sha256(raw).hexdigest())
        return {"different_decisions": len(hashes)}

    def imported(self) -> dict[str, Any]:
        """The attack of audit finding F2: a real run, relabelled, with hashes that fit."""
        run = json.loads((self.folder / "stub" / "saved-run.json").read_text("utf-8"))
        path = self.folder / "relabelled.json"
        path.write_text(json.dumps(sealed(run | {"kind": "live-model"})), encoding="utf-8")
        code = self.run(self.arguments("relabelled", "--saved-run", str(path), "--store"), {})
        artifact = self.artifact("relabelled")
        self.check("a run with another label is invalid: exit code 11", code == 11)
        self.check("the reason is named", self.codes("relabelled") == ["evidence_kind_mismatch"])
        self.check("it is not shown as live", artifact["evidence_kind"] == "fixture")
        self.check("it is shown as imported", artifact["verified"]["origin"] == "imported")
        return {"exit_code": code, "evidence_kind": artifact["evidence_kind"]}

    def roles(self) -> dict[str, Any]:
        """Audit finding F1: the application cannot change what it wrote."""
        refused = 0
        engine = make_engine(
            Settings(
                database_port=self.stack.postgres_port,
                database_password=SecretStr(self.stack.database_password),
            )
        )
        for table in APPEND_ONLY:
            for statement in ("UPDATE {} SET project_id = NULL", "DELETE FROM {}"):
                try:
                    with engine.begin() as connection:
                        connection.exec_driver_sql(statement.format(table))
                except DBAPIError:
                    refused += 1
        engine.dispose()
        self.check("the application cannot change an append-only table", refused == 6)
        script = [sys.executable, str(ROOT / "scripts" / "check_registry.py")]
        self.check("every version, run and decision fits its hash", self.run(script, {}) == 0)
        return {"refused": refused}

    # ----- what fails

    def model_fails(self) -> dict[str, Any]:
        """From the 150th answer on, the runtime gives a 500."""
        self.ollama.fault = lambda n: 500 if n > 150 else None
        code = self.gate("down", 2)
        self.check("a runtime that stops makes the run invalid", code == 11)
        self.check("failed answers are named", "failure_rate_exceeded" in self.codes("down"))
        self.ollama.chats = 0
        self.ollama.fault = lambda n: 503 if n in (50, 51, 52) else None
        busy = self.gate("busy", 2)
        failed = sum(self.artifact("busy")["arms"][arm]["failed"] for arm in ARMS)
        self.check("three busy moments are counted and do not stop the check", failed == 3)
        self.check("three busy moments are no regression", busy in (0, 12))
        return {"stopped": code, "busy": busy, "failed_answers_when_busy": failed}

    def model_moves(self) -> dict[str, Any]:
        self.ollama.digest = "sha-2"
        try:
            code = self.gate("moved", 2)
        finally:
            self.ollama.digest = "sha-1"
        self.check("a model that was pulled again is invalid", code == 11)
        self.check("the mismatch is named", self.codes("moved")[0] == "metadata_mismatch")
        self.check("no question was asked", self.ollama.chats == 0)
        return {"exit_code": code}

    def killed(self) -> dict[str, Any]:
        """The process is killed in a pass. Its saved run is there and cannot pass."""
        self.ollama.delay_s = 0.02
        both = ("--baseline", "sample-rag@1", "--candidate", "sample-rag@2")
        before = self.decisions()
        process = self.start(self.arguments("killed", *both), {})
        until(lambda: self.ollama.chats > 100 or None, "the third pass", 120)
        _kill(process)
        path = self.folder / "killed" / "saved-run.json"
        run = json.loads(path.read_text("utf-8"))
        self.check("a killed check leaves a run that says running", run["state"] == "running")
        self.check("a killed check stores no decision", self.decisions() == before)
        code = self.run(self.arguments("killed", "--saved-run", str(path)), {})
        self.check("a killed run cannot pass", code == 11)
        self.check("the reason is named", self.codes("killed")[0] == "run_incomplete")
        return {"answers_kept": sum(len(arm["answers"]) for arm in run["arms"].values())}

    def restarts(self) -> dict[str, Any]:
        """PostgreSQL and Redis restart while the model answers; the gate needs them only at the
        beginning and at the end."""
        self.ollama.delay_s = 0.05
        both = ("--baseline", "sample-rag@1", "--candidate", "sample-rag@2")
        process = self.start(self.arguments("restarted", *both), {})
        until(lambda: self.ollama.chats > 20 or None, "the first pass", 120)
        self.stack.compose("restart", "postgres", "redis")
        running = process.poll() is None
        process.wait(timeout=600)
        self.check("the restart happened during the check", running)
        self.check("a restart of the services does not disturb a check", process.returncode == 0)
        self.stack.wait_for("/readyz", "ready", timeout=60)
        wanted = self.artifact("restarted")["decision_id"]
        until(lambda: self.get(wanted).status_code == 200 or None, "the API", 60)
        return {"exit_code": process.returncode}

    def decisions(self) -> int:
        return int(self.stack.psql("SELECT count(*) FROM release_decisions"))

    def hostile(self) -> dict[str, Any]:
        canary = f"canary{secrets.token_hex(6)}"
        answers = {
            "wrong id": self.get(canary),
            "unknown parameter": self.get(f"{UNKNOWN}?{canary}=1"),
            "other project": self.get(f"{UNKNOWN}?project_id={OTHER}"),
            "no token": self.get(UNKNOWN, {"Authorization": f"Bearer {canary}"}),
        }
        found = {name: answer.status_code for name, answer in answers.items()}
        self.check(
            "a hostile question is refused",
            found
            == {"wrong id": 422, "unknown parameter": 422, "other project": 422, "no token": 401},
        )
        self.check(
            "no refusal repeats what was sent",
            not any(canary in answer.text for answer in answers.values()),
        )
        return found

    # ----- privacy (AR-5)

    def privacy(self) -> dict[str, Any]:
        """Two canaries in every answer of the model, with capture off and on: the gate keeps no
        text in either case. Then everything of the gate that can be read is searched."""
        hits: dict[str, dict[str, int]] = {}
        for capture in ("off", "on"):
            word = f"answer{secrets.token_hex(8)}"
            secret = "password" + "=" + secrets.token_hex(16)
            self.ollama.say = f"{word} {secret}"
            self.log.write_bytes(b"")
            allowed = json.dumps([PROJECT_ID] if capture == "on" else [])
            self.gate(f"privacy-{capture}", 2, DRIFTWATCH_CAPTURE_ALLOWLIST=allowed)
            self.check("the canaries were in the answers", self.ollama.chats >= 300)
            self.ollama.chats = 0
            questions = [
                json.loads(line)["question"]
                for path in DATASET.glob("cases-*.jsonl")
                for line in path.read_text("utf-8").splitlines()
            ]
            own = [
                self.stack.token,
                self.stack.database_password,
                self.stack.owner_password,
                self.stack.redis_password,
            ]
            for channel, text in self.channels(f"privacy-{capture}").items():
                self.check(f"there is something to search in: {channel}", len(text) > 0)
                hits.setdefault(channel, {})[capture] = sum(
                    text.count(item) for item in (word, secret.partition("=")[2], *questions, *own)
                )
        self.check(
            "no answer, question or secret in any channel, with capture off and on",
            not any(count for counts in hits.values() for count in counts.values()),
        )
        prompts = {name: _system(name)[:40] for name in ("baseline", "reworded", "degraded")}
        files = "".join(
            p.read_text("utf-8", "replace") for p in self.folder.rglob("*") if p.is_file()
        )
        self.check(
            "a prompt is in the registry only, not in a saved run or a report",
            not any(text in files for text in prompts.values()),
        )
        return {"hits": hits}

    def channels(self, output: str) -> dict[str, str]:
        dump = ("exec", "-T", "postgres", "pg_dump", "-U", "driftwatch", "-d", "driftwatch")
        folder = self.folder / output
        decision = self.artifact(output)["decision_id"]
        registry = "SELECT string_agg(content, ' ') FROM registry_versions"
        listing = folder / "registry.json"
        script = [sys.executable, str(ROOT / "scripts" / "check_registry.py"), "--write"]
        self.check("the registry is as it was written", self.run([*script, str(listing)], {}) == 0)
        return {
            "database dump": self.stack.compose(*dump),
            "registry records": self.stack.psql(registry),
            "saved run": (folder / "saved-run.json").read_text("utf-8"),
            "decision (JSON)": (folder / "decision.json").read_text("utf-8"),
            "decision (Markdown)": (folder / "decision.md").read_text("utf-8"),
            "listing of the registry": listing.read_text("utf-8"),
            "output and log of the command": self.said,
            "answer of the API": self.get(decision).text,
            "logs of the services": self.stack.compose("logs", "--no-color"),
            "metrics of the API": httpx.get(f"{self.stack.api}/metrics", timeout=30).text,
            "this record": json.dumps(self.scenarios),
        }

    def chain(self) -> dict[str, Any]:
        script = [sys.executable, str(ROOT / "scripts" / "check_decisions.py"), "--database"]
        self.check("the chain of all decisions holds", self.run(script, {}) == 0)
        return {"decisions": self.decisions()}


def _kill(process: subprocess.Popen[bytes]) -> None:
    """At once, without a chance to clean up. On Windows ``driftwatch`` is a small program that
    starts Python, so the whole tree has to go."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, check=True
        )
    else:
        process.kill()
    process.wait(timeout=30)


def main() -> int:
    began = time.monotonic()
    record: dict[str, Any] = {
        "evidence_kind": "stub",
        "machine": "ci" if os.environ.get("CI") else "home",
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": phase3._commit(),
    }
    stack, other = (
        Stack(extra={"DW_QUERY_RATE_LIMIT_PER_SECOND": "1000"}),
        secrets.token_urlsafe(32),
    )
    hashes = {
        PROJECT_ID: hashlib.sha256(stack.token.encode()).hexdigest(),
        OTHER: hashlib.sha256(other.encode()).hexdigest(),
    }
    stack.extra["DRIFTWATCH_PROJECT_TOKEN_HASHES"] = json.dumps(hashes)
    with tempfile.TemporaryDirectory(prefix="dw-proof-") as one, FakeOllama() as ollama, stack:
        proof = Proof(stack, other, Path(one), ollama)
        proof.scenario("the gate with the stub", proof.stub_gate)
        proof.scenario("the outcomes, by command and API", proof.outcomes)
        proof.scenario("deciding again", proof.again)
        proof.scenario("a saved run with another label", proof.imported)
        proof.scenario("the runtime fails", proof.model_fails)
        proof.scenario("the model is pulled again", proof.model_moves)
        proof.scenario("the command is killed", proof.killed)
        proof.scenario("PostgreSQL and Redis restart", proof.restarts)
        proof.scenario("hostile questions", proof.hostile)
        proof.scenario("privacy, capture off and on", proof.privacy)
        proof.scenario("the chain of decisions", proof.chain)
        proof.scenario("the role of the application", proof.roles)
    record |= {"scenarios": proof.scenarios, "checks": proof.checks}
    record |= {"passed": all(proof.checks.values()), "seconds": round(time.monotonic() - began)}
    target = Path(os.environ.get("DW_PROOF_RELEASE_OUTPUT", OUT))
    target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name, passed in proof.checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(f"stub: {'PASSED' if record['passed'] else 'FAILED'} in {record['seconds']} s")
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
