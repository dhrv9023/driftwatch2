"""The worker's /livez and /metrics server (ADR-0018 D17)."""

import urllib.error
import urllib.request

import pytest
from driftwatch_ingest.metrics import WorkerMetrics
from driftwatch_worker.health import serve


def test_livez_and_metrics_on_loopback() -> None:
    metrics = WorkerMetrics()
    metrics.entries.labels(result="persisted").inc(3)
    server = serve("127.0.0.1", 0, metrics.registry)
    port = server.server_address[1]
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/livez", timeout=5) as response:
            assert response.read() == b'{"state":"alive"}'
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=5) as response:
            text = response.read().decode()
        assert 'driftwatch_worker_entries_total{result="persisted"} 3.0' in text
        with pytest.raises(urllib.error.HTTPError) as raised:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/other", timeout=5)
        assert raised.value.code == 404
        raised.value.close()
    finally:
        server.shutdown()
        server.server_close()
