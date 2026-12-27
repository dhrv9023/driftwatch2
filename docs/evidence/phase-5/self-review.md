# Phase 5: adversarial self-review

**This is the builder's own review (Claude, an AI, which also wrote the code and the labels). It is not an independent audit.** 2026-12-27, machine `home`, commit `0fbe7c0` unless named otherwise.

## 1. Findings

| # | Severity | Finding | Outcome |
|---|---|---|---|
| SR-1 | S2 | `driftwatch eval run --output` replaced files of the dataset, also `judge-freeze.json`, when it was pointed at them | Fixed in `0fbe7c0`: an output inside the dataset folder is refused. The test failed before the fix |
| SR-2 | S2 | `poe dataset-build`, which the documents say makes the dataset again, dropped the labelled claims from `dataset.json`. Found by running it in a fresh clone; the repository itself was not affected | Fixed: the task names the committed label file, and a build without labels refuses to drop labelled claims. Both tests failed before the fix |
| SR-3 | S3 | CONTRIBUTING.md said that nobody but the owner writes labels, and did not name the proof of this phase | Corrected |
| SR-4 | S4 | The README's `eval run` leaves an untracked file in the repository folder | Git ignores `/evaluation-run.json` |
| SR-5 | S4 | A judge output that names `verdict` twice is read with the last one | **Not fixed.** The model is bound to a schema that does not allow it, and none of the 540 recorded outputs has it. A change would need a new evaluator version and with it a new validation. Register row |
| SR-6 | S4 | With a time limit of 2 s or less, an Ollama that is not running is reported as `timeout` instead of `unavailable` on Windows | **Not fixed:** the default is 120 s; the call is counted as failed in both cases. Register row |
| SR-7 | S3 | The frozen judge accepted 2 of 15 claims with an added negation, and calls half of the contradictions `unsupported` | **Known limit** of the measured judge ([results.md](results.md) section 3). Register row |
| SR-8 | S3 | Three integration tests, one of them from Phase 2, passed only when certain other tests had not run before them: they shared a project, queued events or the capture setting. Found with random orders. A fault of the tests, not of the product; no text leaked | Fixed in `64bfc92` and `d4ed74f`: each test sets its own condition. The orders that failed pass now ([outputs/integration-orders.txt](outputs/integration-orders.txt)). **Corrected 2026-12-27: not every dependence on order is gone.** The independent audit found one more (F11, seed 101: `test_s05` leaves an event in the queue, so `test_s03` sees 99 instead of 100; no event is lost). Register row |

## 2. Probes

| Probe | Result |
|---|---|
| 13 hostile datasets: names with `..`, an absolute path, a drive, NUL, a stream, a device; duplicate keys, NaN, 100,000 levels, a lone surrogate, a wrong encoding, 17 MiB, a number with 5,000 digits | all refused with exit code 4, in about 2 s |
| Byte order mark, CRLF, NUL inside a question | accepted; the hash does not depend on line ends |
| Command: unknown split, 0 or 21 repeats, Arabic digits, a wrong project, a wrong setting | exit code 2 or 4, no value repeated for a setting |
| Database missing, closed port, wrong address of the API | exit code 3 or 4 |
| 14 broken judge outputs and one time-out in one run | each counted with its reason; no other figure changed |
| Orders to the real judge: 4 false claims with 6 kinds of injected text in the passage or in the claim | 24 of 24 stayed `contradicted`. A small probe; it does not show that injection is impossible |
| Text sweep: questions, reference answers and the start of every corpus passage, searched in the database, the records, the logs of the services and of the command | nothing found, stub and live |
| gitleaks over the whole history in a fresh clone | no leaks |

## 3. Faults put in on purpose

10 of 10 were caught ([outputs/kill-self-review.txt](outputs/kill-self-review.txt)).

## 4. The audit rules

| Rule | Checked by |
|---|---|
| AR-1 to AR-7, AR-9, AR-12 | the tests of their rows in the [RTM](../../phase-5/RTM.md) |
| AR-8 numbers and stale words | `poe check-docs`; the figures of results.md are computed again by a test; a search for stale words |
| AR-10 regressions | the whole earlier suite; the proofs of Phases 3 and 4, stub and live, passed again |
| AR-11 order and leftovers | 3,298 unit and contract tests in three random orders; every integration test in a process of its own ([outputs/integration-alone.txt](outputs/integration-alone.txt)); the whole integration suite in two random orders and with each file reversed, after SR-8 was fixed; no container or volume left. **Corrected 2026-12-27:** the integration suite does not pass in every order. At `40df43c` the independent audit saw 127 passed in default order, 126 passed and 1 failed with seed 101 (F11), and 127 passed with seeds 102 and 103 |
| AR-13 documents | the commands of README and CONTRIBUTING, literally, in a fresh clone, with the whole stack, a question, both APIs and the dashboards; not the integration suite and the proofs, which ran in the working copy. It found SR-2 to SR-4 |
| AR-14 claims | results.md names load, computer, noise and what the figures cannot say |

**Do not build (G14, RX):** a search in the code finds no release blocking, no leaderboard and no detector on live events.
