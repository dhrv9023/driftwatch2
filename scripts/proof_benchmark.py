"""The Phase 7 proof: the benchmark end to end, with the real command (gates P7-1 to P7-12).

    uv run --locked poe proof-benchmark                    # shows the checks
    uv run --locked poe proof-benchmark --output FILE      # and writes them to a new file

Evidence kind fixture: recorded numbers, no model. A small copy of the scenario folder is used, so
the held-out split of this repository is not touched. It looks for canaries, made at run time, in
everything that the benchmark leaves behind. About three minutes, on a throwaway PostgreSQL.
"""

import argparse
import getpass
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Final

ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

from driftwatch_benchmark.report import FILES, json_text  # noqa: E402
from driftwatch_benchmark.schema import Scenario  # noqa: E402
from driftwatch_cli import benchmark  # noqa: E402
from driftwatch_evaluations.files import Refused, guard_output, write_text  # noqa: E402
from stack import Stack  # noqa: E402

COMMAND: Final = str(Path(sys.executable).with_name("driftwatch"))
CHOSEN: Final = {"latency-increase": (50.0, 1400.0), "groundedness-regression": (0.1, 0.75),
                 "no-fault": ()}  # fmt: skip
OPEN: Final = "SELECT count(*) FROM pg_database WHERE datname LIKE 'dwbench%'"
ROLES: Final = "SELECT count(*) FROM pg_roles WHERE rolname LIKE 'dwbench%'"
ADDED: Final = (
    "INSERT INTO request_observations (event_id, project_id, event_type, occurred_at, received_at,"
    " ingested_at, request_id, environment, operation, status, content) VALUES"
    " (gen_random_uuid(), 'sample-rag', 'request', now(), now(), now(), 'req-canary',"
    " 'development', 'rag.ask', 'success', '{{\"input_text\": \"{canary}\"}}'::jsonb)"
)
ROWS: Final = "SELECT md5(string_agg(t::text, ',' ORDER BY t::text)) FROM request_observations t"


