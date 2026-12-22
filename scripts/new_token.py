"""Make a project token and the hash that goes into DRIFTWATCH_PROJECT_TOKEN_HASHES (ADR-0018 D5).

    uv run poe new-token <project_id>

The token is printed once, to this terminal only. Store the token with the client; give the
service only the hash.
"""

import hashlib
import json
import re
import secrets
import sys


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", argv[0]):
        sys.stderr.write("usage: poe new-token <project_id>\n")
        return 2
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    print(f"token (give to the client, keep secret): {token}")
    print(f"DRIFTWATCH_PROJECT_TOKEN_HASHES entry: {json.dumps({argv[0]: digest})}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
