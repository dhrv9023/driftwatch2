# Phase 6A evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. The commit of a JSON file is the one that the file itself names, `+changes` if the tree was not clean. `poe check-docs` compares all of it. All on machine `home`.

**Note of 2027-01-01 (audit finding A-1).** `outputs/i2/run-1.json` and `outputs/i2/run-2.json`, the records of I2 and I3, hold no start conditions and no samples of power, memory or loaded models. Validity of the I2 and I3 live runs rests on the builder's own flags. Not re-run; owner decision 2027-01-01. The files and their hashes are unchanged.

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/altered-statements.txt](outputs/altered-statements.txt) | fixture | `bd377867fb588a1c3cef1b89517043d43a4396a898d76c8c4bb512754a427382` | throwaway script outside the repository, on the texts of the commit after it | `532d24d` |
| [outputs/fresh-clone.txt](outputs/fresh-clone.txt) | fixture, stub | `06541dd68dadefdd56079f27371a2a6e346147d32c7e0d33044e670d5c483cef` | the commands of CONTRIBUTING.md in a fresh clone; `poe test-integration` with `DW_TEST_SEED` 631, 632 and 633; each new integration test alone; every proof | `7002781` |
| [outputs/i1/run-00-A-host.csv](outputs/i1/run-00-A-host.csv) | fixture | `3a7f6be9b4efc4e676d0873905c8cd2143956b62b0fb7dfea681210839caba8d` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-00-A-vm.csv](outputs/i1/run-00-A-vm.csv) | fixture | `4090972c71aac24784d476e26aca22c1aaa6e2f57eb314737b894e7108ac87cb` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-01-A-host.csv](outputs/i1/run-01-A-host.csv) | fixture | `9f743839ddb03253c6ad3a64a6e39cdb5a7d4211cc04ea6918bb1d49a59be476` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-01-A-vm.csv](outputs/i1/run-01-A-vm.csv) | fixture | `24050f5e6560015ef0bf411e38dd2081bf6b040b12ceb6a743100e16ad38aac4` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-02-A-host.csv](outputs/i1/run-02-A-host.csv) | fixture | `e161bf1ff78628161272d217ca522549aad41bb085e6353f48c440d78e0c2cc2` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-02-A-vm.csv](outputs/i1/run-02-A-vm.csv) | fixture | `88dedfce493634f43a83f5bc843011e48c1f695f1706eccd0295f3be8b5e01f5` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-03-D-host.csv](outputs/i1/run-03-D-host.csv) | fixture | `41a783fcd2a8e7ab72fa13a490b78c18b2125ca3cf25e95637ddf61d33834d16` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-03-D-vm.csv](outputs/i1/run-03-D-vm.csv) | fixture | `599a674aff08bbd5d7dbf4728ac0952dbb0f37cc1aa394ea1bda6f8bb7c7e40e` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-04-M-host.csv](outputs/i1/run-04-M-host.csv) | live-model | `653eb1f6f00f3880d41a6cf0822659c8aa093076ac2bc52a667c76c85aa1b8a9` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-04-M-vm.csv](outputs/i1/run-04-M-vm.csv) | live-model | `ac40946122e4d718f7fac64620ffa753c057fe2704a421bd85092b2583fc84b7` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-05-A-host.csv](outputs/i1/run-05-A-host.csv) | fixture | `51d5c8bbfc396c2ce47b5635e8a2276404db81aa8d0a383b181420832deab7a0` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-05-A-vm.csv](outputs/i1/run-05-A-vm.csv) | fixture | `b1c9ff14e1b1a36e6691d2eb0bc275360874e3054e924e855766529fce6580ff` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-06-M-host.csv](outputs/i1/run-06-M-host.csv) | live-model | `1810fb46ca81938d61fe0d964abac4bd44ece573bde9e5ec81b986ad1a098c99` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-06-M-vm.csv](outputs/i1/run-06-M-vm.csv) | live-model | `c3e5a94f94d402365a321e4751bc8431a7a7596ce1877a2a52132f8399b911d0` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-07-D-host.csv](outputs/i1/run-07-D-host.csv) | fixture | `7a83ae12f07d80c939c632f09486afc6bd5f8abfad913885f5366420a5a1f5e6` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-07-D-vm.csv](outputs/i1/run-07-D-vm.csv) | fixture | `ce11d2f0bcc70d498f0666b1e23c404d9689f42eaeb6f888ed7a67819048a05d` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-08-D-host.csv](outputs/i1/run-08-D-host.csv) | fixture | `a3c2df971238adf46230385b9fdf25c91b649e0b9f989af97d8617d49369998c` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-08-D-vm.csv](outputs/i1/run-08-D-vm.csv) | fixture | `f3105b6db994a378a5aabf319827ef09b03c6879fe6acd31b07b7f126ccf1e99` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-09-M-host.csv](outputs/i1/run-09-M-host.csv) | live-model | `462ce7e45fea3d87a9a7d5fc9b298da694a264f3f387179cb8009627fa5d1c4e` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-09-M-vm.csv](outputs/i1/run-09-M-vm.csv) | live-model | `c166931409ed8e967b90c6d3a1201362dd9a738e8b1aafaca0afe76c2be345ee` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-10-A-host.csv](outputs/i1/run-10-A-host.csv) | fixture | `03825b7bb851e3a6c4cdcd361bbee420bde8700970c678ed55df651b70ca2aac` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-10-A-vm.csv](outputs/i1/run-10-A-vm.csv) | fixture | `62f20b86a16bb498b727c1cf3d38ccaf5a0c931a3eb8afbf6f5c4e2b479b0c39` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-11-A-host.csv](outputs/i1/run-11-A-host.csv) | fixture | `35d846b92a30524591d226bfe3bfcd358b5989740bc0c65d9e12a2021225445a` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/run-11-A-vm.csv](outputs/i1/run-11-A-vm.csv) | fixture | `3a56dfc071b1a231dfb0ef0613302231eef090cf773359224c1ddead8f5af990` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i1/sequence.json](outputs/i1/sequence.json) | fixture (A, D) and live-model (M) | `94c7bbaf75d5ddc0de0a1618f9a2190eeef0197f36c2898cab922091d1e7fd98` | `python scripts/measure_p6a.py i1` | `532d24d` |
| [outputs/i2/run-1.json](outputs/i2/run-1.json) | live-model | `c19c4f3e881f0fc55bc63bb601d5f0cb4448bb83f9389537e90d9c9569e43b80` | written by hand after the stop | `532d24d` |
| [outputs/i2/run-2.json](outputs/i2/run-2.json) | live-model | `a6d36d10f4d07c804ea875b1f4da28da0a40eff93f9b662ec2bcfc7bd6f262a4` | `python scripts/measure_p6a.py i2 --attempt 2` | `532d24d` |
| [outputs/i2/samples-1.json](outputs/i2/samples-1.json) | live-model | `6983f8ae235e1f494d5ab4a0fd406dd3623fca7383fbbb0e79d5243e373e5dd3` | throwaway script: the numbers of `request_observations`, read once | `532d24d` |
| [outputs/i2/samples-2.json](outputs/i2/samples-2.json) | live-model | `2ee28ec9b7cc04bc7ace46a6bafd85fd357b761a58df1102005640b6bfceacff` | throwaway script: the numbers of `request_observations`, read once | `532d24d` |
| [outputs/integration-alone.txt](outputs/integration-alone.txt) | stub | `d8fc0c3bd1792f73624f38267a52684f56d195daca0a8549d57d260c2d46036c` | `pytest -m integration <one test>` for each of the 310; `poe test-integration` | `ec7b719` |
| [outputs/mutations.txt](outputs/mutations.txt) | fixture, stub | `e607d5bd60211c5d505e8747b847c2874cf933ae0754fb606d97b573854270c9` | one change at a time in a throwaway clone, then `pytest -x` on the named tests | `dc542f5` |
| [outputs/probes.txt](outputs/probes.txt) | stub | `2a7931dcf11050d50ddcc1d669d8e116539640065680eb873b14a882c0ed1d67` | throwaway script outside the repository | `dc542f5` |
| [outputs/proof-detection.json](outputs/proof-detection.json) | stub | `d80ad59aff16cef55b100adbc315cf29ef5090bffea3313a1687735b76a63c5d` | `poe proof-detection` | `7002781` |
| [outputs/sweep.json](outputs/sweep.json) | fixture | `c6fd68deda7d44d3382dc8b440f343d3cd774cd55ebde053fb49ab79ad92bbc2` | `poe detector-sweep` | `e59ed8b` |

Other evidence: [completion report](completion-report.md), [results](results.md), [self-review](self-review.md), [facts](facts.json). CI has the unit, contract and integration tests and the proof on Linux, and the unit and contract tests on Windows.
