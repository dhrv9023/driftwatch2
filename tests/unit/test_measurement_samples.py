"""The load generator of the measurements saves raw samples (register row E13).

The measurement scripts run on Windows only, so this test exists on Windows only.
"""

import http.server
import json
import secrets
import statistics
import sys
import threading
from types import SimpleNamespace
from typing import Any

if sys.platform == "win32":
    from measure_p2_17 import Senders, percentiles

    class _Api(http.server.BaseHTTPRequestHandler):
        """Accepts every event."""

        def do_POST(self) -> None:
            events = self.rfile.read(int(self.headers["Content-Length"])).count(b"\n")
            body = json.dumps({"results": [{"state": "queued"}] * events}).encode()
            self.send_response(202)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            """No output."""

    def test_the_figures_can_be_calculated_again_from_the_saved_batches() -> None:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Api)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            stack: Any = SimpleNamespace(api_port=server.server_port, token=secrets.token_hex(8))
            senders = Senders(stack, threading.Event())
            senders.run(["{}"] * 1020)
        finally:
            server.shutdown()
            server.server_close()
        saved = json.loads(json.dumps(senders.batches))
        assert len(saved) == 21
        assert sum(events for _, _, events in saved) == senders.accepted == 1020
        assert all(start >= 0 for start, _, _ in saved)
        median = statistics.median(ms for _, ms, _ in saved)
        assert abs(median - percentiles(senders.latencies_ms)["p50"]) <= 0.06
