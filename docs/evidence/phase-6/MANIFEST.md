# Phase 6 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Kinds: `stub`, `fixture` (no model involved), `live-model` (Ollama, home laptop).

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/kill-housekeeping.txt](outputs/kill-housekeeping.txt) | fixture (kill proof) | `6e910b85e7afb10aff7ad06a9cbf962fcae4d030e6db21401a8e3b02f8aca06a` | one change at a time in a throwaway copy, then `pytest -x` on the named tests | stage B |
| [outputs/integration-stage-b.txt](outputs/integration-stage-b.txt) | stub | `ae7e54763d387dfd367049850a7a4eee8f63bca0760957cf86e027dc0ad49047` | `poe test-integration` with `DW_TEST_SEED` 601, 602 and 603, one after the other; last lines | `16aafcb` |
| [outputs/kill-registry.txt](outputs/kill-registry.txt) | fixture (kill proof) | `5fcc8dfd5ac94179c13108979083846f5134f6cd1a52c7e1870491344c972414` | one change at a time in a throwaway copy, then the two test files on a new database | stage C and D |
