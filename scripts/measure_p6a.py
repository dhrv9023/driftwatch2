# ruff: noqa: S608 - the statements hold names and times of this file only.
"""The measurements of Phase 6A: runner profile (I1), quiet run (I2) and staleness (I3).

    uv run python scripts/measure_p6a.py i1 --dry-run     # one short run of every condition
    uv run python scripts/measure_p6a.py i1               # about 45 minutes
    uv run python scripts/measure_p6a.py i2               # I2 and I3, about 2 hours 50 minutes

Procedure and criteria: docs/phase-6a/PREREGISTRATION.md sections 5 to 8. Home laptop, Windows
only. A result is never replaced. No question, answer, name of the computer or path is written.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

assert sys.platform == "win32"  # noqa: S101 - mypy skips the rest elsewhere

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import httpx  # noqa: E402
import measure_p2_17 as old  # noqa: E402
import measure_p3_12 as phase3  # noqa: E402
import measure_p4_11 as phase4  # noqa: E402
import proof_detection  # noqa: E402
from driftwatch_detection.config import load_current  # noqa: E402
from driftwatch_sample_rag.corpus import load_questions  # noqa: E402
from p3_12_verdict import Run  # noqa: E402
from p4_11_verdict import invalid_reasons, recompute, write_host, write_vm  # noqa: E402
from p6a_verdict import profile_verdict, quiet_verdict, stale_verdict  # noqa: E402
from sample_client import SAMPLE_SERVICES, ask, until  # noqa: E402
from stack import PROJECT_ID, Stack  # noqa: E402
from vm_sampler import VmSampler  # noqa: E402

OUT = ROOT / "docs" / "evidence" / "phase-6a" / "outputs"
CORE = ("redis", "postgres", "migrate", "api", "worker")
SEQUENCE = ("A", "A", "A", "D", "M", "A", "M", "D", "D", "M", "A")  # The first is the warm-up.
MODEL, EMBEDDING = "qwen2.5:1.5b", "nomic-embed-text:v1.5"
BEFORE = 1_440
EVERY_S, WARM_UP_S = 5.0, 120.0
BASELINE, WATCH = timedelta(minutes=30), timedelta(hours=2)
GAP_S = 120.0  # A longer one between two questions: the computer slept.
MAX_WAIT_S = 2 * 3600.0  # For the conditions of a start.
_AGE = "SELECT extract(epoch FROM clock_timestamp() - beat_at) FROM detection.heartbeats"
_NOW = "SELECT to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US+00:00')"


def _save(target: Path, record: dict[str, Any]) -> None:
    target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")


def _record(kind: str) -> dict[str, Any]:
    versions = phase4._versions()
    changed = subprocess.run(["git", "status", "-s", "-uno"], cwd=ROOT, capture_output=True)
    return {
        "header": f"evidence kind: {kind}; machine: home",
        "commit": versions.pop("commit") + ("+changes" if changed.stdout.strip() else ""),
        "versions": versions,
        "configurations": {c.detector_id: c.sha256 for c in load_current()},
    }


def _wait_ready(name: str, dry: bool) -> None:
    waited = 0.0
    while not dry and (reasons := phase3.not_ready()):
        if waited >= MAX_WAIT_S:
            raise SystemExit(f"{name} not started: {reasons}")
        if waited % 600 == 0:
            print(f"{name} waits: {reasons}", flush=True)
        time.sleep(30)
        waited += 30


# ----- I1


def _before(stack: Stack, count: int) -> datetime:
    """The requests of the 2 hours before the load, and their model calls. Gives their begin."""
    traffic = proof_detection.Proof(stack, "")
    now = datetime.now(UTC)
    start = now - timedelta(hours=2)
    events = traffic.traffic(PROJECT_ID, start, now - start, count, capture=True)
    if set(traffic.send(PROJECT_ID, events)) != {202}:
        raise RuntimeError("the requests before the load were not accepted")
    until(lambda: stack.redis_cli("XLEN", old.STREAM_EVENTS) == "0" or None, "drain", timeout=120)
    return start


def _declare(stack: Stack, start: datetime, end: datetime) -> None:
    """With the command that a person uses. Whole seconds, as the command wants them."""
    command = [sys.executable, "-m", "driftwatch_detector.declare", "--project", PROJECT_ID]
    command += [f"--from={start:%Y-%m-%dT%H:%M:%SZ}", f"--to={end:%Y-%m-%dT%H:%M:%SZ}"]
    env = {k: v for k, v in stack.env.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
    done = subprocess.run(
        command, cwd=ROOT, env=env | stack.settings_env(), capture_output=True, timeout=60
    )
    if done.returncode:
        raise RuntimeError("the baseline was not declared")


def _until_the_next_look(stack: Stack) -> None:
    """The load lasts about 13 s and the runner looks every 30 s. To have its work during the
    load, as the protocol wants it, the declaration begins 4 s before a look."""
    age = float(stack.psql(_AGE))
    time.sleep((30 - 4 - age) % 30)


def _body(
    stack: Stack, condition: str, small: bool, guard: phase4.HostGuard, record: Run
) -> set[str]:
    """Start, the events before, idle, load, drain. Returns the models resident at the end."""
    events_n, idle = (1_000, 5.0) if small else (10_000, 60.0)
    stack.up()
    generator: old.Generator | None = None
    try:
        start = _before(stack, BEFORE)
        if condition == "M":
            old.ollama_load(MODEL)
        guard.abort.wait(idle)
        if condition == "M":
            generator = old.Generator(MODEL)
            generator.start()
        if condition != "A":
            _until_the_next_look(stack)
        load_began = stack.psql(_NOW)
        if condition != "A":
            _declare(stack, start, start + timedelta(minutes=50))
        record |= phase3._load(stack, events_n, guard.abort)
        if generator is not None:
            generator.finish()
        loaded = old.ollama_ps()
        names = {model["name"].removesuffix(":latest") for model in loaded}
        record |= {
            "models_at_end": sorted(names),
            "chosen_model_at_end": names == {MODEL},
            "gpu_share_at_end": [model["gpu_share"] for model in loaded],
            "container_memory_mib": phase4._memory(stack),
        }
        if condition != "A":
            record |= _runner(stack, load_began)
        if generator is not None:
            speeds = [r["tokens_per_s"] for r in generator.records if r["tokens_per_s"]]
            record |= {
                "generations": len(generator.records),
                "generations_failed": sum(r["status"] != 200 for r in generator.records),
                "tokens_per_s": statistics.median(speeds) if speeds else None,
            }
        return names
    finally:
        if generator is not None:
            generator.stop.set()


def _runner(stack: Stack, load_began: str) -> dict[str, Any]:
    rows = stack.psql(
        "SELECT detector_id || ' ' || state || ' ' || count(*) FROM detection.detections"
        f" WHERE created_at >= '{load_began}' GROUP BY detector_id, state ORDER BY 1"
    ).splitlines()
    age = stack.psql(_AGE)
    first = stack.psql(
        f"SELECT extract(epoch FROM min(created_at) - '{load_began}'), extract(epoch FROM"
        f" max(created_at) - '{load_began}') FROM detection.detections"
        f" WHERE created_at >= '{load_began}'"
    )
    return {
        "detections_after_load_start": sum(int(row.split()[2]) for row in rows),
        "detections_by_state": rows,
        "first_and_last_detection_s": [float(x) for x in first.split("|") if x],
        "heartbeat_age_s": round(float(age), 1) if age else None,
    }


def _one(number: int, condition: str, small: bool, out: Path) -> Run:
    """One run on a fresh stack, which is removed again whatever happens."""
    record: Run = {
        "evidence_kind": "live-model" if condition == "M" else "fixture",
        "run": number,
        "condition": condition,
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "small": small,
        "power": old.power_state(),
    }
    began_at = time.monotonic()
    services = CORE if condition == "A" else (*CORE, "detector")
    stack = Stack(services=services, rate_limit=1_000_000, capture=(PROJECT_ID,))
    failure: str | None = None
    problems: list[str] = []
    guard, names = phase4.HostGuard(), set[str]()
    vm_file, host_file = (out / f"run-{number:02}-{condition}-{x}.csv" for x in ("vm", "host"))
    try:
        with VmSampler() as sampler, guard:
            guard.sampler = sampler
            window = sampler.now()
            try:
                names = _body(stack, condition, small, guard, record)
            except Exception as error:
                failure = type(error).__name__
            window_end = sampler.now()
            problems = sampler.problems(window)
            samples = [s for s in sampler.samples if window <= s.t <= window_end]
        write_vm(vm_file, samples)
        write_host(host_file, guard.samples)
        if samples:
            record |= recompute(vm_file, host_file)
        if failure is None:
            record |= phase3._correctness(stack, 1_000 if small else 10_000)
    except Exception as error:
        failure = failure or type(error).__name__
    finally:
        stack.down()
        if condition == "M":
            old.ollama_unload(MODEL)
    invalid = invalid_reasons(problems, failure)
    if names - {MODEL}:
        invalid.append("a model of another session appeared")
    if old.seconds_since_input() < time.monotonic() - began_at:
        invalid.append("keyboard or mouse input during the run")
    if old.process_counts()["windows_update"]:
        invalid.append("a Windows Update worker appeared")
    if not old.power_state()["on_mains"]:
        invalid.append("mains power was lost")
    if guard.low_memory:
        invalid.append("aborted: too little Windows memory")
    return record | {
        "sampler_problems": problems,
        "aborted_low_memory": guard.low_memory,
        "valid": not invalid,
        "invalid_reasons": invalid,
        "seconds": round(time.monotonic() - began_at, 1),
    }


def profile(dry: bool) -> int:
    out = Path(tempfile.mkdtemp(prefix="dw-6a-i1-")) if dry else OUT / "i1"
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise SystemExit("results exist already; runs are never replaced")
    sequence = ("A", "D", "M") if dry else SEQUENCE
    record = _record("fixture (A, D) and live-model (M)")
    record |= {"model": MODEL, "order": "".join(sequence), "runs": []}
    target = out / "sequence.json"

    def go(number: int, condition: str) -> None:
        _wait_ready(f"run {number}", dry)
        run = _one(number, condition, dry, out)
        record["runs"].append(run)
        _save(target, record)
        names = (
            "host_available_min_mb",
            "events_per_s",
            "batch_p95_ms",
            "detections_after_load_start",
            "heartbeat_age_s",
        )
        lowest = (run.get("vm") or {}).get("available_min_mib")
        shown = {name: run.get(name) for name in names}
        print(f"run {number} {condition} {run['invalid_reasons']} vm={lowest} {shown}", flush=True)
        if not dry:
            time.sleep(phase3.COOL_DOWN_S)

    for number, condition in enumerate(sequence):
        go(number, condition)
    if not dry:
        again = [r for r in record["runs"][1:] if not r["valid"] and not r["aborted_low_memory"]]
        for run in again:  # Once, at the end.
            go(len(record["runs"]), run["condition"])
        record["verdict"] = profile_verdict(record["runs"][1:])
        _save(target, record)
        print(json.dumps(record["verdict"], indent=1))
    return 0


# ----- I2 and I3


class Questions:
    """One question every 5 s, whatever the last one took: 40 in their order, again and again."""

    def __init__(self, stack: Stack) -> None:
        self.stack = stack
        self.asked: list[dict[str, Any]] = []
        self.stop = threading.Event()
        # q01 to q20 as the owner approved them, then the drafts. No held-out file is opened.
        drafts = json.loads((ROOT / "datasets" / "rag" / "draft_questions.json").read_text("utf-8"))
        self.cases = [(q.question_id, q.question) for q in load_questions()]
        self.cases += [(q["id"], q["question"]) for q in drafts["questions"]]
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self) -> None:
        number, due = 0, time.monotonic()
        while not self.stop.is_set():
            case, question = self.cases[number % len(self.cases)]
            began, at = time.monotonic(), datetime.now(UTC)
            try:
                status: int | str = ask(self.stack, question)[0]
            except (OSError, ValueError) as error:
                status = type(error).__name__
            took = time.monotonic() - began
            stamp = at.isoformat(timespec="milliseconds")
            self.asked.append({"case_id": case, "at": stamp, "status": status, "s": round(took, 3)})
            number, due = number + 1, max(due + EVERY_S, time.monotonic())
            self.stop.wait(max(0.0, due - time.monotonic()))


def _aligned(moment: datetime) -> datetime:
    """The next multiple of ten minutes."""
    return datetime.fromtimestamp((int(moment.timestamp()) // 600 + 1) * 600, UTC)


def _sleep_until(moment: datetime, problems: list[str]) -> None:
    """Notes what makes the run invalid: a sleeping computer, lost power, a foreign model."""
    last = time.time()
    while datetime.now(UTC) < moment:
        time.sleep(min(10.0, max(0.1, (moment - datetime.now(UTC)).total_seconds())))
        if time.time() - last > GAP_S:
            problems.append("the computer slept")
        last = time.time()
        if not old.power_state()["on_mains"]:
            problems.append("mains power was lost")
        try:
            names = {m["name"].removesuffix(":latest") for m in old.ollama_ps()}
        except Exception as error:
            problems.append(f"Ollama does not answer: {type(error).__name__}")
        else:
            if names - {MODEL, EMBEDDING}:
                problems.append("a model of another session appeared")


def _json(stack: Stack, path: str) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {stack.token}"}
    found: dict[str, Any] = httpx.get(stack.api + path, headers=headers, timeout=30).json()
    return found


def _records(stack: Stack, table: str) -> list[dict[str, Any]]:
    rows = stack.psql(f"SELECT content FROM detection.{table} ORDER BY created_at")
    return [json.loads(row) for row in rows.splitlines()]


def _quiet(
    stack: Stack, record: dict[str, Any], length: tuple[timedelta, timedelta], warm: float
) -> None:
    baseline, watch = length
    problems: list[str] = []
    questions = Questions(stack)
    questions.thread.start()
    begin = _aligned(datetime.now(UTC) + timedelta(seconds=warm))
    middle, end = begin + baseline, begin + baseline + watch
    record["course"] = {
        name: moment.isoformat()
        for name, moment in (("baseline", begin), ("watch", middle), ("end", end))
    }
    print(f"baseline from {begin:%H:%M}, watch from {middle:%H:%M} to {end:%H:%M} UTC", flush=True)
    try:
        _sleep_until(middle + timedelta(seconds=5), problems)
        _declare(stack, begin, middle)
        # The last window must settle and be looked at.
        _sleep_until(end + timedelta(seconds=60 + 3 * 30), problems)
    finally:
        questions.stop.set()
        questions.thread.join(timeout=250)
    record["questions"] = questions.asked
    detections = [
        d
        for d in _records(stack, "detections")
        if middle <= datetime.fromisoformat(d["window_start"]) < end
    ]
    newest = {(d["detector_id"], d["window_start"]): d for d in detections}  # Newest last.
    states: dict[str, Counter[str]] = {}
    for (detector, _), one in newest.items():
        states.setdefault(detector, Counter())[one["state"]] += 1
    alerts = _records(stack, "alerts")
    record["detections"], record["alerts"] = detections, alerts
    record["alerts_by_api"] = len(_json(stack, "/v1/alerts?limit=100")["alerts"])
    raised = Counter(a["detector_id"] for a in alerts)
    expected = {c.detector_id: int(watch / c.length) for c in load_current()}
    record["verdict_i2"] = quiet_verdict(states, raised, expected)
    gaps = [
        (datetime.fromisoformat(b["at"]) - datetime.fromisoformat(a["at"])).total_seconds()
        for a, b in zip(questions.asked, questions.asked[1:], strict=False)
    ]
    if max(gaps, default=0) > GAP_S:
        problems.append("more than 120 s between two questions")
    record["statuses"] = dict(Counter(str(q["status"]) for q in questions.asked))
    record["invalid_reasons"] = sorted(set(problems))
    record["valid"] = not problems


def _staleness(stack: Stack) -> dict[str, Any]:
    """I3, every look kept."""
    looks: list[dict[str, Any]] = []
    proof = proof_detection.Proof(stack, "")
    before = _records(stack, "alerts")

    def look(began: float) -> dict[str, Any]:
        runner, age = _json(stack, "/v1/detectors")["runner"], proof.age()
        looks.append(
            {"s": round(time.monotonic() - began, 1), "stale": runner["stale"], "metric": age}
        )
        return looks[-1]

    def wait(limit: float, wanted: bool) -> tuple[float | None, float | None]:
        began = time.monotonic()
        while time.monotonic() - began < limit:
            now = look(began)
            if now["stale"] is wanted and (not wanted or now["metric"] > 120):
                return now["s"], now["metric"]
            time.sleep(5)
        return None, None

    began = time.monotonic()
    stack.compose("stop", "detector")
    stopping = time.monotonic() - began
    stale_after, metric = wait(200, True)
    began = time.monotonic()
    stack.compose("start", "detector")
    starting = time.monotonic() - began
    fresh_after, _ = wait(200, False)
    time.sleep(75)  # Two more looks of the runner.
    doubled = int(
        stack.psql(
            "SELECT count(*) FROM (SELECT 1 FROM detection.detections GROUP BY project_id,"
            " detector_id, detector_version, window_start, revision HAVING count(*) > 1) t"
        )
    )
    windows = {(a["detector_id"], a["window_start"]) for a in before}
    after = _records(stack, "alerts")[len(before) :]
    added = sum((a["detector_id"], a["window_start"]) in windows for a in after)
    return {
        "stop_took_s": round(stopping, 1),
        "stale_after_s": stale_after,
        "metric_then": metric,
        "start_took_s": round(starting, 1),
        "fresh_after_s": fresh_after,
        "windows_with_two_detections": doubled,
        "second_alerts": added,
        "looks": looks,
        "result": stale_verdict(stale_after, metric, fresh_after, doubled, added),
    }


def quiet(dry: bool, attempt: int) -> int:
    folder = Path(tempfile.mkdtemp(prefix="dw-6a-i2-")) if dry else OUT / "i2"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"run-{attempt}.json"
    if target.exists():
        raise SystemExit("the result exists already; it is never replaced")
    record = _record("live-model")
    record |= {"attempt": attempt, "chat": MODEL, "embedding": EMBEDDING}
    _wait_ready("I2", dry)
    began = time.monotonic()
    stack = Stack(
        services=(*SAMPLE_SERVICES, "detector"),
        capture=(PROJECT_ID,),
        extra={"DW_MODEL_PROVIDER": "ollama"},
    )
    try:
        with stack:
            ten = timedelta(minutes=10)
            _quiet(stack, record, (ten, ten) if dry else (BASELINE, WATCH), 5 if dry else WARM_UP_S)
            _save(target, record)
            record["i3"] = _staleness(stack)
    except Exception as error:
        record["valid"] = False
        record.setdefault("invalid_reasons", []).append(
            f"procedure failure: {type(error).__name__}"
        )
    finally:
        phase3._unload(MODEL, EMBEDDING)
        record["seconds"] = round(time.monotonic() - began)
        _save(target, record)
    shown = ("valid", "invalid_reasons", "statuses", "verdict_i2", "seconds")
    print(json.dumps({name: record.get(name) for name in shown}, indent=1))
    print(json.dumps({k: v for k, v in record.get("i3", {}).items() if k != "looks"}, indent=1))
    print(target if dry else target.relative_to(ROOT))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Measurements of Phase 6A")
    parser.add_argument("what", choices=("i1", "i2"))
    parser.add_argument("--dry-run", action="store_true", help="short; nothing is kept")
    parser.add_argument("--attempt", type=int, choices=(1, 2), default=1, help="2: after invalid")
    options = parser.parse_args()
    if options.what == "i1":
        return profile(options.dry_run)
    return quiet(options.dry_run, options.attempt)


if __name__ == "__main__":
    raise SystemExit(main())
