# Phase 7 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Synthetic, fixture and live-model results are never in one file.

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [gate-fixture.json](outputs/gate-fixture.json) | fixture | `564f38b076997e837260736b367a74418e6ae433308d4a5f6b6bf374cdf22aac` | `uv run --locked python scripts/benchmark_gate_fixture.py --output FILE` | `92385e90ea85` |
| [mutations.txt](outputs/mutations.txt) | fixture and synthetic | `1ca46905598788088f56d4edd8f374fb72e3bb9376fbcdee97f7b80cbf9f1876` | a throwaway script: one change, then `pytest -x` on the tests named in the file | `9273608` |
| [calibration-fixture-1/report.json](outputs/calibration-fixture-1/report.json) | fixture | `87dacdcee65b48dcca04418e81fd7639d9d6cb4854052894e8c66337875dd83b` | `uv run --locked poe benchmark-fixture --output FOLDER --jobs 4` | `127ce51fa56b` |
| [calibration-fixture-1/report.md](outputs/calibration-fixture-1/report.md) | fixture | `230a32664f7697bbb5c470c6350e4f339c396d08722c352dfb6d7ff80f773e5b` | `uv run --locked poe benchmark-fixture --output FOLDER --jobs 4` | `127ce51fa56b` |
| [calibration-fixture-1/results.json](outputs/calibration-fixture-1/results.json) | fixture | `7eed0aa69500079d63cda5e4e03a7114912c1917bf782eccf86cb34cadc17ac9` | `uv run --locked poe benchmark-fixture --output FOLDER --jobs 4` | `127ce51fa56b` |
| [calibration-fixture-1/runs.csv](outputs/calibration-fixture-1/runs.csv) | fixture | `069380b39d03688a7f4551c5de0961658ac3e00b55686bf46ad71aa98d6cfd69` | `uv run --locked poe benchmark-fixture --output FOLDER --jobs 4` | `127ce51fa56b` |
| [calibration-fixture-1/windows.csv](outputs/calibration-fixture-1/windows.csv) | fixture | `cc825f0b7c53a22f0fa6206f1edf499a324610bc901c92dbbe2d8c1cbc0c116c` | `uv run --locked poe benchmark-fixture --output FOLDER --jobs 4` | `127ce51fa56b` |
| [calibration-synthetic-1/report.json](outputs/calibration-synthetic-1/report.json) | synthetic | `096c9ab10b923ccc9123e24ef7974ec5666d2f00b625de7710db38ba6da20a0b` | `uv run --locked poe benchmark-synthetic --output FOLDER --jobs 4` | `127ce51fa56b` |
| [calibration-synthetic-1/report.md](outputs/calibration-synthetic-1/report.md) | synthetic | `d0fb354eb507185c9bb6dba06bb8a3631e4a603c312186d3a76a96e598540320` | `uv run --locked poe benchmark-synthetic --output FOLDER --jobs 4` | `127ce51fa56b` |
| [calibration-synthetic-1/results.json](outputs/calibration-synthetic-1/results.json) | synthetic | `c2b5df6caddb06c42aed428acc97b6d8f43793842d4c926f32e5bc4337e8b22b` | `uv run --locked poe benchmark-synthetic --output FOLDER --jobs 4` | `127ce51fa56b` |
| [calibration-synthetic-1/runs.csv](outputs/calibration-synthetic-1/runs.csv) | synthetic | `97e3784a8a2d3be5046eb8c7485a96833858c98e4ff121fef30f14fa71fab882` | `uv run --locked poe benchmark-synthetic --output FOLDER --jobs 4` | `127ce51fa56b` |
| [calibration-synthetic-1/windows.csv](outputs/calibration-synthetic-1/windows.csv) | synthetic | `d51d79ef050cb670675b3d43fa9aaf21056c691a103719d7d4ff5fb645e916e9` | `uv run --locked poe benchmark-synthetic --output FOLDER --jobs 4` | `127ce51fa56b` |
| [integration-alone.txt](outputs/integration-alone.txt) | stub and synthetic | `3c8228c004eec6495cb7d0466dea1600ad4a5b7d3c352cb1b5c6ce4041769635` | `poe test-integration` with `DW_TEST_SEED`, and a throwaway script: one pytest process for each test | `86dc448` |
| [probes.txt](outputs/probes.txt) | fixture and stub | `bea802c9bf5929ab0f750cbef7f1cf1776abd4be298895b502d2f94c91469700` | throwaway scripts, described in the file | `8339f6e` |
