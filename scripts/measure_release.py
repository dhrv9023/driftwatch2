"""The live measurements M1 to M4, exactly as in docs/phase-6/PREREGISTRATION-v2.md.

    uv run python scripts/measure_release.py --dry-run    # two trials with the stub, elsewhere
    uv run python scripts/measure_release.py              # the whole sequence, about two hours

Home laptop, Windows only. Every observation is saved, valid or not, under
docs/evidence/phase-6/release-v2. Nothing there is replaced: a started file is continued at the next
trial, and a check that has its folder is not run again. No question, answer or prompt is written.
What the figures mean is computed from these files by scripts/phase6_facts.py, not here.

The first measurements, I1 to I4 of version 1, were made by this script as it was at `d015841`;
their files under docs/evidence/phase-6/release stay as they are.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

assert sys.platform == "win32"  # noqa: S101 - mypy skips the rest elsewhere

ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import measure_p2_17 as old  # noqa: E402
from driftwatch_cli import release, releases  # noqa: E402
from driftwatch_core.settings import Settings, load_settings  # noqa: E402
from driftwatch_evaluations.dataset import Dataset  # noqa: E402
from driftwatch_evaluations.evaluators import deterministic  # noqa: E402
from driftwatch_evaluations.release.policy import load_policy  # noqa: E402
from driftwatch_evaluations.release.saved import sealed  # noqa: E402
from driftwatch_evaluations.release.verify import used_by  # noqa: E402
from driftwatch_evaluations.release.versions import Release  # noqa: E402
from driftwatch_ingest.connections import make_engine  # noqa: E402
from driftwatch_ingest.pricing import load_catalog  # noqa: E402
from driftwatch_ingest.registry import Registry  # noqa: E402
from stack import Stack  # noqa: E402

OUT: Final = ROOT / "docs" / "evidence" / "phase-6" / "release-v2"
DATASET: Final = ROOT / "datasets" / "rag"
PROMPTS: Final = ROOT / "release" / "prompts"
POLICIES: Final = ROOT / "release" / "policies"
COMMAND: Final = str(Path(sys.executable).with_name("driftwatch"))
TRIALS: Final = 30
MAX_ATTEMPTS: Final = 2  # Section 7: an invalid run is repeated once.
# Section 6: A B B A A B. "candidate" is the same release as "baseline".
ORDER: Final = ("baseline", "candidate", "candidate", "baseline", "baseline", "candidate")
MAX_GAP_S: Final = 120.0
MIN_FREE_MB: Final = 1024  # 1.0 GB
RELEASES: Final = {"baseline": 1, "degraded-2": 2, "reworded": 3}
CHECKS: Final = {"m2-degraded-2": "degraded-2", "m3-reworded": "reworded"}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def conditions() -> dict[str, Any]:
    """Coarse, and without any name of the computer."""
    return {
        "at": _now(),
        "available_mb": round(old.available_mb()),
        "on_mains": old.power_state()["on_mains"],
        "models": [{"name": m["name"], "gpu_share": m["gpu_share"]} for m in old.ollama_ps()],
        "containers": len(old.run(["docker", "ps", "-q"]).split()),
        "seconds_since_input": round(old.seconds_since_input()),
    }


def problems(
    before: dict[str, Any], after: dict[str, Any], gap_s: float, mine: set[str], run: dict[str, Any]
) -> list[str]:
    """Section 7, without a look at any figure of quality or latency."""
    found = []
    if gap_s > MAX_GAP_S:
        found.append(f"{gap_s:.0f} s between two answers")
    if not (before["on_mains"] and after["on_mains"]):
        found.append("on battery")
    loaded = [{m["name"].removesuffix(":latest") for m in one["models"]} for one in (before, after)]
    if (loaded[0] | loaded[1]) - mine:
        found.append("another model was loaded")
    if run["provider"] == "ollama" and not mine <= loaded[1]:
        found.append("a model was unloaded")
    if min(before["available_mb"], after["available_mb"]) < MIN_FREE_MB:
        found.append("less than 1.0 GB of memory free")
    errors = [answer["error"] or "" for arm in run["arms"].values() for answer in arm["answers"]]
    if any("unavailable" in error for error in errors):
        found.append("Ollama gave a connection error")
    if run["state"] != "completed":
        found.append("the run is not complete")
    return found


def _write(path: Path, text: str, mode: str = "x") -> None:
    with path.open(mode, encoding="utf-8", newline="\n") as target:
        target.write(text)
        target.flush()
        os.fsync(target.fileno())


def trial(settings: Settings, side: release.Side, dataset: Dataset) -> tuple[dict[str, Any], float]:
    """Six passes of one release as two sides, as a saved run without the third arm."""
    cases = [*dataset.cases("development"), *dataset.cases("held_out")]
    evaluators = deterministic(settings.eval_max_claims)
    asked = dict.fromkeys(("baseline", "candidate"), "sample-rag@1")
    run = release._new_run(
        settings, settings.sample_project_id, dataset, cases, evaluators, 3, asked
    )
    run["order"] = list(ORDER)
    run["arms"] = {
        name: {"used": used_by(side.release), "in_use": [side.in_use()], "answers": []}
        for name in ("baseline", "candidate")
    }
    gap, last = 0.0, time.time()
    for number, name in enumerate(ORDER):
        side.warm_up(cases[-1])
        repeat = ORDER[: number + 1].count(name)
        for case in cases:
            run["arms"][name]["answers"].append(side.answer(case, repeat, evaluators))
            gap, last = max(gap, time.time() - last), time.time()
    after = side.in_use()
    for arm in run["arms"].values():
        arm["in_use"].append(after)
    run |= {"state": "completed", "finished_at": release._now()}
    return sealed(run), gap


def aa(settings: Settings, found: Release, out: Path, trials: int, mine: set[str]) -> None:
    path = out / "m1-aa-trials.jsonl"
    lines = path.read_text("utf-8").splitlines() if path.exists() else []
    done = [json.loads(line) for line in lines]
    dataset = release._dataset(settings, DATASET)
    side = release.Side(settings, found, load_catalog())
    try:
        if side.problem() is not None:
            raise SystemExit("the registered release is not the one that would run")
        side.prepare()
        for number in range(1, trials + 1):
            mine_so_far = [one for one in done if one["trial"] == number]
            while not any(not one["invalid"] for one in mine_so_far):
                if len(mine_so_far) >= MAX_ATTEMPTS:
                    break
                before = conditions()
                run, gap = trial(settings, side, dataset)
                after = conditions()
                one = {
                    "trial": number,
                    "attempt": len(mine_so_far) + 1,
                    "invalid": problems(before, after, gap, mine, run),
                    "longest_gap_s": round(gap, 1),
                    "before": before,
                    "after": after,
                    "run": run,
                }
                _write(path, json.dumps(one, separators=(",", ":")) + "\n", "a")
                mine_so_far.append(one)
                print(f"{_now()} trial {number}: saved, invalid={one['invalid']}", flush=True)
        if side.problem() is not None:
            raise SystemExit("the model or its runtime changed during the trials")
    finally:
        side.close()


def unexplained(folder: Path) -> float:
    """Seconds of a check that no answer accounts for: more than the longest gap can have been."""
    run = json.loads((folder / "saved-run.json").read_text("utf-8"))
    begun, ended = (datetime.fromisoformat(run[f"{name}_at"]) for name in ("started", "finished"))
    spent = [a["latency_ms"] or 0.0 for arm in run["arms"].values() for a in arm["answers"]]
    return (ended - begun).total_seconds() - sum(spent) / 1000


def _command(env: dict[str, str], folder: Path, *more: str, policy: Path) -> int:
    given = ("--dataset", str(DATASET), "--policy", str(policy))
    program = [COMMAND, "release", "check", *given, *more]
    return subprocess.run(program, cwd=folder, env=env, check=False, timeout=7200).returncode


def check(env: dict[str, str], out: Path, name: str, policy: Path, mine: set[str]) -> None:
    """M2 or M3: the real command, once; a second time only after an invalid run."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        kept = out / (name if attempt == 1 else f"{name}-attempt-{attempt}")
        if not kept.exists():
            with tempfile.TemporaryDirectory(prefix="dw-measure-") as one:
                before = conditions()
                both = ("--baseline", "sample-rag@1", "--candidate")
                wanted = f"sample-rag@{RELEASES[CHECKS[name]]}"
                code = _command(env, Path(one), *both, wanted, policy=policy)
                after = conditions()
                made = Path(one) / "release-check"
                if not made.is_dir():
                    raise SystemExit(f"{name}: exit code {code} and no output")
                shutil.copytree(made, kept)
            run = json.loads((kept / "saved-run.json").read_text("utf-8"))
            told = {
                "exit_code": code,
                "unexplained_s": round(unexplained(kept), 1),
                "invalid": problems(before, after, unexplained(kept), mine, run),
                "before": before,
                "after": after,
            }
            _write(kept / "conditions.json", json.dumps(told, indent=1) + "\n")
            print(f"{_now()} {name}: exit code {code}, invalid={told['invalid']}", flush=True)
        if not json.loads((kept / "conditions.json").read_text("utf-8"))["invalid"]:
            return


