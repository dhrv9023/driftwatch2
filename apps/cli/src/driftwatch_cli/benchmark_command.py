"""The command line of ``driftwatch benchmark`` and its exit codes (gate P7-12, P7-D17).

0 report written, whatever it says of a detector; 20 scenario or configuration refused; 21 runs
missing or invalid; 22 held-out split refused; 23 place of the output refused. 1 unexpected error,
2 wrong usage and 3 PostgreSQL not ready mean the same as in the other commands. Codes and options
are here and not in ``main``: tests of Phases 5 and 6 fix the lists of that module.
"""

import argparse
import sys
from enum import IntEnum
from pathlib import Path
from typing import Any

from driftwatch_benchmark.ledger import HeldOutRefused
from driftwatch_core.log_config import configure_logging
from driftwatch_core.settings import ConfigurationError, load_settings
from driftwatch_evaluations.files import Refused
from sqlalchemy.exc import SQLAlchemyError

from driftwatch_cli import benchmark
from driftwatch_cli.benchmark_store import SetupFailed


class BenchmarkExit(IntEnum):
    WRITTEN = 0
    NOT_READY = 3
    SCENARIO_REFUSED = 20
    RUNS_MISSING = 21
    HELD_OUT_REFUSED = 22
    OUTPUT_REFUSED = 23


def add_to(commands: Any) -> None:
    parent = commands.add_parser("benchmark", help="detector benchmark", allow_abbrev=False)
    actions = parent.add_subparsers(dest="action", required=True)
    one = actions.add_parser("run", help="inject known faults and measure", allow_abbrev=False)
    one.add_argument(
        "--set", type=Path, required=True, help="a set, such as benchmarks/fixture-1.json"
    )
    one.add_argument(
        "--split",
        choices=("calibration", "held_out"),
        default="calibration",
        help="default: %(default)s; held_out can be used once",
    )
    one.add_argument("--output", type=Path, required=True, help="a new or empty folder")
    one.add_argument("--jobs", type=_jobs, default=1, help=f"1 to {benchmark.MAX_JOBS}")
    one.add_argument("--reason", default=None, help="why the held-out split is used once more")
    again = actions.add_parser("report", help="the exports of a stored result", allow_abbrev=False)
    again.add_argument("--result", type=Path, required=True, help="a results.json")
    again.add_argument("--output", type=Path, required=True, help="a new or empty folder")


def _jobs(text: str) -> int:
    if text not in map(str, range(1, benchmark.MAX_JOBS + 1)):
        raise argparse.ArgumentTypeError(f"must be a whole number from 1 to {benchmark.MAX_JOBS}")
    return int(text)


def run(given: argparse.Namespace) -> int:
    """A poor detector is a result and ends with 0; only a gap in the runs does not."""
    try:
        if given.action == "report":
            done = benchmark.again(given.result, given.output)
        else:
            settings = load_settings()
            configure_logging(settings, sys.stderr)
            done = benchmark.run(
                settings,
                benchmark.Options(given.set, given.split, given.output, given.jobs, given.reason),
            )
    except HeldOutRefused as error:
        return _refused(error, BenchmarkExit.HELD_OUT_REFUSED)
    except benchmark.OutputRefused as error:
        return _refused(error, BenchmarkExit.OUTPUT_REFUSED)
    except (ConfigurationError, Refused) as error:
        return _refused(error, BenchmarkExit.SCENARIO_REFUSED)
    except (SQLAlchemyError, SetupFailed) as error:  # The name only: a message can hold a host.
        sys.stderr.write(f"not ready: PostgreSQL ({type(error).__name__})\n")
        return BenchmarkExit.NOT_READY
    header = done.result.header
    lines = [
        f"run {header.run_id}  {header.set_id} {header.set_version}  {header.split}",
        f"evidence kind: {done.analysis['kind_meaning']}",
        *(
            f"{one['scenario']} {one['detector']}: {one['detected_runs']} of "
            f"{one['evaluable_runs']} runs detected, {one['verdict']}"
            for one in done.analysis["verdicts"]
        ),
        f"written to {given.output.name}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")
    if not done.complete:
        sys.stderr.write(f"incomplete: {len(done.result.missing())} runs are missing or invalid\n")
        return BenchmarkExit.RUNS_MISSING
    return BenchmarkExit.WRITTEN


def _refused(error: Exception, code: BenchmarkExit) -> int:
    sys.stderr.write(f"refused: {error}\n")
    return code
