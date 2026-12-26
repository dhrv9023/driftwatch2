"""Print the reconciliation counts (ADR-0018 D16): uv run poe reconcile

Reads Redis and PostgreSQL with the DRIFTWATCH_ settings; changes nothing. Exit status 0 when
accepted == in_stream + persisted + duplicates_ignored + dead_lettered and the dead-letter stream
holds dead_lettered entries, 1 when it does not.
"""

import json
import sys

from driftwatch_core.settings import load_settings
from driftwatch_ingest.connections import make_engine, make_redis
from driftwatch_ingest.keys import StreamKeys
from driftwatch_ingest.reconcile import read_counts


def main() -> int:
    settings = load_settings()
    engine = make_engine(settings)
    try:
        counts = read_counts(
            make_redis(settings), StreamKeys.from_prefix(settings.stream_prefix), engine
        )
    finally:
        engine.dispose()
    print(json.dumps(counts.as_dict(), indent=2))
    return 0 if counts.balanced else 1


if __name__ == "__main__":
    sys.exit(main())
