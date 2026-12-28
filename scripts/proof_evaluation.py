"""The Phase 5 proof: evaluation runs, both contract versions, and failures (PLAN section 9).

    uv run --locked poe proof-evaluation         # no model needed
    uv run --locked poe proof-evaluation-live    # the real models in Ollama on this computer

It starts a throwaway stack and runs the real ``driftwatch`` command against it. Without
``--live`` the models are the stub, or a small server on this computer that speaks Ollama's API,
answers like the stub, and fails when it is told to. Such runs say ``live-model`` in their own
record, because the command cannot know better; this record says ``stub``. It holds ids, counts,
hashes and checks: never a question, an answer, a claim or a passage. The stack is removed
afterwards; a model is unloaded only if this script loaded it.
"""

import argparse
import functools
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Self

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import httpx  # noqa: E402
import judge_validation  # noqa: E402
import proof_rag as phase3  # noqa: E402
from build_dataset import FOLDER  # noqa: E402
from driftwatch_core.settings import load_settings  # noqa: E402
from driftwatch_evaluations import heldout, judge  # noqa: E402
from driftwatch_evaluations.files import Refused  # noqa: E402
from driftwatch_providers import StubProvider  # noqa: E402
from driftwatch_sdk import build_event  # noqa: E402
from sample_client import until  # noqa: E402
from stack import PROJECT_ID, Stack  # noqa: E402

OUT = ROOT / "docs" / "evidence" / "phase-5" / "outputs"
SERVICES = ("redis", "postgres", "migrate", "api", "worker")
OTHER = "other-project"
JUDGE = "groundedness_judge"
REPEATS = 3
FAKE_JUDGE = "fake-judge:1"
FAKE_MODELS = {FAKE_JUDGE: "completion", "fake-chat:1": "completion", "fake-embed:1": "embedding"}
COMMAND = str(Path(sys.executable).with_name("driftwatch"))
_COUNT = "SELECT count(*) FROM request_observations"

# What the fake judge does on its n-th call: None answers normally, a text is the raw output, a
# number is an HTTP status.
Fault = Callable[[int], str | int | None]


class FakeOllama:
    """The part of Ollama's API that DriftWatch uses, answered by the stub."""

    def __init__(self, fault: Fault = lambda _: None) -> None:
        stub, outer = StubProvider(), self
        self.judged = 0

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return None

            def do_GET(self) -> None:
                names = [{"name": n, "digest": f"sha-{n}"} for n in FAKE_MODELS]
                self.reply(200, {"models": names})

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if body["model"] not in FAKE_MODELS:
                    return self.reply(404, {"error": "not found"})
                if self.path == "/api/show":
                    return self.reply(200, {"capabilities": [FAKE_MODELS[body["model"]]]})
                if self.path == "/api/embed":
                    vectors = stub.embed(body["input"], "document").vectors
                    return self.reply(200, {"embeddings": vectors, "prompt_eval_count": 1})
                system, user = (message["content"] for message in body["messages"])
                text = stub.chat(system, user, body["format"]).text
                if body["model"] == FAKE_JUDGE:
                    outer.judged += 1
                    wanted = fault(outer.judged)
                    if isinstance(wanted, int):
                        return self.reply(wanted, {"error": "fault"})
                    text = text if wanted is None else wanted
                message = {"message": {"role": "assistant", "content": text}}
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
                    pass  # The caller gave up, which is what the time-out scenario wants.

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.stop()

    def stop(self) -> None:
        if self._thread.is_alive():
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
            "DRIFTWATCH_JUDGE_MODEL": FAKE_JUDGE,
        }


