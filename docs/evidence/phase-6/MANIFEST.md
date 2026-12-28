# Phase 6 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. The commit of a JSON file is the one that the file itself names, `+changes` if the tree was not clean; `poe check-docs` compares them. (Until the audit, finding F6, the entry of `proof-release.json` named another commit than the file.) Kinds: `stub`, `fixture` (no model involved), `live-model` (Ollama, home laptop).

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/kill-housekeeping.txt](outputs/kill-housekeeping.txt) | fixture (kill proof) | `6e910b85e7afb10aff7ad06a9cbf962fcae4d030e6db21401a8e3b02f8aca06a` | one change at a time in a throwaway copy, then `pytest -x` on the named tests | stage B |
| [outputs/integration-stage-b.txt](outputs/integration-stage-b.txt) | stub | `ae7e54763d387dfd367049850a7a4eee8f63bca0760957cf86e027dc0ad49047` | `poe test-integration` with `DW_TEST_SEED` 601, 602 and 603, one after the other; last lines | `16aafcb` |
| [outputs/kill-registry.txt](outputs/kill-registry.txt) | fixture (kill proof) | `5fcc8dfd5ac94179c13108979083846f5134f6cd1a52c7e1870491344c972414` | one change at a time in a throwaway copy, then the two test files on a new database | stage C and D |
| [outputs/kill-self-review.txt](outputs/kill-self-review.txt) | fixture (kill proof) | `b8c151ca975eae0beb1651209a331aa2b867e6de29ee8f040868708c60316f17` | 49 changes, one at a time in a throwaway copy, then `pytest -x` on the named tests | stage G, tree after `c22279c` |
| [outputs/proof-release.json](outputs/proof-release.json) | stub | `aa4c9655a5fbf047cb85ebc9b8fca364b9b92f9dc06351057a1ab27933ed5b02` | `poe proof-release` | `4eb1e78+changes` |
| [outputs/integration-orders.txt](outputs/integration-orders.txt) | stub | `a56b6fe08c67cf81927ac25518031395f1c25053a7b4f70589f03c2d684acc3a` | `poe test-integration` with `DW_TEST_SEED` 611, 612 and 613; last lines | `7d56e84`, `93f11ec` |
| [outputs/integration-alone.txt](outputs/integration-alone.txt) | stub | `54207471bc7e56495cfe4a718de760bd0a0320659f99fdbe1fa7d6ed1ca936ba` | one `pytest` process for each test | `93f11ec` |
| [outputs/earlier-proofs.txt](outputs/earlier-proofs.txt) | stub | `45b5f0bc871fbe6c73aae910af43b08c2172acf8af7e93c7a2ff47faf5949ebb` | `poe proof`, `proof-rag`, `proof-observability`, `proof-evaluation`; last lines | `93f11ec` |
| [release/i1-aa-trials.jsonl](release/i1-aa-trials.jsonl) | live-model | `6fa7cdf2170bbb2449a3fc535c5b9d7dd0e0b61e5e67f6cbfeee492db5993b88` | `python scripts/measure_release.py` | `d015841` |
| [release/i2-degraded/conditions.json](release/i2-degraded/conditions.json) | live-model | `a2e24f7ad3067450b372b84f7b1b8c894fe63866239234bedf309443a61cbe46` | `python scripts/measure_release.py` | `d015841` |
| [release/i2-degraded/decision.json](release/i2-degraded/decision.json) | live-model | `2308c0e06e37e58bf55e0c8930bc35a7e71e4cb548c521fcaf23444af645c999` | `python scripts/measure_release.py` | `d015841` |
| [release/i2-degraded/decision.md](release/i2-degraded/decision.md) | live-model | `e333049996e6c871ed0e25f0fc9f663b17fb7810397b6a24a569ea92e15846d4` | `python scripts/measure_release.py` | `d015841` |
| [release/i2-degraded/saved-run.json](release/i2-degraded/saved-run.json) | live-model | `ca2f901b825c8d7b78193e379f299f463e1420b8411c10151e930bf828a8dbef` | `python scripts/measure_release.py` | `d015841` |
| [release/i3-within-policy/conditions.json](release/i3-within-policy/conditions.json) | live-model | `4068494e51ea05f665fe9cc41fd2b7298db89840efe9e7d9b056be720de68fca` | `python scripts/measure_release.py` | `d015841` |
| [release/i3-within-policy/decision.json](release/i3-within-policy/decision.json) | live-model | `77bf8b1a2f682617b3884208d36c5b7233f24ca117590b1e663f16758d3f704f` | `python scripts/measure_release.py` | `d015841` |
| [release/i3-within-policy/decision.md](release/i3-within-policy/decision.md) | live-model | `1ba24ddd49134862793f0471e3519d0e931260f6f0e8d13a5b1d43e0ab827043` | `python scripts/measure_release.py` | `d015841` |
| [release/i3-within-policy/saved-run.json](release/i3-within-policy/saved-run.json) | live-model | `06e62d084054941583c77d8534965dac275dd01a683b84309c26ca0c0208336c` | `python scripts/measure_release.py` | `d015841` |
| [release/i4-repeated-decisions.json](release/i4-repeated-decisions.json) | live-model | `a0227ecb71d45b3161d9dba5a7299eab43bf3e52e565a5a374bf78a6c0d93a23` | `python scripts/measure_release.py` | `d015841` |
| [release/sessions.jsonl](release/sessions.jsonl) | live-model | `a743ac73de3c4888b6c2002e9550b4c694228ee915566fba21d1b674cadf80ef` | `python scripts/measure_release.py` | `d015841` |
| [outputs/kill-fix-close.txt](outputs/kill-fix-close.txt) | fixture (kill proof) | `a36a4931e35a0b1698d6fb9d133af0411efae9dd2761dbe9252b33328f951a1a` | 61 changes, one at a time in throwaway copies, then `pytest -x` | `stage F, 4bf98f2 to 1caffce and later tests` |
| [outputs/integration-orders-fix-close.txt](outputs/integration-orders-fix-close.txt) | stub | `16757b8cab92dc0027b5b8beade5f881c1bb0a1958ff7a2a0a8f9decae4852eb` | `poe test-integration` with `DW_TEST_SEED` 621, 622 and 623; last lines | `c40d70e, 1caffce` |
| [outputs/integration-alone-fix-close.txt](outputs/integration-alone-fix-close.txt) | stub | `c22956a61db19d269469fd1696e37d679604e4b3f05fe1f17b511ac8f1a6fd37` | one `pytest` process for each test, in two parts | `1caffce, 53258e0` |
| [outputs/earlier-proofs-fix-close.txt](outputs/earlier-proofs-fix-close.txt) | stub | `c63b8613d6f336930a4ae409f7c703a6aecde7b7a9ed30ce70f4b3cb5db5520f` | `proof_evaluation.py`, `proof_observability.py`, `proof_rag.py`; last lines | `stage D` |
| [outputs/proof-release-fix-close.txt](outputs/proof-release-fix-close.txt) | stub | `2075da679739f43aa63bd47e0bb00ae0226db5263957ade87c597aa5de7b0317` | `poe proof-release` | `c40d70e` |
