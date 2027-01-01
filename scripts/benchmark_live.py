"""The live part of the benchmark, as in docs/phase-7/PREREGISTRATION.md sections 8 and 9.

    uv run python scripts/benchmark_live.py session --split calibration --output FOLDER
    uv run python scripts/benchmark_live.py session --split held_out --output FOLDER
    uv run python scripts/benchmark_live.py release --output FOLDER    # the five candidates
    uv run python scripts/benchmark_live.py twice --result FILE --output FILE

Home laptop, Windows only, about 2 hours, 3.5 hours, half an hour and a few seconds. The sample
application's pipeline runs here, with a fault around its model or its store; its events go
through the API, Redis, the worker and the detectors of a throwaway stack, in real time. No
question, answer, name of the computer or path is written. A result is never replaced.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

assert sys.platform == "win32"  # noqa: S101 - mypy skips the rest elsewhere

ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import measure_p2_17 as old  # noqa: E402
import measure_release  # noqa: E402
from driftwatch_benchmark import ledger, live, records  # noqa: E402
from driftwatch_benchmark.records import Alert, Header, Reason, Result, RunRecord, Series  # noqa: E402
from driftwatch_benchmark.schema import Scenario, Split, load_set  # noqa: E402
from driftwatch_cli import benchmark, releases  # noqa: E402
from driftwatch_cli.benchmark_engine import Incomplete, outcome  # noqa: E402
from driftwatch_cli.benchmark_faults import FaultyProvider, FaultyStore, Switch  # noqa: E402
from driftwatch_core.settings import Settings, load_settings  # noqa: E402
from driftwatch_detection.config import load_current  # noqa: E402
from driftwatch_evaluations.dataset import load  # noqa: E402
from driftwatch_evaluations.files import file_hash, text_hash, write_text  # noqa: E402
from driftwatch_ingest.connections import make_engine  # noqa: E402
from driftwatch_providers import make_provider  # noqa: E402
from driftwatch_sample_rag import prompt  # noqa: E402
from driftwatch_sample_rag.chunkset import chunking_id  # noqa: E402
from driftwatch_sample_rag.pipeline import Pipeline  # noqa: E402
from driftwatch_sample_rag.store import PgStore  # noqa: E402
from driftwatch_sample_rag.telemetry import EventSender, Tracing  # noqa: E402
from driftwatch_sdk import Client  # noqa: E402
from stack import PROJECT_ID, Stack  # noqa: E402

SET: Final = ROOT / "benchmarks" / "live-1.json"
SERVICES: Final = ("redis", "postgres", "migrate", "api", "worker", "detector")
RUNNING: Final = set(SERVICES) - {"migrate"}
MODEL, EMBEDDING = "qwen2.5:1.5b", "nomic-embed-text:v1.5"
EVERY_S: Final = 2.0  # 30 questions a minute.
LOOK_S: Final = 30.0  # Between two looks at power, models and services.
SETTLED: Final = timedelta(seconds=60 + 3 * 30)  # After the last window: settle and be looked at.
FILES: Final = ("benchmark_faults.py", "benchmark_engine.py")
CANDIDATES: Final[dict[str, tuple[str, dict[str, str]]]] = {
    "r1-one-passage": ("sample-rag", {"RETRIEVAL_TOP_K": "1"}),
    "r2-one-small-passage": (
        "sample-rag",
        {"RETRIEVAL_TOP_K": "1", "CHUNK_MAX_CHARS": "200", "CHUNK_OVERLAP_CHARS": "0"},
    ),
    "r3-nothing-found": ("sample-rag", {"RETRIEVAL_MIN_SIMILARITY_PERCENT": "100"}),
    "h1-same-content": ("sample-rag-copy", {}),
    "h2-five-passages": ("sample-rag", {"RETRIEVAL_TOP_K": "5"}),
}


def _say(text: str) -> None:
    print(f"{datetime.now(UTC):%H:%M:%S} {text}", flush=True)


# ----- the rule for the start


def _busy() -> tuple[int, int]:
    """(idle, all) processor time so far."""
    idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
    ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, (idle, kernel, user)))
    return idle.value, kernel.value + user.value  # The kernel's time includes the idle time.


def conditions() -> dict[str, Any]:
    """Measured over a minute. Coarse, and without any name of the computer."""
    before = _busy()
    time.sleep(60)
    after = _busy()
    return {
        "load": round(1 - (after[0] - before[0]) / max(1, after[1] - before[1]), 3),
        "memory_mb": round(old.available_mb()),
        "disk_gb": round(shutil.disk_usage(ROOT).free / 2**30, 1),
        "on_mains": old.power_state()["on_mains"],
        "containers": len(old.run(["docker", "ps", "-q"]).split()),
        "models": len(old.ollama_ps()),
    }


def wait_ready(name: str) -> dict[str, Any]:
    """Seven looks in half an hour; then the part is not run."""
    for look in range(7):
        found = conditions()
        problems = live.not_ready(**found)
        if not problems:
            return found
        _say(f"{name} waits: {'; '.join(problems)} {found}")
        if look < 6:
            time.sleep(240)
    raise SystemExit(f"{name}: NOT RUN, the rule for the start was not met")


# ----- one session


def engine_hash() -> str:
    """The virtual engine's scoring as well, and what only live runs use."""
    here = Path(benchmark.__file__).parent
    own = [Path(__file__), *(here / name for name in FILES), Path(live.__file__)]
    return text_hash(benchmark.engine_hash() + "".join(file_hash(path) for path in own))


