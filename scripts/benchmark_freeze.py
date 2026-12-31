"""Freezes what the held-out split will be run with (docs/phase-7/PREREGISTRATION.md section 7).

    uv run --locked python scripts/benchmark_freeze.py            # benchmarks/freeze.json
    uv run --locked python scripts/benchmark_freeze.py --live     # benchmarks/freeze-live.json

Run it once, after the calibration, and commit the file before the held-out run. It holds the
hashes of the pre-registration, the runner and the scoring, the detector configurations, the
splits and every scenario. It never replaces a file.
"""

import argparse
import importlib
import os
import sys
from pathlib import Path
from typing import Final

from driftwatch_benchmark.ledger import freeze_name
from driftwatch_benchmark.report import json_text
from driftwatch_benchmark.schema import Scenario, load_set
from driftwatch_cli import benchmark
from driftwatch_evaluations.files import Refused, write_text

ROOT: Final = Path(__file__).resolve().parents[1]
SETS: Final = {"live-model": ("live-1.json",), "other": ("fixture-1.json", "synthetic-1.json")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--live", action="store_true", help="for the live runs")
    kind = "live-model" if parser.parse_args().live else "other"
    folder = ROOT / benchmark.FOLDER
    target = folder / freeze_name(kind)
    try:
        if target.exists():
            raise Refused(f"{target.name}: exists already; a freeze is never replaced")
        scenarios: list[Scenario] = []
        for name in SETS[kind]:
            scenarios += load_set(folder / name)[1]
        content = benchmark.freeze_now(ROOT, scenarios)
        if kind == "live-model":
            if os.name != "nt":
                raise Refused("a live freeze is made on the laptop that runs the benchmark")
            # By name: the type check for Linux does not look into that module.
            live = importlib.import_module("benchmark_live")
            content["engine_sha256"] = live.engine_hash()
        write_text(target, json_text(content))
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 22
    print(f"written: {target.name}, {len(scenarios)} scenarios. Commit it before the run.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
