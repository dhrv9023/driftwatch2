# Phase 5 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Kinds: `stub` (stub provider), `fixture` (no model involved), `live-model` (Ollama, home laptop).

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/released-files.txt](outputs/released-files.txt) | fixture | `c9e45b7c2fa60292d9326ef7fe0e400057a52dae4981721b22be74ac42ca9997` | `git show phase-4-complete:<file>` and the working tree, `sha256sum` | stage B commit |
| [outputs/kill-contract.txt](outputs/kill-contract.txt) | fixture (kill proof) | `6c7818533a85bacd9a05f8a6a5c20746b1590f49d621c6fe527b43da0e0e2673` | one change at a time, then `pytest -x` on the named tests; the files are restored byte for byte | stage B commit |
