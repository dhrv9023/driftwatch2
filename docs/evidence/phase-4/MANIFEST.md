# Phase 4 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Kinds: `stub` (stub provider), `fixture` (no model involved), `live-model` (Ollama, home laptop).

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/privacy-sample.json](outputs/privacy-sample.json) | stub | `97395b87665a3661a1e79fd52074b42927ac144c6a6c0667fa87d81473356cd0` | `DW_PRIVACY_OUTPUT=<file> uv run pytest -m integration tests/integration/test_privacy_matrix.py` | `1f762e4` |
| [outputs/privacy-matrix.json](outputs/privacy-matrix.json) | stub | `43d75ac16923ae72e308d47a9101ffff6ff9f837f428b4d94603a0fcd563160a` | the same, with the channels of stages D and E | `b080b3d` |
| [outputs/proof-observability-stub.json](outputs/proof-observability-stub.json) | stub | `c292e8e048c449253bf54b67d13ea7feeaf3aafd9efa567579deb397d96be795` | `uv run poe proof-observability` | `b080b3d` |
| [outputs/proof-observability-live-model.json](outputs/proof-observability-live-model.json) | live-model | `208d80bcad9de4469dc50da516c48196a8086df0ef6994db6ee9cfe7b0e42d76` | `uv run poe proof-observability-live` | `1c28eb4` |
| [outputs/clean-start.txt](outputs/clean-start.txt) | stub | `cd261f6f0293aac56b4afcecfac8949bd6fbb455e0eaec73fbd83148a2594ce8` | `docker compose --profile sample --profile observe up --detach --wait`, then the states, targets, rules and dashboards | `1c28eb4` |
| [outputs/phase-2-scenarios-a.json](outputs/phase-2-scenarios-a.json) | fixture | `d542f2d4485ee54b05d1a72871135f0cb2181d8ea62958e31a95b963c2bde40a` | `DW_PROOF_OUTPUT=<file> uv run pytest -m integration tests/integration/test_scenarios.py -k <half>` (S01 to S06) | `b080b3d` |
| [outputs/phase-2-scenarios-b.json](outputs/phase-2-scenarios-b.json) | fixture | `a86cad30dacce455090a8741241352fe0966010d877f781aec3120f3f0432ccc` | the same (S07 to S11) | `b080b3d` |
| [outputs/phase-3-again/proof-stub.json](outputs/phase-3-again/proof-stub.json) | stub | `b2df9dfbab02ede23683912922992e6c8176ffbf882ecb59cafdd0537b1ec35d` | `scripts/proof_rag.py` with this folder as its output | `b080b3d` |
| [outputs/phase-3-again/trace-stub.json](outputs/phase-3-again/trace-stub.json) | stub | `1aabd6f0f402c5bac0a20b39bc1faf20aa42efc62e0d7a8e79562399c0950388` | the same | `b080b3d` |
| [outputs/phase-3-again/proof-live-model.json](outputs/phase-3-again/proof-live-model.json) | live-model | `41128362c2ce0f180ccca6eedde024a47840a42456d4c32f612cafee833bf977` | `scripts/proof_rag.py` with this folder as its output, `--live` | `1c28eb4` |
| [outputs/phase-3-again/trace-live-model.json](outputs/phase-3-again/trace-live-model.json) | live-model | `a5d5f235ada99528f7341482a07919fb5e4ad46deecf54d7ee5fb3741e604f2b` | the same | `1c28eb4` |
| [outputs/test-runs.txt](outputs/test-runs.txt) | fixture, stub | `59504e7f8b2fae40b0d69c07bc6850ac3456c4fea2a47efffcfeed6f12cb39ff` | written by hand from the output of pytest | `b080b3d`, `1c28eb4` |
