"""Do the registry and the decisions still say what was written? uv run --locked poe check-registry

Computes the hash of every registered version and stored run again, checks the chain of the
decisions and the releases that they name, and prints the digest of the registry (P6-D30).

    --write FILE    keeps the listing, to be committed
    --expect FILE   also compares with a listing that was kept before: the only way to notice a
                    version that the owner of the database wrote anew together with its hash

Exit codes: 0 all as written, 1 something is wrong, 2 a file cannot be used, 3 no PostgreSQL.
It connects as the application and changes nothing.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from driftwatch_core.settings import load_settings
from driftwatch_evaluations.files import Refused, guard_output, parse_json, read_text, write_text
from driftwatch_ingest import integrity
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.evaluations import WriteFailed
from driftwatch_ingest.registry import transaction


def kept_listing(path: Path) -> dict[str, Any]:
    """The listing of a file. Its digest must fit it."""
    value = parse_json(read_text(path), path.name)
    if (
        not isinstance(value, dict)
        or set(value) != {"format", "versions", "runs", "chains", "digest"}
        or value["format"] != integrity.FORMAT
        or integrity.digest(value) != value["digest"]
    ):
        raise Refused(f"{path.name}: is no listing of a registry, or was changed")
    return value


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--write", type=Path, metavar="FILE")
    parser.add_argument("--expect", type=Path, metavar="FILE")
    given = parser.parse_args(arguments)
    try:
        if given.write is not None:
            guard_output(given.write, (integrity.FORMAT,))
        kept = None if given.expect is None else kept_listing(given.expect)
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    engine = make_engine(load_settings())
    try:
        with transaction(engine) as connection:
            listing, wrong = integrity.check(connection)
            if kept is not None:
                wrong += integrity.compare(connection, listing, kept)
    except WriteFailed as error:
        print(f"not ready: PostgreSQL ({error})", file=sys.stderr)
        return 3
    finally:
        engine.dispose()
    print(f"{len(listing['versions'])} registered versions, {len(listing['runs'])} stored runs")
    print(f"{sum(chain[1] for chain in listing['chains'])} decisions")
    print(f"registry digest {listing['digest']}")
    for line in wrong:
        print(f"WRONG {line}")
    print(f"{len(wrong)} mistakes")
    if given.write is not None:
        try:
            write_text(given.write, json.dumps(listing, indent=1, ensure_ascii=False) + "\n")
        except (OSError, ValueError) as error:
            print(f"refused: --write: cannot be written ({type(error).__name__})", file=sys.stderr)
            return 2
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
