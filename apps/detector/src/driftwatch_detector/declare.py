"""Declares the baseline of a project: a period in which it worked as it should (A6-D5).

    uv run --locked poe detector-baseline --project my-project \\
        --from 2026-12-28T10:00:00Z --to 2026-12-28T11:00:00Z

Whoever runs it says that the period was normal; the command cannot check that. The newest
declaration counts. Exit status: 0 stored, 2 refused, 3 the database cannot be used.
"""

import argparse
import re
import sys
from datetime import UTC, datetime, timedelta
from typing import Final

from driftwatch_core.settings import ConfigurationError, load_settings, require_secrets
from driftwatch_detection.config import load_current
from driftwatch_ingest.classify import Kind, classify
from driftwatch_ingest.detection_store import (
    BaselineRefused,
    DetectionStore,
    make_detector_engine,
)

_PROJECT: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_TIME: Final = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,6})?(Z|\+00:00)\Z", re.ASCII)


def project_id(value: str) -> str:
    if not _PROJECT.match(value):
        raise argparse.ArgumentTypeError("not a project id")
    return value


def moment(value: str) -> datetime:
    if not _TIME.match(value):
        raise argparse.ArgumentTypeError("not a UTC time such as 2026-12-28T10:00:00Z")
    try:
        return datetime.fromisoformat(value).astimezone(UTC)
    except ValueError:
        raise argparse.ArgumentTypeError("not a possible time") from None


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Declare the baseline of a project")
    parser.add_argument("--project", type=project_id, required=True)
    parser.add_argument("--from", dest="start", type=moment, required=True)
    parser.add_argument("--to", dest="end", type=moment, required=True)
    chosen = parser.parse_args(arguments)
    rules = [config.baseline for config in load_current()]
    try:
        settings = load_settings()
        require_secrets(settings, "database_password")
    except ConfigurationError as error:
        print(error, file=sys.stderr)  # noqa: T201 - a command talks to a person
        return 2
    engine = make_detector_engine(settings)
    try:
        declared = DetectionStore(engine).declare_baseline(
            chosen.project,
            chosen.start,
            chosen.end,
            least=timedelta(seconds=max(rule.min_length_s for rule in rules)),
            most=timedelta(seconds=min(rule.max_length_s for rule in rules)),
        )
    except BaselineRefused as error:
        print(f"refused: {error}", file=sys.stderr)  # noqa: T201 - a command talks to a person
        return 2
    except Exception as error:
        if classify(error) is not Kind.OUTAGE:
            raise
        print("the database cannot be used", file=sys.stderr)  # noqa: T201 - the same
        return 3
    finally:
        engine.dispose()
    print(f"baseline {declared.baseline_id} stored")  # noqa: T201 - a command talks to a person
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
