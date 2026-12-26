# Phase 4 evidence manifest

Every output file of this phase, with its kind, its SHA-256 (of the file with LF line endings), the command that made it and the commit it was made at. Kinds: `stub` (stub provider), `fixture` (no model involved), `live-model` (Ollama, home laptop).

| File | Kind | SHA-256 | Command | Commit |
|---|---|---|---|---|
| [outputs/privacy-sample.json](outputs/privacy-sample.json) | stub | `97395b87665a3661a1e79fd52074b42927ac144c6a6c0667fa87d81473356cd0` | `DW_PRIVACY_OUTPUT=<file> uv run pytest -m integration tests/integration/test_privacy_matrix.py` | `1f762e4` |
| [outputs/privacy-matrix.json](outputs/privacy-matrix.json) | stub | `43d75ac16923ae72e308d47a9101ffff6ff9f837f428b4d94603a0fcd563160a` | the same, with the channels of stages D and E | `b080b3d` |
| [outputs/proof-observability-stub.json](outputs/proof-observability-stub.json) | stub | `c292e8e048c449253bf54b67d13ea7feeaf3aafd9efa567579deb397d96be795` | `uv run poe proof-observability` | `b080b3d` |
| [outputs/proof-observability-live-model.json](outputs/proof-observability-live-model.json) | live-model | `208d80bcad9de4469dc50da516c48196a8086df0ef6994db6ee9cfe7b0e42d76` | `uv run poe proof-observability-live` | `1c28eb4` |
| [outputs/clean-start.txt](outputs/clean-start.txt) | stub | `cd261f6f0293aac56b4afcecfac8949bd6fbb455e0eaec73fbd83148a2594ce8` | `docker compose --profile sample --profile observe up --detach --wait`, then the states, targets, rules and dashboards | `1c28eb4` |
| [outputs/phase-2-scenarios-a.json](outputs/phase-2-scenarios-a.json) | fixture | `d542f2d4485ee54b05d1a72871135f0cb2181d8ea62958e31a95b963c2bde40a` | `DW_PROOF_OUTPUT=<file> uv run pytest -m integration tests/integration/test_scenarios.py -k <half>` (S01 to S06) | `b080b3d` |
| [outputs/phase-2-scenarios-b.json](outputs/phase-2-scenarios-b.json) | fixture | `a86cad30dacce455090a8741241352fe0966010d877f781aec3120f3f0432ccc` | the same (S07 to S11) | `b080b3d` |
| [outputs/phase-3-again/proof-stub.json](outputs/phase-3-again/proof-stub.json) | stub | `b2df9dfbab02ede23683912922992e6c8176ffbf882ecb59cafdd0537b1ec35d` | `scripts/proof_rag.py` with this folder as its output | `b080b3d` |
| [outputs/phase-3-again/trace-stub.json](outputs/phase-3-again/trace-stub.json) | stub | `1aabd6f0f402c5bac0a20b39bc1faf20aa42efc62e0d7a8e79562399c0950388` | the same | `b080b3d` |
| [outputs/phase-3-again/proof-live-model.json](outputs/phase-3-again/proof-live-model.json) | live-model | `41128362c2ce0f180ccca6eedde024a47840a42456d4c32f612cafee833bf977` | `scripts/proof_rag.py` with this folder as its output, `--live` | `1c28eb4` |
| [outputs/phase-3-again/trace-live-model.json](outputs/phase-3-again/trace-live-model.json) | live-model | `a5d5f235ada99528f7341482a07919fb5e4ad46deecf54d7ee5fb3741e604f2b` | the same | `1c28eb4` |
| [outputs/test-runs.txt](outputs/test-runs.txt) | fixture, stub | `59504e7f8b2fae40b0d69c07bc6850ac3456c4fea2a47efffcfeed6f12cb39ff` | written by hand from the output of pytest | `b080b3d`, `1c28eb4` |
| [p4-11/run-00-A-host.csv](p4-11/run-00-A-host.csv) | fixture | `6230299d3ead6d3ac235f8132799611a4bab81a0d366d786f4cd456fb5f8782a` | the same | `5bc12fa` |
| [p4-11/run-00-A-vm.csv](p4-11/run-00-A-vm.csv) | fixture | `cdba7e79958c085b3a6ec7345509c314eede8d2fb8158fbadadf96e9bb2fc54a` | the same | `5bc12fa` |
| [p4-11/run-01-A-host.csv](p4-11/run-01-A-host.csv) | fixture | `c8372a17d10be5b33b288a3537429d67a5de097bfeecf7fe5bbfc166aee3fb5e` | the same | `5bc12fa` |
| [p4-11/run-01-A-vm.csv](p4-11/run-01-A-vm.csv) | fixture | `4b96c07bc0096939fd49ac454a4e4bd6840496cccc88afd53c5d4a99d4aef84f` | the same | `5bc12fa` |
| [p4-11/run-02-A-host.csv](p4-11/run-02-A-host.csv) | fixture | `9a208f376b5a5bf3fe07046d9b7f8d40bb1b83e6d891d0541c73f8a69ffaf4aa` | the same | `5bc12fa` |
| [p4-11/run-02-A-vm.csv](p4-11/run-02-A-vm.csv) | fixture | `9bb742b7886aa83f693d70e4847ddfe1e6f2f21701bc5c5a7beeee24994c006f` | the same | `5bc12fa` |
| [p4-11/run-03-O-host.csv](p4-11/run-03-O-host.csv) | fixture | `ff123ef012b4ccb9a80a6b4fea5d8adcbb10127ea26e5e6fac6d6f97b857a478` | the same | `5bc12fa` |
| [p4-11/run-03-O-vm.csv](p4-11/run-03-O-vm.csv) | fixture | `434b6c305477cb955a951a16ae1705c0dba0682b5b506a4e5c9b77da533ed8aa` | the same | `5bc12fa` |
| [p4-11/run-04-M-host.csv](p4-11/run-04-M-host.csv) | live-model | `ec5828effad05d33ff15c5f69e9d752c6167f00117503f9a971ca8e973676419` | the same | `5bc12fa` |
| [p4-11/run-04-M-vm.csv](p4-11/run-04-M-vm.csv) | live-model | `1f4496fbbcf02e278161a44a087574b667890c3a6ac9d0e41d519ba73b18fc41` | the same | `5bc12fa` |
| [p4-11/run-05-A-host.csv](p4-11/run-05-A-host.csv) | fixture | `2af7a3f30baf726ef59845703a221893d8ed821f25172a37e45feed7798cb5e4` | the same | `5bc12fa` |
| [p4-11/run-05-A-vm.csv](p4-11/run-05-A-vm.csv) | fixture | `425ba08c3b1b131488fd824974879aa9531fdb0054db2c70a15943a2e7a17e79` | the same | `5bc12fa` |
| [p4-11/run-06-M-host.csv](p4-11/run-06-M-host.csv) | live-model | `aaee7e54ae5a801cb08a6fce47a4649b3d92af99bae312f43e8219564f7b0137` | the same | `5bc12fa` |
| [p4-11/run-06-M-vm.csv](p4-11/run-06-M-vm.csv) | live-model | `b32020382554bd041369b947d23dfe3257d05b7215e0a916262c87b4f9098315` | the same | `5bc12fa` |
| [p4-11/run-07-O-host.csv](p4-11/run-07-O-host.csv) | fixture | `a139d996b4016ceeb31e46fc5736276e498fd626465e6dcf2c9ff3343b794e55` | the same | `5bc12fa` |
| [p4-11/run-07-O-vm.csv](p4-11/run-07-O-vm.csv) | fixture | `f517c0fdd659b726017978e6d99a0ffb2598dadc3de1a0592096b1a54aa41550` | the same | `5bc12fa` |
| [p4-11/run-08-O-host.csv](p4-11/run-08-O-host.csv) | fixture | `3624e751880a1acbcf6d359d7da2336d95a64f5ffba83a77535a2a5ad0bcf433` | the same | `5bc12fa` |
| [p4-11/run-08-O-vm.csv](p4-11/run-08-O-vm.csv) | fixture | `0ddfea901a60619f0b54b319dd86d0a578e200d19351af9df843fa55491a8268` | the same | `5bc12fa` |
| [p4-11/run-09-M-host.csv](p4-11/run-09-M-host.csv) | live-model | `7a7ab6c0bf5737432eb733802889deb5c2776886a04c1c8bea079c7749a4bc70` | the same | `5bc12fa` |
| [p4-11/run-09-M-vm.csv](p4-11/run-09-M-vm.csv) | live-model | `d1c507a85284e35a42ef58d811a0da0fc43519730201ff51b2f83daac71ae637` | the same | `5bc12fa` |
| [p4-11/run-10-A-host.csv](p4-11/run-10-A-host.csv) | fixture | `b78418339eead51f06a34b800d1c1961409530bbab9597be0f5938bca95fa75d` | the same | `5bc12fa` |
| [p4-11/run-10-A-vm.csv](p4-11/run-10-A-vm.csv) | fixture | `9703b8131ff92d660353ce7110f95cc0177b89b9b4e968b56126464ac82abb9f` | the same | `5bc12fa` |
| [p4-11/run-11-A-host.csv](p4-11/run-11-A-host.csv) | fixture | `712df283747df95d9e745f72b681443a5d994e021c64216e042fb2cc17e11062` | the same | `5bc12fa` |
| [p4-11/run-11-A-vm.csv](p4-11/run-11-A-vm.csv) | fixture | `a4c74378d47f98d27880bd77890260c739aabdfda541a7c6f420c224b59d8518` | the same | `5bc12fa` |
| [p4-11/run-12-O-host.csv](p4-11/run-12-O-host.csv) | fixture | `cdfcbe61526d153b98b503fb20319560061ee634d415e7820fecf7a8101a6d8a` | the same | `5bc12fa` |
| [p4-11/run-12-O-vm.csv](p4-11/run-12-O-vm.csv) | fixture | `718e00a0f430fde6683983d972641309c5ab6b33e4183432cca34149b9cbdb91` | the same | `5bc12fa` |
| [p4-11/run-13-M-host.csv](p4-11/run-13-M-host.csv) | live-model | `542c386054076b5bdbd9c5f697459eb88394fdeef21c5ffa2fb71cc17b351b8f` | the same | `5bc12fa` |
| [p4-11/run-13-M-vm.csv](p4-11/run-13-M-vm.csv) | live-model | `39c25d7b6c5caeb51d2806ac26d9bc08929c1b2a7dc191e782d553ae475ac281` | the same | `5bc12fa` |
| [p4-11/sequence.json](p4-11/sequence.json) | fixture, live-model | `de84f7993b342008acd3a92d6bdb3f9213cc843ef86aab4d6db4e4ac66760509` | `uv run --frozen python scripts/measure_p4_11.py` | `5bc12fa` |
| [outputs/closeout-f1-kill-proof.txt](outputs/closeout-f1-kill-proof.txt) | fixture | `90bc3d44fbede1b12ee9b2bdf977196e2b5a413846a5c63b73a166fb588a6894` | `uv run pytest -m integration tests/integration/test_query_stack.py`, with and without the statement timeout | the commit after `b1e4a74` |
| [outputs/closeout-f2-figures.txt](outputs/closeout-f2-figures.txt) | fixture | `0fa8b4ad69fb2e0ce699f46e8d3ba5fb4a8248ae293e00e8070f97583b07089c` | the new tests on the old and the new `answers.py`; both versions called with the same rows | the commit after `b1e4a74` |
