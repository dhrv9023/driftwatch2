"""Send one event to a local DriftWatch API.

    DW_TOKEN=<token> uv run python examples/send_one_event.py

The token is read from the environment, never from a file in the repository. The names do not
start with DRIFTWATCH_, because the service refuses DRIFTWATCH_ names it does not know.
"""

import os
import sys

from driftwatch_sdk import Client, DeliveryError, build_event


def main(base_url: str = "http://127.0.0.1:8000") -> int:
    event = build_event(project_id="sample-rag", request_id="req-0001", operation="chat.answer")
    url = os.environ.get("DW_API_URL", base_url)
    with Client(url, os.environ.get("DW_TOKEN")) as client:
        try:
            result = client.send(event)
        except DeliveryError as error:
            sys.stderr.write(f"not delivered: {error.code}\n")
            return 1
    sys.stdout.write(f"queued {result.accepted}, rejected {result.rejected}\n")
    return 0 if result.accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