class Proof:
    def __init__(self, stack: Stack, place: Path) -> None:
        self.stack, self.place = stack, place
        self.checks: dict[str, bool] = {}
        self.hits: dict[str, int] = {}
        self.said: list[str] = []
        self.canary = f"canary{secrets.token_hex(12)}"

    def small_repository(self) -> None:
        folder = self.place / "benchmarks"
        folder.mkdir(parents=True)
        shutil.copy(ROOT / "benchmarks" / "splits.json", folder)
        for path in (benchmark.PRE_REGISTRATION, Path("alembic.ini")):
            (self.place / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / path, self.place / path)
        shutil.copytree(ROOT / "migrations", self.place / "migrations")
        members = []
        for name, levels in CHOSEN.items():
            value = json.loads((ROOT / f"benchmarks/scenarios/{name}-1.json").read_text("utf-8"))
            value["repeats"] = {"calibration": 1, "held_out": 1}
            if levels:
                value["fault"]["levels"] = [
                    one for one in value["fault"]["levels"] if one["level"] in levels
                ]
            for source in value["injection"]["sources"]:
                (self.place / source["file"]).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / source["file"], self.place / source["file"])
            (folder / f"{name}.json").write_text(json.dumps(value), "utf-8")
            sha256 = Scenario.model_validate(value).sha256
            members.append({"file": f"{name}.json", "sha256": sha256})
        chosen = {
            "format": "driftwatch-scenario-set/1",
            "set_id": "proof",
            "set_version": "1",
            "kind": "fixture",
            "controls": True,
            "scenarios": members,
        }
        (folder / "set.json").write_text(json.dumps(chosen), "utf-8")

    def command(self, *arguments: str, capture: str = "[]", **more: str) -> int:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
        env |= self.stack.owner_env() | {"DRIFTWATCH_CAPTURE_ALLOWLIST": capture} | more
        done = subprocess.run(
            [COMMAND, "benchmark", *arguments],
            cwd=self.place, env=env, capture_output=True, text=True, timeout=900, check=False,
        )  # fmt: skip
        self.said += [done.stdout, done.stderr]
        return done.returncode

    def run(self, output: str, *more: str, **options: str) -> int:
        where = ("--set", "benchmarks/set.json", "--output", output)
        return self.command("run", *where, *more, **options)

    def report(self, output: str) -> dict[str, Any]:
        found: dict[str, Any] = json.loads((self.place / output / "report.json").read_text("utf-8"))
        return found

    def measure(self) -> None:
        self.stack.psql("INSERT INTO projects (project_id) VALUES ('sample-rag')")
        self.stack.psql(ADDED.format(canary=self.canary))
        before = self.stack.psql(ROWS)
        code = self.run("one", "--jobs", "2")
        self.checks["a set runs and ends with 0"] = code == 0
        rows = {(r["scenario"], r["level"], r["detector"]): r for r in self.report("one")["rows"]}
        slow = rows["latency-increase@1", "1400", "latency"]["runs"]
        times = slow["time_to_detect_s"]["values"]
        self.checks["a strong fault is found"] = slow["detected"] == 1
        self.checks["time-to-detect is that of windows"] = all(60 <= t <= 690 for t in times)
        weak = rows["latency-increase@1", "50", "latency"]["runs"]
        self.checks["a miss is reported as a miss"] = weak["missed"] == 1
        quiet = rows["no-fault@1", "none", "latency"]["windows"]
        self.checks["a run without a fault counts false alarms"] = (
            quiet["true_positive"] + quiet["false_negative"] == 0
            and quiet["false_positive"] + quiet["true_negative"] == 16
        )
        always = rows["no-fault@1", "none", "control-always"]["windows"]
        self.checks["a control that always fires is all false alarms"] = (
            always["false_positive"] == 16
        )
        self.checks["the user's rows are unchanged"] = self.stack.psql(ROWS) == before
        with_capture = self.run("two", capture='["sample-rag"]')
        runs = [
            json.loads((self.place / name / "results.json").read_text("utf-8"))["runs"]
            for name in ("one", "two")
        ]
        self.checks["another process gives the same runs, with capture on or off"] = (
            with_capture == 0 and runs[0] == runs[1]
        )

    def exports(self) -> None:
        for seed in ("1", "2"):
            result = str(Path("one") / "results.json")
            self.command(
                "report", "--result", result, "--output", f"again-{seed}", PYTHONHASHSEED=seed
            )
        self.checks["the exports can be made again, byte for byte"] = all(
            (self.place / f"again-{seed}" / name).read_bytes()
            == (self.place / "one" / name).read_bytes()
            for seed in ("1", "2")
            for name in FILES
        )
        edited = self.place / "edited.json"
        text = (self.place / "one" / "results.json").read_text("utf-8")
        edited.write_text(text.replace('"detected"', '"ok"', 1), "utf-8")
        code = self.command("report", "--result", "edited.json", "--output", "never")
        self.checks["a result edited by hand is refused (20)"] = code == 20
        self.checks["a folder with files is refused (23)"] = self.run("one") == 23

    def held_out(self) -> None:
        self.checks["held-out without a freeze is refused (22)"] = (
            self.run("early", "--split", "held_out") == 22
        )
        from driftwatch_benchmark.schema import load_set

        _, scenarios = load_set(self.place / "benchmarks" / "set.json")
        freeze = json_text(benchmark.freeze_now(self.place, scenarios))
        (self.place / "benchmarks" / "freeze.json").write_text(freeze, "utf-8")
        first = self.run("held-out", "--split", "held_out", "--jobs", "2")
        second = self.run("again", "--split", "held_out")
        self.checks["held-out runs once (0), then is refused (22)"] = (first, second) == (0, 22)
        lines = (self.place / "benchmarks" / "held-out-ledger.jsonl").read_text("utf-8")
        kinds = [json.loads(line)["kind"] for line in lines.splitlines()]
        self.checks["the ledger has every use and every refusal"] = (
            kinds == ["held_out"] * 3 + ["refused"] * 3
        )

    def nothing_left(self) -> None:
        self.checks["no throwaway database and no role is left"] = (
            self.stack.psql(OPEN) == "0" == self.stack.psql(ROLES)
        )
        wanted = {
            "a text of the user's database": self.canary,
            "a password": self.stack.database_password,
            "the owner's password": self.stack.owner_password,
            "the marked text of an answer": "Fixture valve",
            "the marked text without support": "Fixture elephants",
            "the folder": str(self.place),
            "the folder, as JSON writes it": json.dumps(str(self.place))[1:-1],
            "the name of the computer": socket.gethostname(),
        }
        # A name of a few letters would be found in any hash.
        if len(getpass.getuser()) >= 5:
            wanted["the name of the user"] = getpass.getuser()
        files = [
            p for p in self.place.rglob("*")
            if p.is_file() and "migrations" not in p.parts and "docs" not in p.parts
        ]  # fmt: skip
        channels = {
            "files that the benchmark wrote": "\n".join(p.read_text("utf-8") for p in files),
            "output and errors of the command": "\n".join(self.said),
        }
        self.hits = {
            f"{channel}: {name}": text.lower().count(value.lower())
            for channel, text in channels.items()
            for name, value in wanted.items()
        }
        self.checks["no channel holds a text, a secret or a name"] = not any(self.hits.values())
        self.checks["the search does look at the files"] = (
            "latency-increase" in channels["files that the benchmark wrote"]
            and "written to one" in channels["output and errors of the command"]
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--output", default=None, help="a file that does not exist yet")
    given = parser.parse_args().output
    try:
        if given is not None:
            guard_output(Path(given), ())
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 23
    began = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="dw-proof-") as one:
        proof = Proof(Stack(services=("postgres",)), Path(one).resolve() / "repository")
        proof.small_repository()
        with proof.stack:
            # Run, not started: "up --wait" does not wait for the end of a one-off service.
            proof.stack.compose("run", "--rm", "--no-deps", "-T", "migrate")
            for step in (proof.measure, proof.exports, proof.held_out, proof.nothing_left):
                print(f"  {step.__name__.replace('_', ' ')}", flush=True)
                step()
    passed = all(proof.checks.values())
    for name, good in proof.checks.items():
        print(f"{'PASS' if good else 'FAIL'}  {name}")
    record = {
        "header": "evidence kind: fixture; no model",
        "commit": benchmark.commit(ROOT),
        "checks": proof.checks,
        "hits": proof.hits,
        "passed": passed,
        "seconds": round(time.monotonic() - began),
    }
    if given is not None:
        write_text(Path(given), json.dumps(record, indent=1) + "\n")
    print(f"fixture: {'PASSED' if passed else 'FAILED'} in {record['seconds']} s")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
