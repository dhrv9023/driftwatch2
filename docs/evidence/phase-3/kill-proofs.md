# Phase 3 kill proofs (privacy and contract rules only)

For each rule: the protection was removed from the source, the named tests were run and failed, and the file was restored byte for byte. Home laptop, 2026-12-25. Evidence kind: stub. Counts are copied from pytest. After the last one the whole unit and contract suite passed again.

| # | Rule | Change that removed it | Tests run | Result |
|---|---|---|---|---|
| K1 | Capture is off by default | `settings.py`: the default allowlist holds `sample-rag` | `tests/unit` | 8 failed, 1176 passed |
| K2 | The application checks the allowlist | `telemetry.py`: content is added without the check | `test_sample_app.py` | 23 failed, 31 passed |
| K3 | The application redacts captured text | `telemetry.py`: `redact_content` skipped | `test_sample_app.py` | 1 failed, 53 passed |
| K4 | The API redacts before the queue write | `intake.py`: the received text is queued | `test_api_accept.py` | 1 failed, 41 passed |
| K5 | A span refuses names outside the mapping | `telemetry.py`: the check is never true | `test_sample_app.py` | 1 failed, 53 passed |
| K6 | An exception is not recorded on a span | `telemetry.py`: `record_exception=True`, `set_status_on_exception=True` | `test_sample_app.py` | 7 failed, 47 passed |
| K7 | A malformed answer is not quoted | `pipeline.py`: the model's text becomes the error's reason | `test_sample_app.py` | 2 failed, 52 passed |
| K8 | A timeout has the contract's status `timeout` | `mapping.py`: every error has status `error` | `test_genai_mapping.py` | 1 failed, 13 passed |
| K9 | An event carries the ids of its span | `telemetry.py`: a fixed `span_id` | `test_sample_app.py` | 1 failed, 53 passed |

The rule "logs hold no content" has no line of code that can be removed: nothing passes content to the logger. The unit and integration tests search the logs for a marker word instead.
