# Phase 7 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Synthetic, fixture and live-model results are never in one file.

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [gate-fixture.json](outputs/gate-fixture.json) | fixture | `564f38b076997e837260736b367a74418e6ae433308d4a5f6b6bf374cdf22aac` | `uv run --locked python scripts/benchmark_gate_fixture.py --output FILE` | `92385e90ea85` |
| [mutations.txt](outputs/mutations.txt) | fixture and synthetic | `1ca46905598788088f56d4edd8f374fb72e3bb9376fbcdee97f7b80cbf9f1876` | a throwaway script: one change, then `pytest -x` on the tests named in the file | `9273608` |
