# Phase 6A: adversarial self-review

**This is the builder's own review (Claude, an AI, which also wrote the code). It is not an independent audit, and nothing of Phase 6A has been independently audited.** 2026-12-29, machine `home`.

## 1. Findings

| # | Severity | Finding | Outcome |
|---|---|---|---|
| SA-1 | S3 | No test noticed when the second guard against a judge without labels by a person was removed. The first guard, the check of the stored record, refuses such a record already, so nothing was wrong in use | A test was added; the change is caught now |
| SA-2 | S4 | Whoever has the application's database password can **add** a false record: an `ok` that ends an alert early, or a heartbeat. Nothing stored can be changed | **Not changed:** known limit of A6-D20 and A6-D21. A key for the hash would have to lie beside the password |
| SA-3 | S4 | A bad period that is declared as the baseline is followed: the same slowness is `ok` afterwards | **Not changed:** A6-D5. The operator vouches for the period, and its counts are shown |
| SA-4 | S4 | The application image is not built by the test suites. With an old image they fail or, worse, test old code | **Not changed here:** it was so before. CONTRIBUTING says to build first; the image was built from the tested tree before each run named here |
| SA-5 | S3 | No test noticed when the lock between two runners was removed. Unique keys stop the same window twice; without the lock two neighbouring windows stored at the same moment would give two alerts for one condition | The code was right. A test that forces the overlap was added; the change is caught now |

No S1 or S2 finding.

## 2. Probes

Throwaway scripts outside the repository, against a real database ([outputs/probes.txt](outputs/probes.txt)).

| Probe | Result |
|---|---|
| The application role tries 11 ways round its limits: switch the triggers off for its session, become the owner or a superuser, add a trigger, a rule or a function, change through `ON CONFLICT` and `MERGE`, lock rows | all refused (42501). A `GRANT` to itself is accepted with a warning and gives nothing, which was checked |
| Clock jumps: 1 hour and 30 minutes back, 3 days ahead, and back again | one result for each window, no second alert, nothing `ok` where there is no data |
| Project names with quotes, separators, a backslash, other scripts, a trailing blank, another case | a fingerprint of its own for each |
| 19 hostile configurations: NaN, Infinity, 1e999, 5,000 digits, 100,000 levels, repeated and unknown fields, NUL, byte order mark, too large | all refused, each in less than 1 s |
| 6,000 requests in one window of five minutes | capped at 5,000 values, the whole cycle within 3 s |
| 1,500 random queries to the three endpoints | 200, 404 and 422 only |
| Baseline taken from a slow period | SA-3 |
| Added `ok`, faked heartbeat | SA-2 |

A hand-edited alert, reference, baseline and judge record, foreign projects, content reads without capture, two runners at once and the kill of the runner at each step are tests of the repository ([RTM](../../phase-6a/RTM.md)).

## 3. Faults put in on purpose

- Pure code, runner, endpoints: 49 of 50 mutations caught at first, 50 of 50 mutations after a test was added (SA-1).
- Store, migration, rights, against a real database: 29 of 30 mutations caught at first, 30 of 30 mutations after a test was added (SA-5).
- Every single one is in [outputs/mutations.txt](outputs/mutations.txt), with the test that noticed it.
- **53 of 53 statements** that were made false in the documents are noticed, in 10 categories (`test_phase6a_statements.py`). Of the entries, 6 change the locked pre-registration, which is found by its hash alone. A false sentence in words of its own is not noticed.

## 4. The rules AR-1 to AR-26

The tests of each rule are in the [RTM](../../phase-6a/RTM.md), section Rules. What is not a test:

| Rule | Checked by |
|---|---|
| AR-3 time | largest input within its limit in the tests; probe with 6,000 requests |
| AR-5 privacy | the proof: 6 channels searched for a mark that every captured text carries, 0 found, 3,360 in the observations where they belong ([outputs/proof-detection.json](outputs/proof-detection.json)) |
| AR-10 changed behaviour | completion report, section 9; the proofs of Phases 2 to 6 again: all five passed |
| AR-11, AR-19 order | The whole integration suite in three random orders, 310 passed each time. Each of the 48 new integration tests alone; in Stage I each of all 310 alone, and the whole suite in the default order: 310 passed both times. |
| AR-13 documents | The commands of CONTRIBUTING and of README, Run it, literally in a fresh clone ([outputs/fresh-clone.txt](outputs/fresh-clone.txt)) |
| AR-21 rights | rights read from the catalog of the database, and compared with a fixed list |
| AR-23, AR-26 parameters | pre-registration `5943b45`, before the first line of a detector; the sweep was run once |
| AR-25 whole suites before a push | PROGRESS, stages |

## 5. What this review cannot show

Whether the values suit a real application, whether a real fault looks like the made-up one, and what somebody finds who did not write the code.
