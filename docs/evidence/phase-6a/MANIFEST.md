# Phase 6A evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. The commit of a JSON file is the one that the file itself names, `+changes` if the tree was not clean. `poe check-docs` compares all of it. All on machine `home`.

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/fresh-clone.txt](outputs/fresh-clone.txt) | fixture, stub | `06541dd68dadefdd56079f27371a2a6e346147d32c7e0d33044e670d5c483cef` | the commands of CONTRIBUTING.md in a fresh clone; `poe test-integration` with `DW_TEST_SEED` 631, 632 and 633; each new integration test alone; every proof | `7002781` |
| [outputs/mutations.txt](outputs/mutations.txt) | fixture, stub | `e607d5bd60211c5d505e8747b847c2874cf933ae0754fb606d97b573854270c9` | one change at a time in a throwaway clone, then `pytest -x` on the named tests | `dc542f5` |
| [outputs/probes.txt](outputs/probes.txt) | stub | `2a7931dcf11050d50ddcc1d669d8e116539640065680eb873b14a882c0ed1d67` | throwaway script outside the repository | `dc542f5` |
| [outputs/proof-detection.json](outputs/proof-detection.json) | stub | `d80ad59aff16cef55b100adbc315cf29ef5090bffea3313a1687735b76a63c5d` | `poe proof-detection` | `7002781` |
| [outputs/sweep.json](outputs/sweep.json) | fixture | `c6fd68deda7d44d3382dc8b440f343d3cd774cd55ebde053fb49ab79ad92bbc2` | `poe detector-sweep` | `e59ed8b` |

Other evidence: [completion report](completion-report.md), [results](results.md), [self-review](self-review.md), [facts](facts.json). CI has the unit, contract and integration tests and the proof on Linux, and the unit and contract tests on Windows.
