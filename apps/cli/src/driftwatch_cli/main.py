"""``driftwatch health`` and ``driftwatch eval run`` (gate P5-12, ADR-0021 D17).

The exit codes are fixed: 0 good, 1 unexpected error, 2 wrong usage, 3 a needed service is not
ready, 4 the dataset or a setting is refused, 5 the run finished with incomplete cases,
6 degraded. Results go to the standard output, everything else to the standard error.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from enum import IntEnum
from pathlib import Path
from typing import Any, Final

import httpx
from driftwatch_core.log_config import configure_logging
from driftwatch_core.settings import ConfigurationError, load_settings
from driftwatch_evaluations.files import Refused
from driftwatch_evaluations.runner import MAX_REPEATS
from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_providers import ProviderError

from driftwatch_cli import evaluation

DEFAULT_API: Final = "http://127.0.0.1:8000"


class Exit(IntEnum):
    GOOD = 0
    UNEXPECTED = 1
    USAGE = 2  # argparse uses the same number.
    NOT_READY = 3
    REFUSED = 4
    INCOMPLETE = 5
    DEGRADED = 6


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="driftwatch", allow_abbrev=False, description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    commands = parser.add_subparsers(dest="command", required=True)

    health = commands.add_parser(
        "health", help="is the API ready, and what it depends on", allow_abbrev=False
    )
    health.add_argument("--api-url", default=DEFAULT_API, help=f"default: {DEFAULT_API}")
    health.add_argument("--json", action="store_true", help="the answer as one JSON object")

    evaluate = commands.add_parser("eval", help="offline evaluation", allow_abbrev=False)
    actions = evaluate.add_subparsers(dest="action", required=True)
    run_one = actions.add_parser(
        "run", help="run a dataset through the evaluators", allow_abbrev=False
    )
    run_one.add_argument("--dataset", type=Path, required=True, help="folder with dataset.json")
    run_one.add_argument(
        "--split",
        choices=("development", "held_out"),
        default="development",
        help="default: %(default)s",
    )
    run_one.add_argument("--repeats", type=_repeats, default=1, help=f"1 to {MAX_REPEATS}")
    run_one.add_argument("--project", default=None, help="default: DRIFTWATCH_SAMPLE_PROJECT_ID")
    run_one.add_argument("--output", type=Path, default=Path("evaluation-run.json"))
    run_one.add_argument("--store", action="store_true", help="also keep the run in PostgreSQL")
    return parser


def _repeats(text: str) -> int:
    if not (text.isascii() and text.isdigit() and 1 <= int(text[:9]) <= MAX_REPEATS):
        raise argparse.ArgumentTypeError(f"must be a whole number from 1 to {MAX_REPEATS}")
    return int(text)


def main(arguments: Sequence[str] | None = None) -> int:
    given = _parser().parse_args(arguments)
    try:
        if given.command == "health":
            return _health(given.api_url, as_json=given.json)
        return _eval_run(given)
    except (ConfigurationError, Refused) as error:
        _say(f"refused: {error}")
        return Exit.REFUSED
    except ProviderError as error:
        _say(f"not ready: {error}")
        return Exit.NOT_READY
    except WriteFailed as error:
        _say(f"not ready: PostgreSQL ({error})")
        return Exit.NOT_READY


def _health(url: str, *, as_json: bool) -> int:
    """What the readiness endpoint says. A strange answer is not good news."""
    state, parts = "unreachable", dict[str, str]()
    try:
        with httpx.Client(timeout=5, trust_env=False, follow_redirects=False) as http:
            reply = http.get(f"{url.rstrip('/')}/readyz")
        value = reply.json()
    except httpx.HTTPError, httpx.InvalidURL, ValueError:
        value = None
    if isinstance(value, dict) and value.get("state") in ("ready", "degraded", "not_ready"):
        state = str(value["state"])
        for name in ("redis", "postgres"):
            parts[name] = "up" if value.get(name) == "up" else "unavailable"
    elif value is not None:
        state = "unknown_answer"
    if as_json:
        _print(json.dumps({"status": state, "dependencies": parts}, sort_keys=True))
    else:
        _print(f"api: {state}")
        for name, found_state in parts.items():
            _print(f"{name}: {found_state}")
    return {"ready": Exit.GOOD, "degraded": Exit.DEGRADED}.get(state, Exit.NOT_READY)


def _eval_run(given: argparse.Namespace) -> int:
    settings = load_settings()
    configure_logging(settings, sys.stderr)  # Redacted, and apart from the results.
    run = evaluation.run(
        settings,
        folder=given.dataset,
        split=given.split,
        repeats=given.repeats,
        project=given.project,
        output=given.output,
        store=given.store,
    )
    record: dict[str, Any] = run.as_dict()
    _print(f"run {run.run_id}  {run.kind}  {run.dataset['id']} {run.dataset['version']}")
    _print(f"dataset {run.dataset['sha256']}")
    for line in record["summary"]:
        score = "no case applies" if line["score"] is None else f"{line['score']:.3f}"
        without = line["incomplete"] + line["extraction_failed"] + line["missing"]
        flag = "  ADVISORY" if line["advisory"] else ""
        _print(
            f"{line['name']} v{line['version']}: {score}  "
            f"({line['numerator']} of {line['denominator']}; {line['applicable']} cases apply, "
            f"{without} without a result){flag}"
        )
    _print(f"written to {given.output.name}")
    return Exit.INCOMPLETE if run.incomplete else Exit.GOOD


def _print(text: str) -> None:
    sys.stdout.write(text + "\n")


def _say(text: str) -> None:
    sys.stderr.write(text + "\n")


def run() -> None:
    try:
        sys.exit(int(main()))
    except KeyboardInterrupt, SystemExit:
        raise
    except Exception as error:  # The name only: a message can hold a path or a text.
        _say(f"unexpected error: {type(error).__name__}")
        sys.exit(int(Exit.UNEXPECTED))