class Proof(phase3.Proof):
    def __init__(self, stack: Stack, other_token: str, folder: Path) -> None:
        super().__init__()
        self.stack = stack
        self.folder = folder
        self.mine = {"Authorization": f"Bearer {stack.token}"}
        self.other = {"Authorization": f"Bearer {other_token}"}
        self.scenarios: dict[str, Any] = {}

    # ----- the command and the API

    def start(self, name: str, settings: dict[str, str], *more: str) -> subprocess.Popen[str]:
        base = {k: v for k, v in os.environ.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
        output = str(self.folder / f"{name}.json")
        arguments = ("eval", "run", "--dataset", str(FOLDER), "--store", "--output", output)
        # To a file: a pipe that nobody reads would stop the command once it is full.
        with (self.folder / f"{name}.log").open("a", encoding="utf-8") as log:
            return subprocess.Popen(
                [COMMAND, *arguments, *more],
                cwd=self.folder,  # Without the .env file of this computer.
                env=base | self.stack.settings_env() | settings,
                stdout=subprocess.PIPE,
                stderr=log,
                text=True,
                encoding="utf-8",
            )

    def run(
        self, name: str, settings: dict[str, str], *more: str
    ) -> tuple[int, dict[str, Any], str]:
        process = self.start(name, settings, *more)
        said, _ = process.communicate(timeout=3600)
        return process.returncode, self.record(name), said

    def record(self, name: str) -> dict[str, Any]:
        found: dict[str, Any] = json.loads((self.folder / f"{name}.json").read_text("utf-8"))
        return found

    def get(self, path: str, headers: dict[str, str] | None = None) -> httpx.Response:
        return httpx.get(self.stack.api + path, headers=headers or self.mine, timeout=30)

    def send(self, events: list[str]) -> httpx.Response:
        url, content = self.stack.api + "/v1/events/batch", "\n".join(events).encode()
        return httpx.post(url, content=content, headers=self.mine, timeout=30)

    def stored(self, run_id: str) -> dict[str, Any]:
        found: dict[str, Any] = self.get(f"/v1/evaluations/{run_id}").json()
        return found

    def reconcile(self, scenario: str) -> None:
        found = phase3._reconcile(self.stack)
        found["in_flight"] = 0  # _reconcile waits until the stream is empty.
        self.scenarios.setdefault(scenario, {})["reconciliation"] = found
        self.check(f"reconciled after: {scenario}", found["balanced"])

    def scenario(self, name: str, run: Callable[[], dict[str, Any]]) -> None:
        print(f"  {name}", flush=True)
        began = time.monotonic()
        self.scenarios[name] = run() | {"seconds": round(time.monotonic() - began, 1)}
        self.reconcile(name)

    # ----- the main path

    def reproducible(self, settings: dict[str, str]) -> dict[str, Any]:
        """The same configuration twice, each with repeats: P5-2, P5-5, P5-8 and the API."""
        runs = [self.run(f"same-{n}", settings, "--repeats", str(REPEATS)) for n in (1, 2)]
        (code, one, said), (_, two, _) = runs
        self.check("a complete run ends with exit code 0", code == 0 and _incomplete(one) == 0)
        for name in ("configuration_sha256", "results_sha256"):
            self.check(f"two runs have the same {name}", one[name] == two[name])
        self.check(
            "every repeat is recorded",
            {r["repeat"] for r in one["results"]} == set(range(1, REPEATS + 1))
            and len(one["results"]) == one["expected_results"],
        )
        self.like_the_api(one)
        self.advisory(one, said)
        return {"run_ids": [one["run_id"], two["run_id"]]} | _facts(one)

    def like_the_api(self, record: dict[str, Any]) -> None:
        body = self.stored(record["run_id"])
        same = ("state", "configuration_sha256", "results_sha256", "summary", "target", "judge")
        self.check(
            "the API gives the same figures and results as the record",
            all(body["run"][name] == record[name] for name in same)
            and _ordered(body["results"]) == _ordered(record["results"]),
        )

    def advisory(self, record: dict[str, Any], said: str) -> None:
        judged = [r["advisory"] for r in record["results"] if r["evaluator"] == JUDGE]
        others = [r["advisory"] for r in record["results"] if r["evaluator"] != JUDGE]
        line = next(line for line in said.splitlines() if line.startswith(JUDGE))
        self.check(
            "the advisory flag is in every judge result, the summary and the output",
            record["judge"]["status"] != "TRUSTED"
            and all(judged)
            and not any(others)
            and _line(record, JUDGE)["advisory"] is True
            and line.endswith("ADVISORY"),
        )

    def without_judge(self) -> dict[str, Any]:
        """P5-9. The same cases with the judge on, off, and configured but not installed."""
        with FakeOllama() as fake:
            settings = fake.settings
            _, on, _ = self.run("judge-on", settings)
            code_off, off, _ = self.run("judge-off", settings | {"DRIFTWATCH_JUDGE_MODEL": "none"})
            missing = settings | {"DRIFTWATCH_JUDGE_MODEL": "not-there:1"}
            code, gone, _ = self.run("judge-gone", missing)
        self.check(
            "the deterministic results are the same with the judge on, off or missing",
            _others(on) == _others(off) == _others(gone) and len(_others(on)) > 0,
        )
        self.check(
            "a missing judge is named and counted, and costs only its own figure",
            (code_off, code) == (0, 5)
            and gone["judge"]["state"] == "unavailable"
            and _reasons(gone) <= {"model_not_installed", "unavailable"},
        )
        return {"exit_codes": {"off": code_off, "missing": code}}

    # ----- a judge that fails

    def judge_faults(self) -> dict[str, Any]:
        """P5-11: every broken output and every failed call is a counted result."""
        good = '{"verdict": "supported", "evidence": []}'
        outputs: list[str | int] = [
            "not json",
            "[]",
            '{"verdict": "supported"}',
            '{"verdict": "perhaps", "evidence": []}',
            '{"verdict": "supported", "evidence": ["made/up#1"]}',
            '{"verdict": "supported", "evidence": [], "note": "x"}',
            good + good,
            '{"verdict": "supported\ud800", "evidence": []}',
            '{"verdict": "supported\0", "evidence": []}',
            "x" * 5000,
            "[" * 3000,
            "",
            500,
            503,
        ]

        def fault(call: int) -> str | int | None:
            if call == 1:
                time.sleep(2.5)  # Longer than the time limit below.
            return outputs[call - 2] if 2 <= call < 2 + len(outputs) else None

        with FakeOllama(fault) as fake:
            settings = fake.settings | {"DRIFTWATCH_JUDGE_TIMEOUT_MS": "1000"}
            code, record, _ = self.run("judge-faults", settings, "--repeats", "2")
            _, clean, _ = self.run("judge-clean", FAST | fake.settings, "--repeats", "2")
        failures = _failures(record)
        wanted = {"timeout": 1, "malformed": 11, "other": 1, "internal": 1, "unavailable": 1}
        self.check(
            "every broken judge output is counted with its reason, and none is repeated",
            code == 5 and failures == wanted,
        )
        self.check("the judge's failures change no other result", _others(record) == _others(clean))
        self.check("the run is complete all the same", record["state"] == "completed")
        self.like_the_api(record)
        return {"failures": failures, "injected": len(outputs) + 1}

    def ollama_stops(self) -> dict[str, Any]:
        """The model server goes away during a judge batch; a second one only loses its judge."""
        holder: list[FakeOllama] = []

        def stop(call: int) -> None:
            if call == 6:
                threading.Thread(target=holder[0].stop).start()
                time.sleep(0.5)

        with FakeOllama(stop) as fake:
            holder.append(fake)
            code, record, _ = self.run("ollama-stops", fake.settings)
        with FakeOllama(lambda call: 404 if call > 5 else None) as evicted:
            code_two, two, _ = self.run("judge-evicted", evicted.settings)
            asked = evicted.judged
        for found in (record, two):
            self.check(
                "a model that goes away leaves a complete record with counted failures",
                found["state"] == "completed"
                and len(found["results"]) == found["expected_results"]
                and _incomplete(found) > 0,
            )
        self.check("such a run ends with exit code 5", (code, code_two) == (5, 5))
        self.check("after three failed calls in a row the judge is not asked again", asked == 8)
        return {
            "incomplete": {"server stopped": _incomplete(record), "evicted": _incomplete(two)},
            "judge_calls_after_eviction": asked - 5,
        }

    # ----- services that restart during a judge batch

    def postgres_stops(self) -> dict[str, Any]:
        """Stopped during a judge batch, and started again after the run gave up."""

        def fault(call: int) -> None:
            if call == 8:
                self.stack.compose("stop", "--timeout", "20", "postgres")

        with FakeOllama(fault) as fake:
            try:
                process = self.start("postgres-stops", FAST | fake.settings)
                process.communicate(timeout=600)
            finally:
                self.stack.compose("start", "postgres")
                self.stack.up("postgres")
        self.answers_again()
        kept = self.stored(self.record("postgres-stops")["run_id"])
        self.check("a stopped database ends the run with exit code 3", process.returncode == 3)
        self.partly(kept)
        return {"exit_code": process.returncode, "results_kept": len(kept["results"])}

    def restarts(self) -> dict[str, Any]:
        """PostgreSQL and Redis restart during a judge batch and are back before the next write."""

        def fault(call: int) -> None:
            if call == 5:
                self.stack.compose("restart", "--timeout", "20", "redis")
                self.stack.up("redis")
            if call == 12:
                self.stack.compose("restart", "--timeout", "20", "postgres")
                self.stack.up("postgres")

        with FakeOllama(fault) as fake:
            code, record, _ = self.run("restarts", FAST | fake.settings)
        self.answers_again()
        self.stack.wait_for("/readyz", "ready", timeout=60)
        self.check(
            "a restart of Redis and PostgreSQL between two writes costs no result",
            code == 0 and len(record["results"]) == record["expected_results"],
        )
        self.like_the_api(record)
        return {"exit_code": code, "results": len(record["results"])}

    def run_killed(self) -> dict[str, Any]:
        """AR-12: a killed run stays visible with what it had."""
        reached = threading.Event()

        def fault(call: int) -> None:
            if call == 8:
                reached.set()
                time.sleep(2)

        with FakeOllama(fault) as fake:
            process = self.start("killed", FAST | fake.settings)
            self.check("the run reached its judge batch", reached.wait(120))
            process.kill()
            process.communicate(timeout=60)
        kept = self.stored(self.record("killed")["run_id"])
        self.partly(kept)
        return {"results_kept": len(kept["results"])}

    def partly(self, kept: dict[str, Any]) -> None:
        run, results = kept["run"], kept["results"]
        missing = sum(line["missing"] for line in run["summary"])
        self.check(
            "an interrupted run stays visible as running, with its results and what is missing",
            run["state"] == "running"
            and 0 < len(results) < run["expected_results"]
            and missing == run["expected_results"] - len(results),
        )

    def answers_again(self) -> None:
        until(lambda: self.get("/v1/evaluations").status_code == 200 or None, "the API", timeout=60)

    # ----- both contract versions

    def both_versions(self) -> dict[str, Any]:
        """Events of 1.0 and 1.1 in the same batches, one poison event, some sent twice, and a
        worker that is killed, all during a judge batch."""
        before = int(self.stack.psql(_COUNT))
        sent: list[str] = []
        states: dict[str, int] = {}
        failed: list[str] = []

        def traffic() -> None:
            try:
                for number in range(10):
                    batch = [_event(f"req-mix-1.{n % 2}", minor=n % 2) for n in range(40)]
                    if number == 5:
                        self.stack.compose("kill", "worker")
                    answer = self.send([*batch, *batch[:5]]).json()
                    sent.extend(batch)
                    for item in answer["results"]:
                        states[item["state"]] = states.get(item["state"], 0) + 1
                    time.sleep(0.15)
                self.send([_event("req-poison", minor=1, attributes={"note": "a\0b"})])
            except Exception as error:
                failed.append(type(error).__name__)

        def fault(call: int) -> None:
            if call == 3:
                sender.start()

        sender = threading.Thread(target=traffic)
        with FakeOllama(fault) as fake:
            code, record, _ = self.run("mixed", FAST | fake.settings, "--repeats", "2")
        sender.join()
        self.stack.compose("start", "worker")
        self.stack.up("worker")
        counts = phase3._reconcile(self.stack)
        stored = int(self.stack.psql(_COUNT)) - before
        by_version = dict(
            line.split("|")
            for line in self.stack.psql(
                "SELECT substr(request_id, 9), count(*) FROM request_observations"
                " WHERE request_id LIKE 'req-mix-%' GROUP BY 1"
            ).splitlines()
        )
        self.check("the traffic was sent without an error", failed == [])
        self.check(
            "both versions of one batch are stored once each, although the worker was killed",
            stored == len(sent) == 400 and by_version == {"1.0": "200", "1.1": "200"},
        )
        self.check("the poison event is dead-lettered and not lost", counts["dead_lettered"] == 1)
        self.check(
            "an evaluation run and event traffic do not disturb each other",
            code == 0 and len(record["results"]) == record["expected_results"],
        )
        self.versions_in_the_api()
        return {"states": states, "stored": stored, "by_version": by_version}

    def versions_in_the_api(self) -> None:
        """Old events keep their meaning, new fields are labelled as what they are."""
        fields = {"provider_name": "ollama", "model_id": "m", "event_type": "model_invocation"}
        for minor, more in (
            (0, {"input_tokens": 4, "output_tokens": 2}),
            (1, {"estimated_input_tokens": 4, "estimated_output_tokens": 2}),
        ):
            request = f"req-usage-{minor}"
            self.send([_event(request, minor=minor, **fields, **more)])
            usage = until(functools.partial(self.usage, request), "the event")
            state = ("measured", "estimated")[minor]
            self.check(
                "measured and estimated counts keep their label",
                (usage["input_tokens"]["value"], usage["input_tokens"]["state"]) == (4, state),
            )

    def usage(self, request_id: str) -> dict[str, Any] | None:
        found: dict[str, Any] | None = self.get(f"/v1/requests/{request_id}").json().get("usage")
        return found

    # ----- what must be refused

    def error_codes(self) -> dict[str, Any]:
        """Codes of registry v2 through the real API, with the status that the registry names."""
        registry = json.loads(
            (ROOT / "packages/core/src/driftwatch_core/contracts/errors/v2.json").read_text("utf-8")
        )
        statuses = {code["code"]: code["http_status"] for code in registry["codes"]}
        nobody = {"Authorization": "Bearer " + secrets.token_urlsafe(32)}
        canary = f"canary{secrets.token_hex(6)}"
        answers = {
            "unauthorized": self.get("/v1/evaluations", nobody),
            "not_found": self.get(f"/v1/evaluations/{uuid.uuid4()}"),
            "unknown_field": self.get(f"/v1/evaluations?{canary}=1"),
            "invalid_value": self.get(f"/v1/evaluations/{canary}"),
        }
        lock = "BEGIN; LOCK TABLE evaluation_runs; SELECT pg_sleep(7); COMMIT"
        holder = threading.Thread(target=self.stack.psql, args=(lock,))
        holder.start()
        time.sleep(1.5)
        answers["query_timeout"] = self.get("/v1/evaluations")
        holder.join()
        self.stack.compose("stop", "postgres", "redis")
        try:
            answers["database_unavailable"] = self.get("/v1/evaluations")
            answers["queue_unavailable"] = self.send([_event("req-refused", minor=1)])
        finally:
            self.stack.compose("start", "postgres", "redis")
            self.stack.up("postgres", "redis")
        self.answers_again()
        self.stack.wait_for("/readyz", "ready", timeout=60)
        found = {}
        for code, answer in answers.items():
            body = answer.json()
            found[code] = answer.status_code
            self.check(
                f"registry v2 code through the API: {code}",
                (body["errors"][0]["code"], answer.status_code) == (code, statuses[code]),
            )
            self.check("no refusal repeats what was sent", canary not in answer.text)
        return {"statuses": found}

    def other_project(self, run_id: str) -> dict[str, Any]:
        foreign = self.get(f"/v1/evaluations/{run_id}", self.other)
        unknown = self.get("/v1/evaluations/00000000-0000-4000-8000-000000000000", self.other)
        listed = self.get("/v1/evaluations", self.other).json()
        self.check(
            "another project's run is not found, exactly like one that does not exist",
            (foreign.status_code, foreign.content) == (404, unknown.content),
        )
        self.check("another project's list is empty", listed["runs"] == [])
        return {"foreign": foreign.status_code}

    def refusals_of_the_command(self) -> dict[str, Any]:
        broken = self.folder / "changed"
        shutil.copytree(FOLDER, broken)
        with (broken / "cases-development.jsonl").open("a", encoding="utf-8") as file:
            file.write("\n{}\n")
        codes = {
            "changed dataset": self.start("x", {}, "--dataset", str(broken)),
            "unknown split": self.start("x", {}, "--split", "both"),
            "too many repeats": self.start("x", {}, "--repeats", "21"),
            "invalid project": self.start("x", {}, "--project", "a b"),
        }
        found = {}
        for name, process in codes.items():
            process.communicate(timeout=120)
            found[name] = process.returncode
        expected = {name: 2 for name in codes} | {"changed dataset": 4, "invalid project": 4}
        self.check("a refused run has the documented exit code", found == expected)
        return {"exit_codes": found}

    def held_out(self) -> dict[str, Any]:
        """P5-1, P5-6: on a copy, so that the real ledger stays as it is."""
        copy = self.folder / "copy"
        shutil.copytree(FOLDER, copy)
        for name in (heldout.FREEZE, heldout.LEDGER, heldout.VALIDATION):
            (copy / name).unlink(missing_ok=True)
        provider, prompt = StubProvider(), judge.PROMPTS["1"]
        dataset = judge_validation.dataset_in(copy)
        held = [item.item_id for item in dataset.judge_items("held_out")]
        fixed = judge_validation.inputs(dataset, provider, prompt, 8192)
        self.refused("without a freeze", lambda: heldout.begin_held_out(copy, "r", fixed))
        judge_validation.freeze(copy, provider, prompt, 8192)
        self.refused("held-out items in tuning", lambda: heldout.check_development(held[:1], held))
        other = judge_validation.inputs(dataset, provider, prompt, 4096)
        self.refused("another judge", lambda: heldout.begin_held_out(copy, "r", other))
        heldout.begin_held_out(copy, "first", fixed)
        self.refused("a second use", lambda: heldout.begin_held_out(copy, "second", fixed))
        self.refused("tuning afterwards", lambda: heldout.begin_tuning(copy, "later"))
        labels = copy / "judge-items-held-out.jsonl"
        text = labels.read_text("utf-8")
        labels.write_text(text.replace('"supported"', '"unsupported"', 1), "utf-8", newline="\n")
        self.refused(
            "a changed label", lambda: judge_validation.dataset_in(copy).judge_items("held_out")
        )
        return {"held_out_items": len(held), "ledger_lines": len(heldout.ledger(copy))}

    def refused(self, name: str, act: Callable[[], object]) -> None:
        try:
            act()
        except Refused:
            self.check(f"the held-out guard refuses: {name}", True)
        else:
            self.check(f"the held-out guard refuses: {name}", False)

    def no_text(self) -> dict[str, Any]:
        """None of the dataset's sentences is in the database, the queue or the logs."""
        dataset = judge_validation.dataset_in(FOLDER)
        texts = [case.question for case in dataset.cases("development")]
        texts += [case.reference_answer or "" for case in dataset.cases("development")]
        texts += [chunk.text[:60] for chunk in judge_validation._chunks()]
        dump = self.stack.compose(
            *("exec", "-T", "postgres", "pg_dump", "-U", "driftwatch", "-d", "driftwatch")
        )
        records = "".join(path.read_text("utf-8") for path in self.folder.glob("*.json"))
        said = "".join(path.read_text("utf-8") for path in self.folder.glob("*.log"))
        logs = self.stack.compose("logs", "--no-color")
        searched = [text for text in texts if text and len(text) >= 20]
        for name, channel in (
            ("database", dump),
            ("records", records),
            ("logs", logs),
            ("log of the command", said),
        ):
            self.check(
                f"no text of the dataset or the corpus in: {name}",
                len(channel) > 0 and not any(text in channel for text in searched),
            )
        return {"texts_searched": len(searched)}


FAST = {"DRIFTWATCH_JUDGE_TIMEOUT_MS": "120000"}


def _event(request_id: str, *, minor: int, **fields: Any) -> str:
    event = json.loads(build_event(project_id=PROJECT_ID, request_id=request_id, operation="proof"))
    return json.dumps(event | {"schema_version": f"1.{minor}"} | fields)


def _ordered(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(rows, key=lambda r: (r["repeat"], r["case_id"], r["evaluator"]))


def _line(record: dict[str, Any], name: str) -> dict[str, Any]:
    found: dict[str, Any] = next(line for line in record["summary"] if line["name"] == name)
    return found


def _others(record: dict[str, Any]) -> list[dict[str, Any]]:
    return _ordered([r for r in record["results"] if r["evaluator"] != JUDGE])


def _claims(record: dict[str, Any]) -> list[dict[str, Any]]:
    rows = [r["details"] or {} for r in record["results"] if r["evaluator"] == JUDGE]
    return [claim for details in rows for claim in details.get("claims", [])]


def _failures(record: dict[str, Any]) -> dict[str, int]:
    found: dict[str, int] = {}
    for claim in _claims(record):
        if claim["failure"] is not None:
            found[claim["failure"]] = found.get(claim["failure"], 0) + 1
    return found


def _incomplete(record: dict[str, Any]) -> int:
    """Results without a full verdict, by the rule of the exit code."""
    bad = ("incomplete", "extraction_failed")
    return sum(
        r["state"] in bad or bool((r["details"] or {}).get("without_verdict"))
        for r in record["results"]
    )


def _reasons(record: dict[str, Any]) -> set[str]:
    return set(_failures(record))


def _facts(record: dict[str, Any]) -> dict[str, Any]:
    """Ids, hashes, counts and scores of a run; no result of a single case."""
    names = ("kind", "dataset", "target", "judge", "repeats", "configuration_sha256")
    return {name: record[name] for name in (*names, "results_sha256", "expected_results")} | {
        "summary": record["summary"],
        "judge_failures": _failures(record),
    }


def _stack() -> tuple[Stack, str]:
    token, other = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    tokens = {PROJECT_ID: token, OTHER: other}
    hashes = {name: hashlib.sha256(value.encode()).hexdigest() for name, value in tokens.items()}
    extra = {"DRIFTWATCH_PROJECT_TOKEN_HASHES": json.dumps(hashes)}
    return Stack(services=SERVICES, token=token, extra=extra), other


def main_path(folder: Path) -> Proof:
    """The path of a good run, what is refused, and a judge that fails. No service is stopped."""
    stack, other = _stack()
    proof = Proof(stack, other, folder)
    stub = {"DRIFTWATCH_MODEL_PROVIDER": "stub", "DRIFTWATCH_JUDGE_MODEL": "any"}
    with stack:
        proof.scenario("the same configuration twice", lambda: proof.reproducible(stub))
        run_id = proof.scenarios["the same configuration twice"]["run_ids"][0]
        proof.scenario("judge on, off and missing", proof.without_judge)
        proof.scenario("broken judge outputs", proof.judge_faults)
        proof.scenario("the model server goes away", proof.ollama_stops)
        proof.scenario("another project", lambda: proof.other_project(run_id))
        proof.scenario("refusals of the command", proof.refusals_of_the_command)
        proof.scenario("the held-out guard", proof.held_out)
        proof.scenario("no text is stored", proof.no_text)
    return proof


def outages(folder: Path) -> Proof:
    stack, other = _stack()
    proof = Proof(stack, other, folder)
    with stack:
        proof.scenario("both contract versions during a run", proof.both_versions)
        proof.scenario("a run is killed", proof.run_killed)
        proof.scenario("restarts during a judge batch", proof.restarts)
        proof.scenario("PostgreSQL stops during a judge batch", proof.postgres_stops)
        proof.scenario("error codes of registry v2", proof.error_codes)
        proof.scenario("no text is stored after the outages", proof.no_text)
    return proof


def live(record: dict[str, Any], folder: Path, chat: str, judge_model: str) -> Proof:
    """The real models. Repeats show how much the answers vary; that is reported, not required."""
    stack, other = _stack()
    proof = Proof(stack, other, folder)
    settings = {
        "DRIFTWATCH_MODEL_PROVIDER": "ollama",
        "DRIFTWATCH_CHAT_MODEL": chat,
        "DRIFTWATCH_JUDGE_MODEL": judge_model,
    }
    before = phase3._loaded()
    record["models_resident_before"] = before
    embedding = load_settings(env_file=None).embedding_model
    try:
        with stack:
            code, found, said = proof.run("live", settings, "--repeats", str(REPEATS))
            record["gpu_share"] = phase3._loaded()
            proof.check(
                "every result of the live run exists",
                found["state"] == "completed"
                and len(found["results"]) == found["expected_results"],
            )
            proof.check(
                "the exit code follows the results", code == (5 if _incomplete(found) else 0)
            )
            proof.check(
                "model, digest, prompt, seed and parameters are recorded",
                bool(found["target"]["digest"])
                and found["target"]["parameters"]["seed"] == 42
                and bool(found["target"]["prompt_sha256"]),
            )
            proof.like_the_api(found)
            if judge_model != "none":
                proof.advisory(found, said)
            record["run"] = {"run_id": found["run_id"], "exit_code": code} | _facts(found)
            record["repeats_that_differ"] = _differing(found)
            proof.reconcile("live run")
            proof.scenario("no text is stored", proof.no_text)
    finally:
        phase3._unload({chat, judge_model, embedding} - set(before))
    return proof


def _differing(record: dict[str, Any]) -> dict[str, int]:
    """For each evaluator, the cases whose repeats did not all give the same figure."""
    seen: dict[tuple[str, str], set[Any]] = {}
    for row in record["results"]:
        value = (row["state"], row["numerator"], row["denominator"])
        seen.setdefault((row["evaluator"], row["case_id"]), set()).add(value)
    names = {name for name, _ in seen}
    return {n: sum(len(v) > 1 for (e, _), v in seen.items() if e == n) for n in sorted(names)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase 5 proof")
    parser.add_argument("--live", action="store_true", help="use Ollama instead of the stub")
    parser.add_argument("--chat-model", default="qwen2.5:1.5b")
    parser.add_argument("--judge-model", default=None, help="default: the frozen judge")
    options = parser.parse_args()
    kind = "live-model" if options.live else "stub"
    began = time.monotonic()
    record: dict[str, Any] = {
        "evidence_kind": kind,
        "machine": "home",
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": phase3._commit(),
    }
    with tempfile.TemporaryDirectory(prefix="dw-proof-") as one, ThreadPoolExecutor() as pool:
        folders = [Path(one, name) for name in ("a", "b")]
        for folder in folders:
            folder.mkdir()
        if options.live:
            frozen = FOLDER / heldout.FREEZE
            model = options.judge_model or (
                json.loads(frozen.read_text("utf-8"))["binding"]["model"]
                if frozen.exists()
                else "none"
            )
            proofs = [live(record, folders[0], options.chat_model, model)]
        else:  # Two stacks at once, because the two parts are independent.
            parts = [pool.submit(main_path, folders[0]), pool.submit(outages, folders[1])]
            proofs = [part.result() for part in parts]
    record["scenarios"] = {k: v for proof in proofs for k, v in proof.scenarios.items()}
    checks: dict[str, bool] = {}
    for proof in proofs:
        checks |= {k: v and checks.get(k, True) for k, v in proof.checks.items()}
    record |= {"checks": checks, "passed": all(checks.values())}
    record["seconds"] = round(time.monotonic() - began)
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"proof-evaluation-{kind}.json"
    target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(f"{kind}: {'PASSED' if record['passed'] else 'FAILED'} in {record['seconds']} s")
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