def _questions(split: Split) -> list[tuple[str, str]]:
    dataset = load(ROOT / "datasets" / "rag", chunking_id=chunking_id())
    known = {c.case_id: c.question for s in ("development", "held_out") for c in dataset.cases(s)}
    return [(q, known[q]) for q in benchmark.split_questions(ROOT)[split]]


class Session:
    """The application in this process and the stack around it."""

    def __init__(self, stack: Stack, settings: Settings, split: Split) -> None:
        self.stack, self.settings = stack, settings
        self.questions = _questions(split)
        self.switch = Switch()
        self.provider = FaultyProvider(make_provider(settings), self.switch)
        self.engine = make_engine(settings)
        self.tracing = Tracing(settings)
        assert settings.sample_api_token is not None  # noqa: S101 - set by this script
        self.client = Client(settings.sample_api_url, settings.sample_api_token.get_secret_value())
        self.sender = EventSender(settings, self.client)
        store = FaultyStore(PgStore(self.engine), self.switch)
        self.pipelines = {
            name: Pipeline(
                settings, self.provider, store, self.tracing, self.sender, template=template
            )
            for name, template in _templates().items()
        }
        self.asked: list[dict[str, Any]] = []
        self.problems: set[str] = set()
        self.gap, self.on_mains, self.foreign, self.up = 0.0, True, False, True
        self._last: float | None = None
        self._looked = 0.0
        for pipeline in self.pipelines.values():
            pipeline.ensure_index()
        embed = self.provider.embed
        self.vectors = [embed([text], "query").vectors[0] for _, text in self.questions]

    def digests(self) -> dict[str, str | None]:
        return {name: self.provider.identity(name).digest for name in (MODEL, EMBEDDING)}

    def close(self) -> None:
        self.tracing.shutdown()
        self.client.close()
        self.provider.close()
        self.engine.dispose()

    def ask(self, number: int, block: live.Block | None) -> None:
        place = number % len(self.questions)
        case, question = self.questions[place]
        at = datetime.now(UTC)
        now = time.time()  # The wall clock: it also shows a computer that slept.
        self.gap = max(self.gap, now - (self._last or now))
        self._last = now
        pipeline = self._set(block, at, place)
        began = time.monotonic()
        result = pipeline.ask(question)
        took = time.monotonic() - began
        self.sender.build_and_send(result.events, result.request_id)
        self.asked.append(
            {
                "case_id": case,
                "at": at.isoformat(timespec="milliseconds"),
                "status": result.status,
                "s": round(took, 3),
                "faulty": block is not None and block.faulty(at),
            }
        )

    def _set(self, block: live.Block | None, at: datetime, place: int) -> Pipeline:
        """Turns the fault of the block on or off, and gives the pipeline to ask."""
        self.switch.off()
        if block is None or not block.faulty(at) or block.scenario.fault is None:
            return self.pipelines["baseline"]
        kind, level = block.scenario.fault.type, block.level
        if kind == "prompt_regression":
            return self.pipelines[str(level)]
        assert isinstance(level, float)  # noqa: S101 - the schema's rule
        if kind == "latency_increase":
            self.switch.delay_ms = level
        elif kind == "token_increase":
            self.switch.token_factor = level
        elif kind == "retrieval_degradation" and level == 1.0:
            self.switch.other_vector = self.vectors[(place + 1) % len(self.vectors)]
        else:
            raise ValueError("this fault cannot be injected here")
        return self.pipelines["baseline"]

    def look(self) -> None:
        """Every half minute: power, foreign models, services."""
        if time.monotonic() - self._looked < LOOK_S:
            return
        self._looked = time.monotonic()
        self.on_mains &= bool(old.power_state()["on_mains"])
        names = {m["name"].removesuffix(":latest") for m in old.ollama_ps()}
        self.foreign |= bool(names - {MODEL, EMBEDDING})
        shown = self.stack.compose("ps", "--status", "running", "--services", check=False)
        self.up &= set(shown.split()) >= RUNNING

    def invalid(self, same_digests: bool = True) -> list[Reason]:
        return live.reasons(
            longest_gap_s=self.gap,
            on_mains=self.on_mains,
            foreign_model=self.foreign,
            same_digests=same_digests,
            services_up=self.up,
        )


