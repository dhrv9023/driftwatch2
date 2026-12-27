# Phase 5 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Kinds: `stub` (stub provider), `fixture` (no model involved), `live-model` (Ollama, home laptop).

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/released-files.txt](outputs/released-files.txt) | fixture | `c9e45b7c2fa60292d9326ef7fe0e400057a52dae4981721b22be74ac42ca9997` | `git show phase-4-complete:<file>` and the working tree, `sha256sum` | stage B commit |
| [outputs/kill-contract.txt](outputs/kill-contract.txt) | fixture (kill proof) | `90932d39e1765f7c1b3b7cd66f9efc2e9e8a3035053ff4cf39628127c93bc017` | one change at a time, then `pytest -x` on the named tests, without bytecode files; the files are restored byte for byte; repeated in stage C with the same result | stage C commit |
| [outputs/kill-privacy-c.txt](outputs/kill-privacy-c.txt) | fixture (kill proof) | `732f6d43d0ae4d7cadf84dc2c91aa758e5862e8f0b71da20601a4d5eab3a6f6c` | one change at a time, then `pytest -x` on the named tests, without bytecode files; the files are restored byte for byte | stage C commit |
| [outputs/kill-stack-c.txt](outputs/kill-stack-c.txt) | fixture (kill proof) | `2bf7381492a9324dc2ddc1a51e067897747c5f26702f0ed17ac46f21f3775278` | one change at a time, the image rebuilt for KD5, then `pytest -m integration` on the named tests | stage C commit |
| [outputs/integration-redis.txt](outputs/integration-redis.txt) | stub | `d57ea1f242cfb14e6a5a2b113e4c75f1bf5df451cf1fe36509ee8d7257ffe104` | `pytest -m integration` for each file of tests/integration | the commit of the redis digest |
| [outputs/grafana-short-links.txt](outputs/grafana-short-links.txt) | fixture | `dc6f07d75654e81e1ef403270f090fb80ced87571ad3883d15d3fb4f35c02d62` | `POST /api/short-urls`, wait 21.5 minutes, `GET /goto/<uid>` | stage C, last commit |
| [outputs/integration-python.txt](outputs/integration-python.txt) | stub | `6f6cb686f8f61f99ad5960af0a0b936778c3b5e1a33f0a500fa0683379f23a50` | `pytest -m integration` for each file of tests/integration | the commit of the python digest |
| [outputs/phase-3-again/proof-stub.json](outputs/phase-3-again/proof-stub.json) | stub | `95a7a7de93abf8b7ef5db29fb4cf853681abb3cd2bd9d603020fe4720f9a24e7` | the proof script of that phase, with its output folder changed to this one | after the python digest |
| [outputs/phase-3-again/trace-stub.json](outputs/phase-3-again/trace-stub.json) | stub | `816020a0dbfb33cdc450750a7fab7e11e5867fb916cdbb985fb6bc872992b1a0` | the proof script of that phase, with its output folder changed to this one | after the python digest |
| [outputs/phase-4-again/proof-observability-stub.json](outputs/phase-4-again/proof-observability-stub.json) | stub | `3c7150273d23daf6b86700f5ab476f7b116f52cc133f06c8bb48c233e9de1c88` | the proof script of that phase, with its output folder changed to this one | after the python digest |
| [outputs/kill-chunking.txt](outputs/kill-chunking.txt) | fixture (kill proof) | `7f4d71561ced82db474bc57a4ac9b49c557042322ed6024129bb027b7c4e8d68` | one change at a time, then `pytest -x` on the named tests, without bytecode files; the files are restored byte for byte | stage D commit |
| [outputs/kill-held-out.txt](outputs/kill-held-out.txt) | kill proof (fixture) | `2e8361fb57fba351da8e78dc99d536d4200ad902424a2430d6bba71540f1b032` | own script outside the repository: 12 mutations, one at a time | stage E commit |
| [outputs/integration-evaluations.txt](outputs/integration-evaluations.txt) | stub | `e076fd6d09baf6316526c5317dd83eaf01ca2fa2bf5d41f57913997b793d22d6` | `pytest -m integration` for each file of tests/integration | stage E commit |
| [outputs/labels-check.txt](outputs/labels-check.txt) | fixture | `179b065546ddf49a3824d114e5717fe9d841446491c7f367eaa90b3676b7c8b7` | `poe labels-check` on SYNTHETIC files outside the repository | stage F commit |