def again(env: dict[str, str], out: Path, policy: Path) -> None:
    """M4: two more processes, with another order of every hash."""
    path = out / "m4-repeated-decisions.json"
    if path.exists():
        return
    found: dict[str, Any] = {}
    for folder in sorted(one for one in out.iterdir() if (one / "saved-run.json").exists()):
        first = {n: (folder / n).read_bytes() for n in ("decision.json", "decision.md")}
        told: dict[str, Any] = {n: hashlib.sha256(data).hexdigest() for n, data in first.items()}
        told["repeats"] = []
        for seed in ("1", "2"):
            with tempfile.TemporaryDirectory(prefix="dw-measure-") as one:
                saved = ("--saved-run", str(folder / "saved-run.json"))
                code = _command(env | {"PYTHONHASHSEED": seed}, Path(one), *saved, policy=policy)
                made = Path(one) / "release-check"
                told["repeats"].append(
                    {"pythonhashseed": seed, "exit_code": code}
                    | {n: hashlib.sha256((made / n).read_bytes()).hexdigest() for n in first}
                )
        found[folder.name] = told
    _write(path, json.dumps(found, indent=1) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Live measurements of Phase 6, version 2")
    parser.add_argument("--dry-run", action="store_true", help="two trials with the stub")
    dry = parser.parse_args().dry_run
    out = Path(tempfile.mkdtemp(prefix="dw-dry-")) if dry else OUT
    out.mkdir(parents=True, exist_ok=True)
    policy = POLICIES / ("stub-2.json" if dry else "sample-rag-2.json")
    load_policy(policy)
    dirty = old.run(["git", "status", "--porcelain", "--untracked-files=no"]).strip()
    if dirty and not dry:
        raise SystemExit("commit first: the measurement names the commit it ran on")
    provider = "stub" if dry else "ollama"
    stack = Stack()
    stack.services = ("postgres", "migrate")
    with stack:
        for name in [name for name in os.environ if name.startswith(("DRIFTWATCH_", "DW_"))]:
            del os.environ[name]
        os.environ.update(stack.settings_env() | {"DRIFTWATCH_MODEL_PROVIDER": provider})
        env = dict(os.environ)
        settings = load_settings(env_file=None)
        mine = {settings.chat_model, settings.embedding_model}
        start: dict[str, Any] = {
            "commit": old.run(["git", "rev-parse", "HEAD"]).strip(),
            "machine": "home",
            "evidence_kind": "stub" if dry else "live-model",
            "policy": policy.name,
            "conditions": conditions(),
        }
        _write(out / "sessions.jsonl", json.dumps(start) + "\n", "a")
        if not (start["conditions"]["on_mains"] or dry):
            raise SystemExit("not on mains power")
        for prompt in RELEASES:
            script = [sys.executable, str(ROOT / "scripts" / "register_release.py")]
            script += ["--prompt", str(PROMPTS / f"{prompt}.json")]
            subprocess.run(script, env=env, cwd=out, check=True, timeout=600)
        engine = make_engine(settings)
        registry = Registry(engine)
        found = releases.find(registry, settings.sample_project_id, "sample-rag", 1)
        engine.dispose()
        if found is None:
            raise SystemExit("the baseline is not registered")
        aa(settings, found, out, 2 if dry else TRIALS, mine)
        for name in CHECKS:
            check(env, out, name, policy, mine)
        again(env, out, policy)
        # The digest of the registry as it is now, read as the application (P6-D30).
        listing = [sys.executable, str(ROOT / "scripts" / "check_registry.py"), "--write"]
        subprocess.run(
            [*listing, str(out / "registry.json")], env=env, cwd=out, check=True, timeout=600
        )
        if not dry:
            for model in old.ollama_ps():  # Only the two that this script loaded.
                name = model["name"].removesuffix(":latest")
                path, field = (
                    ("embed", "input")
                    if name == settings.embedding_model
                    else ("generate", "prompt")
                )
                if name in mine:
                    old.http_json(
                        f"{old.OLLAMA}/api/{path}", {"model": name, field: "", "keep_alive": 0}
                    )
    print(f"written to {out if dry else out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
