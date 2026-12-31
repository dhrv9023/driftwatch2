# Phase 7 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Synthetic, fixture and live-model results are never in one file.

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [gate-fixture.json](outputs/gate-fixture.json) | fixture | `564f38b076997e837260736b367a74418e6ae433308d4a5f6b6bf374cdf22aac` | `uv run --locked python scripts/benchmark_gate_fixture.py --output FILE` | `92385e90ea85` |
