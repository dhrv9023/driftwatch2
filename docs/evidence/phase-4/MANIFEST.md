# Phase 4 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Kinds: `stub` (stub provider), `fixture` (no model involved), `live-model` (Ollama, home laptop).

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/privacy-sample.json](outputs/privacy-sample.json) | stub | `97395b87665a3661a1e79fd52074b42927ac144c6a6c0667fa87d81473356cd0` | `DW_PRIVACY_OUTPUT=docs/evidence/phase-4/outputs/privacy-sample.json uv run pytest -m integration tests/integration/test_privacy_matrix.py` | the stage B commit |