def _templates() -> dict[str, prompt.Template]:
    found = {"baseline": prompt.DEFAULT}
    for name in ("degraded", "degraded-2"):
        content = releases.load_prompt(ROOT / "release" / "prompts" / f"{name}.json")
        found[name] = prompt.Template(content.prompt_id, content.label, content.system)
    return found


def _declare(stack: Stack, start: datetime, end: datetime) -> subprocess.Popen[bytes]:
    """The command that a person uses, beside the traffic, so that no question waits for it."""
    command = [sys.executable, "-m", "driftwatch_detector.declare", "--project", PROJECT_ID]
    command += [f"--from={start:%Y-%m-%dT%H:%M:%SZ}", f"--to={end:%Y-%m-%dT%H:%M:%SZ}"]
    env = {k: v for k, v in stack.env.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
    return subprocess.Popen(
        command, cwd=ROOT, env=env | stack.settings_env(), stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )  # fmt: skip


def _traffic(session: Session, course: live.Course) -> list[Reason]:
    number, due = 0, time.monotonic()
    declaring: subprocess.Popen[bytes] | None = None
    shown: live.Block | None = None
    while (now := datetime.now(UTC)) < course.end:
        if declaring is None and now >= course.baseline_end + timedelta(seconds=5):
            declaring = _declare(session.stack, course.baseline_start, course.baseline_end)
        block = next((b for b in course.blocks if b.start <= now < b.end), None)
        if block is not None and block is not shown:
            _say(f"block {block.scenario.name} {block.level or ''} until {block.end:%H:%M} UTC")
            shown = block
        try:
            session.ask(number, block)
            session.look()
        except Exception as error:  # The application answers every failure; this is not one.
            session.problems.add(type(error).__name__)
            session.up = False
        if found := session.invalid():
            return found
        number, due = number + 1, max(due + EVERY_S, time.monotonic())
        time.sleep(max(0.0, due - time.monotonic()))
    if declaring is None or declaring.wait(timeout=60) != 0:
        session.problems.add("the baseline was not declared")
        session.up = False
    time.sleep(SETTLED.total_seconds())
    session._looked = 0.0
    session.look()
    return session.invalid()


def _record(
    block: live.Block, course: live.Course, split: Split, attempt: int, invalid: list[Reason],
    session: Session,
) -> RunRecord:  # fmt: skip
    asked = [a for a in session.asked if block.start <= datetime.fromisoformat(a["at"]) < block.end]
    configs = load_current()
    series: dict[str, Series] = {}
    alerts: list[Alert] = []
    if not invalid:
        try:
            series, alerts = outcome(session.engine, PROJECT_ID, configs, block.start, block.end)
        except Incomplete:
            invalid = ["service_failed"]
    scenario = block.scenario
    return RunRecord(
        scenario_id=scenario.scenario_id,
        scenario_version=scenario.scenario_version,
        scenario_sha256=scenario.sha256,
        kind="live-model",
        split=split,
        level=block.level,
        expected=block.expected,
        harmful=scenario.fault is not None,
        repeat=block.repeat,
        attempt=attempt,
        seed=block.seed,
        clock="wall",
        baseline_start=course.baseline_start,
        baseline_end=course.baseline_end,
        watch_start=block.start,
        watch_end=block.end,
        fault_start=block.fault_start,
        fault_end=None if block.fault_start is None else block.end,
        requests=len(asked),
        failed_requests=sum(a["status"] != 200 for a in asked),
        configurations={c.detector_id: c.sha256 for c in configs},
        series=series,
        # One store holds the alerts of the whole session; a block owns those of its windows.
        alerts=[a for a in alerts if block.start <= a.window_start < block.end],
        invalid=invalid,
    )


def _once(
    scenarios: list[Scenario], split: Split, attempt: int, ready: dict[str, Any]
) -> tuple[list[RunRecord], Any]:
    stack = Stack(services=SERVICES, capture=(PROJECT_ID,))
    told: dict[str, Any] = {"attempt": attempt, "conditions": ready}
    for name in [n for n in os.environ if n.startswith(("DRIFTWATCH_", "DW_"))]:
        del os.environ[name]
    try:
        with stack:
            os.environ.update(
                stack.settings_env()
                | {
                    "DRIFTWATCH_MODEL_PROVIDER": "ollama",
                    "DRIFTWATCH_SAMPLE_API_URL": stack.api,
                    "DRIFTWATCH_SAMPLE_API_TOKEN": stack.token,
                    "DRIFTWATCH_CAPTURE_ALLOWLIST": json.dumps([PROJECT_ID]),
                }
            )
            session = Session(stack, load_settings(env_file=None), split)
            try:
                before = session.digests()
                course = live.course(scenarios, split, datetime.now(UTC))
                _say(f"baseline from {course.baseline_start:%H:%M}, end {course.end:%H:%M} UTC")
                invalid = _traffic(session, course)
                same = session.digests() == before
                invalid = session.invalid(same) or invalid
                runs = [_record(b, course, split, attempt, invalid, session) for b in course.blocks]
                told |= {
                    "digests": before,
                    "same_digests": same,
                    "invalid": invalid,
                    "problems": sorted(session.problems),
                    "longest_gap_s": round(session.gap, 1),
                    "statuses": dict(Counter(str(a["status"]) for a in session.asked)),
                    "events_failed": session.sender.delivery.failed,
                    "questions": session.asked,
                }
            finally:
                session.close()
    finally:
        for name in [n for n in os.environ if n.startswith("DRIFTWATCH_")]:
            del os.environ[name]
        for model in (MODEL, EMBEDDING):
            unload(model)
    return runs, told


def unload(model: str) -> None:
    """Only the two models of the sample application, which this script loaded."""
    way = ("embed", "input") if model == EMBEDDING else ("generate", "prompt")
    old.http_json(f"{old.OLLAMA}/api/{way[0]}", {"model": model, way[1]: "", "keep_alive": 0})


def session_part(split: Split, output: Path, faults: int, reason: str | None) -> int:
    chosen, found = load_set(SET)
    # Faults are left out from the end only, as the plan of priorities says.
    scenarios = [s for s in found if s.fault is None and split == "held_out"]
    scenarios += [s for s in found if s.fault is not None][:faults]
    target = benchmark.guard_folder(output)
    run_id = f"bench-{secrets.token_hex(6)}"
    revision = benchmark.commit(ROOT)  # Before the ledger changes a tracked file.
    freeze = None
    ready = wait_ready(f"session {split}")  # Before the ledger says that a run began.
    if split == "held_out":
        now = benchmark.freeze_now(ROOT, scenarios) | {"engine_sha256": engine_hash()}
        folder = ROOT / benchmark.FOLDER
        freeze = ledger.begin(folder, run_id, "live-model", now, scenarios, reason)
    header = Header(
        run_id=run_id,
        kind="live-model",
        split=split,
        set_id=chosen.set_id,
        set_version=chosen.set_version,
        set_sha256=chosen.sha256,
        commit=revision,
        engine_sha256=engine_hash(),
        freeze_sha256=freeze,
        planned_runs=sum(len(records.planned(s, split)) for s in scenarios),
        controls=False,
        drafts_note=benchmark.DRAFTS["live-model"],
    )
    runs, told = _once(scenarios, split, 1, ready)
    sessions = [told]
    if any(not run.valid for run in runs):
        _say(f"invalid: {told['invalid'] or 'a window without a state'}; repeated once")
        try:
            again, told = _once(scenarios, split, 2, wait_ready("the repeat"))
        except SystemExit as error:  # What the first session left behind is still written.
            _say(str(error))
        else:
            runs, sessions = [*runs, *again], [*sessions, told]
    result = Result(header=header, scenarios=scenarios, runs=records.in_order(runs, scenarios))
    done = benchmark.write(target, result)
    write_text(
        target / "session.json",
        json.dumps(
            {
                "header": "evidence kind: live-model; machine: home",
                "commit": header.commit,
                "run_id": run_id,
                "sessions": sessions,
            },
            indent=1,
        )
        + "\n",
    )
    for row in done.analysis["rows"]:
        r = row["runs"]
        times = r["time_to_detect_s"]["values"]
        _say(f"{row['scenario']} {row['level']} {row['detector']}: detected {r['detected']} of "
             f"{r['evaluable']}, {times}, false alerts {r['false_alerts']}")  # fmt: skip
    return 0 if done.complete else 21


# ----- the release gate


def _register(env: dict[str, str], folder: Path, name: str, changes: dict[str, str]) -> str:
    """The reference of the new release, such as sample-rag@2."""
    command = [sys.executable, str(ROOT / "scripts" / "register_release.py"), "--name", name]
    command += ["--prompt", str(ROOT / "release" / "prompts" / "baseline.json")]
    own = env | {f"DRIFTWATCH_{key}": value for key, value in changes.items()}
    done = subprocess.run(
        command, env=own, cwd=folder, capture_output=True, text=True, timeout=600, check=True
    )
    found = re.search(r"^release (\S+)  \S+  new$", done.stdout, re.M)
    if found is None:
        raise SystemExit(f"{name}: the release is not new")
    return found[1]


def _digests() -> dict[str, str]:
    """Of the two models of the sample application, as Ollama lists them."""
    listed = old.http_json(f"{old.OLLAMA}/api/tags")[1]["models"]
    return {m["name"]: m["digest"] for m in listed if m["name"].startswith((MODEL, EMBEDDING))}


def _judged(run: dict[str, Any], before: dict[str, Any], after: dict[str, Any], gap: float,
            same: bool) -> list[Reason]:  # fmt: skip
    names = {m["name"].removesuffix(":latest") for one in (before, after) for m in one["models"]}
    return live.reasons(
        longest_gap_s=gap,
        on_mains=before["on_mains"] and after["on_mains"],
        foreign_model=bool(names - {MODEL, EMBEDDING}),
        same_digests=same,
        services_up=run["state"] == "completed",
    )


def _check(env: dict[str, str], out: Path, name: str, candidate: str, attempt: int) -> list[Reason]:
    policy = ROOT / "release" / "policies" / "sample-rag-2.json"
    kept = out / (name if attempt == 1 else f"{name}-attempt-{attempt}")
    digests = _digests()
    with tempfile.TemporaryDirectory(prefix="dw-live-") as one:
        before = measure_release.conditions()
        both = ("--baseline", "sample-rag@1", "--candidate", candidate)
        code = measure_release._command(env, Path(one), *both, policy=policy)
        after = measure_release.conditions()
        made = Path(one) / "release-check"
        if not made.is_dir():
            raise SystemExit(f"{name}: exit code {code} and no output")
        shutil.copytree(made, kept)
    run = json.loads((kept / "saved-run.json").read_text("utf-8"))
    gap = measure_release.unexplained(kept)
    invalid = _judged(run, before, after, gap, _digests() == digests)
    decision = json.loads((kept / "decision.json").read_text("utf-8"))
    told = {
        "header": "evidence kind: live-model; machine: home",
        "commit": benchmark.commit(ROOT),
        "candidate": name,
        "reference": candidate,
        "attempt": attempt,
        "exit_code": code,
        "outcome": decision["outcome"],
        "reasons": decision["reasons"],
        "unexplained_s": round(gap, 1),
        "invalid": invalid,
        "before": before,
        "after": after,
    }
    write_text(kept / "conditions.json", json.dumps(told, indent=1) + "\n")
    _say(f"{name}: exit code {code} {decision['outcome']} {decision['reasons']} {invalid}")
    return invalid


def release_part(output: Path) -> int:
    out = benchmark.guard_folder(output)
    start = wait_ready("release gate")
    stack = Stack(services=("postgres",))
    for name in [n for n in os.environ if n.startswith(("DRIFTWATCH_", "DW_"))]:
        del os.environ[name]
    try:
        with stack:
            # Run, not started: "up --wait" does not wait for the end of a one-off service.
            stack.compose("run", "--rm", "--no-deps", "-T", "migrate")
            env = dict(os.environ) | stack.settings_env() | {"DRIFTWATCH_MODEL_PROVIDER": "ollama"}
            with tempfile.TemporaryDirectory(prefix="dw-live-") as empty:
                place = Path(empty)
                first = _register(env, place, "sample-rag", {})
                if first != "sample-rag@1":
                    raise SystemExit("the baseline is not the first release")
                known = {
                    name: _register(env, place, release, changes)
                    for name, (release, changes) in CANDIDATES.items()
                }
            for name, reference in known.items():
                if _check(env, out, name, reference, 1):
                    _check(env, out, name, reference, 2)
    finally:
        for model in (MODEL, EMBEDDING):
            unload(model)
    record = {
        "header": "evidence kind: live-model; machine: home",
        "commit": benchmark.commit(ROOT),
        "conditions": start,
        "candidates": known,
    }
    write_text(out / "candidates.json", json.dumps(record, indent=1) + "\n")
    return 0


# ----- the same result twice


def twice_part(result: Path, output: Path) -> int:
    """Two more processes, each with another order of every hash. Every export must be equal."""
    if output.exists():
        raise SystemExit("the output exists already; it is never replaced")
    command = [str(Path(sys.executable).with_name("driftwatch")), "benchmark", "report"]
    found = []
    with tempfile.TemporaryDirectory(prefix="dw-live-") as one:
        for seed in ("1", "2"):
            folder = Path(one) / seed
            subprocess.run(
                [*command, "--result", str(result.resolve()), "--output", str(folder)],
                env=os.environ | {"PYTHONHASHSEED": seed}, check=True, timeout=600,
                stdout=subprocess.DEVNULL,
            )  # fmt: skip
            hashes = {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())
            }
            found.append({"pythonhashseed": seed, "files": hashes})
    first = {p: hashlib.sha256((result.parent / p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
             for p in found[0]["files"]}  # fmt: skip
    same = found[0]["files"] == found[1]["files"] == first
    kind = json.loads(result.read_text("utf-8"))["header"]["kind"]
    record = {
        "header": f"evidence kind: {kind}; machine: home",
        "commit": benchmark.commit(ROOT),
        "result_file": result.parent.name,
        "result_sha256": file_hash(result),
        "identical": same,
        "stored_exports": first,
        "repeats": found,
    }
    write_text(output, json.dumps(record, indent=1) + "\n")
    _say(f"identical: {same}")
    return 0 if same else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Live part of the benchmark", allow_abbrev=False)
    parts = parser.add_subparsers(dest="part", required=True)
    one = parts.add_parser("session", allow_abbrev=False)
    one.add_argument("--split", choices=("calibration", "held_out"), required=True)
    one.add_argument("--output", required=True)
    one.add_argument("--faults", type=int, choices=range(1, 5), default=4, help="first priorities")
    one.add_argument("--reason", default=None)
    gate = parts.add_parser("release", allow_abbrev=False)
    gate.add_argument("--output", required=True)
    both = parts.add_parser("twice", allow_abbrev=False)
    both.add_argument("--result", required=True)
    both.add_argument("--output", required=True)
    given = parser.parse_args()
    if given.part == "session":
        return session_part(given.split, Path(given.output), given.faults, given.reason)
    if given.part == "release":
        return release_part(Path(given.output))
    return twice_part(Path(given.result), Path(given.output))


if __name__ == "__main__":
    sys.exit(main())
