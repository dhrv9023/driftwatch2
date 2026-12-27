# Phase 6 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Kinds: `stub`, `fixture` (no model involved), `live-model` (Ollama, home laptop).

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/kill-housekeeping.txt](outputs/kill-housekeeping.txt) | fixture (kill proof) | `6e910b85e7afb10aff7ad06a9cbf962fcae4d030e6db21401a8e3b02f8aca06a` | one change at a time in a throwaway copy, then `pytest -x` on the named tests | stage B |
