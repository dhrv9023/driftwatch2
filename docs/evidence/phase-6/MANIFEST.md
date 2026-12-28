# Phase 6 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Kinds: `stub`, `fixture` (no model involved), `live-model` (Ollama, home laptop).

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/kill-housekeeping.txt](outputs/kill-housekeeping.txt) | fixture (kill proof) | `6e910b85e7afb10aff7ad06a9cbf962fcae4d030e6db21401a8e3b02f8aca06a` | one change at a time in a throwaway copy, then `pytest -x` on the named tests | stage B |
| [outputs/integration-stage-b.txt](outputs/integration-stage-b.txt) | stub | `ae7e54763d387dfd367049850a7a4eee8f63bca0760957cf86e027dc0ad49047` | `poe test-integration` with `DW_TEST_SEED` 601, 602 and 603, one after the other; last lines | `16aafcb` |
| [outputs/kill-registry.txt](outputs/kill-registry.txt) | fixture (kill proof) | `5fcc8dfd5ac94179c13108979083846f5134f6cd1a52c7e1870491344c972414` | one change at a time in a throwaway copy, then the two test files on a new database | stage C and D |
| [outputs/kill-self-review.txt](outputs/kill-self-review.txt) | fixture (kill proof) | `b8c151ca975eae0beb1651209a331aa2b867e6de29ee8f040868708c60316f17` | 49 changes, one at a time in a throwaway copy, then `pytest -x` on the named tests | stage G, tree after `c22279c` |
| [outputs/proof-release.json](outputs/proof-release.json) | stub | `aa4c9655a5fbf047cb85ebc9b8fca364b9b92f9dc06351057a1ab27933ed5b02` | `poe proof-release` | `93f11ec` |
| [outputs/integration-orders.txt](outputs/integration-orders.txt) | stub | `a56b6fe08c67cf81927ac25518031395f1c25053a7b4f70589f03c2d684acc3a` | `poe test-integration` with `DW_TEST_SEED` 611, 612 and 613; last lines | `7d56e84`, `93f11ec` |
| [outputs/integration-alone.txt](outputs/integration-alone.txt) | stub | `54207471bc7e56495cfe4a718de760bd0a0320659f99fdbe1fa7d6ed1ca936ba` | one `pytest` process for each test | `93f11ec` |
| [outputs/earlier-proofs.txt](outputs/earlier-proofs.txt) | stub | `45b5f0bc871fbe6c73aae910af43b08c2172acf8af7e93c7a2ff47faf5949ebb` | `poe proof`, `proof-rag`, `proof-observability`, `proof-evaluation`; last lines | `93f11ec` |
