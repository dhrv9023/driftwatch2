"""``driftwatch health``, ``eval run`` and ``release check`` (ADR-0021 D17, ADR-0022 D18).

The exit codes are fixed: 0 good, 1 unexpected error, 2 wrong usage, 3 a needed service is not
ready, 4 the dataset or a setting is refused, 5 the run finished with incomplete cases,
6 degraded. ``release check`` has 0 pass, 10 policy regression, 11 invalid or incomplete and
12 inconclusive; 1 to 4 mean the same as above. ``benchmark`` has its own codes from 20 on, in
``benchmark_command``. Results go to the standard output, everything else to the standard error.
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
from driftwatch_evaluations.release import policy as release_policy
from driftwatch_evaluations.release.decision import Decision
from driftwatch_evaluations.release.report import KINDS, origin_text
from driftwatch_evaluations.release.saved import BadRun
from driftwatch_evaluations.runner import MAX_REPEATS
from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_providers import ProviderError

from driftwatch_cli import benchmark_command, evaluation, release

DEFAULT_POLICY: Final = Path("release/policies/sample-rag-2.json")  # Owner decision O3.

DEFAULT_API: Final = "http://127.0.0.1:8000"


class Exit(IntEnum):
    GOOD = 0
    UNEXPECTED = 1
    USAGE = 2  # argparse uses the same number.
    NOT_READY = 3
    REFUSED = 4
    INCOMPLETE = 5
    DEGRADED = 6
    REGRESSION = 10
    INVALID = 11
    INCONCLUSIVE = 12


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

    gate = commands.add_parser("release", help="the release gate", allow_abbrev=False)
    checks = gate.add_subparsers(dest="action", required=True)
    check = checks.add_parser(
        "check", help="compare two registered releases under a policy", allow_abbrev=False
    )
    check.add_argument("--baseline", help="a registered release, as name@version")
    check.add_argument("--candidate", help="a registered release, as name@version")
    check.add_argument("--saved-run", type=Path, help="decide on this run instead of a new one")
    check.add_argument("--store", action="store_true", help="with --saved-run: keep the decision")
    check.add_argument("--dataset", type=Path, required=True, help="folder with dataset.json")
    check.add_argument(
        "--policy", type=Path, default=DEFAULT_POLICY, help="default: %(default)s (the newest)"
    )
    check.add_argument(
        "--repeats",
        type=_release_repeats,
        default=None,
        help=f"1 to {release_policy.MAX_REPEATS}; default: the minimum of the policy",
    )
    check.add_argument("--project", default=None, help="default: DRIFTWATCH_SAMPLE_PROJECT_ID")
    check.add_argument("--output", type=Path, default=Path("release-check"), help="a folder")
    benchmark_command.add_to(commands)
    return parser


def _whole(text: str, largest: int) -> int:
    if not (text.isascii() and text.isdigit() and 1 <= int(text[:9]) <= largest):
        raise argparse.ArgumentTypeError(f"must be a whole number from 1 to {largest}")
    return int(text)


def _repeats(text: str) -> int:
    return _whole(text, MAX_REPEATS)


def _release_repeats(text: str) -> int:
    return _whole(text, release_policy.MAX_REPEATS)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = _parser()
    given = parser.parse_args(arguments)
    if given.command == "release":
        _check_usage(parser, given)
    if given.command == "benchmark":
        return benchmark_command.run(given)
    try:
        if given.command == "health":
            return _health(given.api_url, as_json=given.json)
        if given.command == "release":
            return _release_check(given)
        return _eval_run(given)
    except BadRun as error:
        _say(f"invalid: no decision, the saved run cannot be read: {error}")
        return Exit.INVALID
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


def _check_usage(parser: argparse.ArgumentParser, given: argparse.Namespace) -> None:
    new = (given.baseline, given.candidate, given.repeats, given.project)
    if given.saved_run is None:
        if given.baseline is None or given.candidate is None:
            parser.error("--baseline and --candidate are needed, or --saved-run")
        if given.store:
            parser.error("--store belongs to --saved-run; a new run is always stored")
    elif any(value is not None for value in new):
        parser.error("--saved-run has its releases, repeats and project already")


def _release_check(given: argparse.Namespace) -> int:
    settings = load_settings()
    configure_logging(settings, sys.stderr)
    options = release.Options(
        dataset=given.dataset,
        policy=given.policy,
        output=given.output,
        project=given.project,
        repeats=given.repeats,
    )
    if given.saved_run is None:
        made = release.check(settings, options, given.baseline, given.candidate)
    else:
        made = release.again(settings, options, given.saved_run, store=given.store)
    _show(made)
    _print(f"written to {given.output.name}")
    return Exit(made.exit_code)


def _show(made: Decision) -> None:
    artifact = made.artifact
    _print(f"decision {artifact['decision_id']}: {made.outcome} (exit code {made.exit_code})")
    _print(f"evidence kind: {KINDS[artifact['evidence_kind']]}")
    _print(f"saved run: {origin_text(artifact['verified'])}")
    data, policy = artifact["dataset"], artifact["policy"]
    _print(
        f"{data['cases']} cases ({data['unreviewed_draft_cases']} unreviewed drafts), "
        f"{artifact['run']['repeats']} repeats, policy {policy['policy_id']} {policy['version']}, "
        f"A/A {artifact['aa']['status']}"
    )
    for reason in artifact["reasons"]:
        _print(f"reason: {reason['code']}" + (f" at {reason['where']}" if reason["where"] else ""))
    for rule in artifact["rules"]:
        interval = rule["interval"]
        shown = f"{interval[0]:.4g} to {interval[1]:.4g}" if interval else "no figures"
        value = "" if rule["value"] is None else f"{rule['value']:.4g} in "
        _print(f"{rule['rule']}: {rule['verdict']}  {value}{shown}, limit {rule['threshold']}")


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
