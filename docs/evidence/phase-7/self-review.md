# Phase 7: adversarial self-review

**This is the builder's own review (Claude, an AI, which also wrote the code). It is not an independent audit, and nothing of Phase 7 had been independently audited when it was written.** 2027-01-01, machine `home`. An independent audit followed on the same day: READY WITH LIMITATIONS ([completion report](completion-report.md), section 16).

## 1. Findings

| # | Severity | Finding | Outcome |
|---|---|---|---|
| S7-1 | S4 | A scenario title could hold a text-direction character or the signs of a Markdown table, and would have gone into a report like that | Repaired in `127ce51`: letters, digits and plain punctuation only |
| S7-2 | S3 | Eleven mutations of the harness were noticed by no test, among them two that change figures: a window that could not be judged counted as healthy, and a run without a valid record not reported as missing | The code was right. Tests were added; all are caught now |
| S7-3 | S3 | The proof and the live script began before the migration had ended, because Docker Compose does not wait for a one-off service on which nothing depends | Repaired in `9273608`; found by the first run of the proof |
| S7-4 | S3 | The builder pushed a commit whose type check was red, and another before the secret scan had been read. The scan had taken two public hashes for keys, and after the first repair it took a part of one of them for a key too | Repaired twice (P7-D23). Since then both scans of CI run in a clean clone before every push |
| S7-5 | S4 | Whoever renames a scenario in the ledger by hand can use the held-out split again | **Not changed:** `poe check-benchmark` and CI find the edit in the Git history. Nothing on the builder's own computer can prevent it |
| S7-6 | S4 | A scenario may declare a harmful fault of strength 0, which nobody could find | **Not changed:** the file says it openly, and the set is pre-registered |
| S7-7 | S4 | The freeze covers what makes and what judges a run, not the code that writes the tables | **Not changed:** the tables are made again from the stored runs by the document check, and a repaired sentence must not need a new held-out run |
| S7-8 | **S2** | **The first held-out run of the fixture set ended with an error of the harness.** A recorded answer without a duration, in a held-out question only, was not expected. Nothing had been written or shown | Repaired in `bd6f1f1`; the whole calibration was repeated with equal runs, a second freeze was committed, and the set was run once more with its reason in the ledger (P7-D24, [FREEZE-2](../../phase-7/FREEZE-2.md)). A test now reads the input of both splits without running anything |
| S7-9 | S3 | One broken run ended the whole set, although the plan says that the others finish | Repaired in `bd6f1f1`: the run is listed as invalid and repeated once |
| S7-10 | S4 | The README's example left a folder that `git status` showed, so that it could be committed by mistake | Repaired: the folder is ignored |
| S7-11 | S3 | 47 questions of the live session failed because of the injected fault, and no detector has a rule for failed requests | **Not changed:** the detectors belong to Phase 6A. Published, and proposed as row `P7-R5` |

No S1 finding. **S7-8 is the one that matters for trust:** the held-out split of the fixture set was started twice. Why the second start is allowed can be checked in the ledger, in the Git history and in the order of the commits; that nobody saw a figure in between rests on the builder's word and on the fact that the program writes results only at the end.

## 2. Probes

Throwaway scripts outside the repository ([outputs/probes.txt](outputs/probes.txt)).

| Probe | Result |
|---|---|
| 1,600 scenario files with one hostile value each | 1,569 refused with a fixed text, 31 valid, no other error, slowest 15 ms (S7-1) |
| 33 readings of 11 raw files: wrong encoding, 100,000 brackets, a repeated key, 3 MB of blanks | all refused |
| A stored result with one changed character, 2,927 times | all refused |
| 14 places for the output that could do harm | all refused, nothing changed |
| The ledger altered by hand in five ways | four refused at once, the fifth found by the history check (S7-5) |
| The rights of the role that a run uses | it cannot even connect to the user's database; in its own it cannot change or delete an alert |
| The calibration of the fixture set made a third time, in another folder at another commit | 130 of 130 run records have the same hash ([outputs/fresh-clone.txt](outputs/fresh-clone.txt)) |
| A key beside the two hashes that the secret scan lets through | found |

## 3. Faults put in on purpose

- **74 of 85 mutations** caught at first, **85 of 85 mutations** after tests were added (S7-2): 75 in the pure code, guards, traffic and checks, 10 against a real database. Every one is in [outputs/mutations.txt](outputs/mutations.txt), with the test that noticed it.
- **Kill proofs.** With the guard removed, its test fails: second use of the held-out split, its refusal not written down, a changed scenario, engine or split after the freeze, a deleted or changed ledger, an uncommitted ledger, a question in both splits, the hash of a run and of a file, attribution before the declared start, the output folder (three guards), the throwaway databases of another benchmark.
- **70 of 70 statements** that were made false in the documents are noticed, in 18 categories (`test_phase7_statements.py`). A false sentence in words of its own is not noticed.

## 4. The rules AR-1 to AR-26

The tests of each rule are in the [RTM](../../phase-7/RTM.md). What is not a test:

| Rule | Checked by |
|---|---|
| AR-3 time | 1,600 hostile files, slowest 15 ms; a file above its limit is refused before it is parsed |
| AR-5 privacy | the proof: texts, both passwords, folder, computer and user name searched in all files and the output of the command; live runs: completion report, section 9 |
| AR-10 changed behaviour | none of audited code. Proofs of Phases 2 to 6A again in a clone: all passed |
| AR-11, AR-19 order | the whole integration suite in three random orders, and each test alone, twice: 321 of `86dc448` ([list](outputs/integration-alone.txt)) and 322 of the last commit with code or tests ([final-check.txt](outputs/final-check.txt)) |
| AR-13 documents | commands of CONTRIBUTING and README in a fresh clone ([outputs/fresh-clone.txt](outputs/fresh-clone.txt)) |
| AR-14 conditions | memory, load, power, containers and models before and after each live part, in its `session.json` or `conditions.json` |
| AR-21 rights | no new table. The rights of the throwaway role were probed |
| AR-23, AR-26 order | pre-registration `f563443`, calibration `1c16d46`, freeze `8339f6e`, then the held-out split, once; the fixture set twice, with the reason (S7-8). Live: calibration, freeze `406ea8e`, then one session |
| AR-25 whole suites before a push | PROGRESS |

## 5. What this review cannot show

Whether the faults look like those of a real application, whether the harmless change is the one that matters, and what somebody finds who did not write the code.

## 6. Added after the independent audit, 2027-01-01

- **S7-7 was judged too mildly.** The freezes also leave out the code of the detectors, the runner and the planner (B-3). A list of its hashes was made afterwards (P7-D25).
- **S7-11:** the owner decided that an error-rate detector is a phase of its own, Phase 7B (proposed). Until then there is no detector for failed requests.
- **What this review did not see:** that one of the two degraded prompts raises groundedness (B-1), that the report added up kinds (B-2), that the history check of the held-out results had no test that fails without it (B-4), and that no test fixed the size of a fault (B-5).
