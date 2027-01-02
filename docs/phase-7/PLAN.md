# Phase 7 plan: failure injection and detector benchmark

- **Status:** written on 2027-01-01 on `phase-7/implementation`, before any code. Decisions were made by the builder under the owner's standing delegation: **accepted under standing delegation, owner review pending**.
- **Authority:** accepted ADRs, then docs/ROADMAP.md, then docs/PHASE_GATES.md. Where a source is silent, the narrowest reading is taken and listed in section 10.
- **Base:** `phase-6a/implementation` at `2fc2016`, which is **not merged**; the owner authorised this on 2026-12-31. Merge order: Phase 6, Phase 6A, Phase 7.
- **Units, labels, attribution and metrics:** [benchmark-methodology.md](../benchmark-methodology.md). **Every value:** [PREREGISTRATION.md](PREREGISTRATION.md). **Requirements and tests:** [RTM.md](RTM.md).

## 1. Scope

The claim to support: "DriftWatch detects known, injected failures, and here are its misses and false alarms with uncertainty."

Built: scenario schema and runner; scenarios 1 to 6 and 9 and one benign-change control; benchmark harness and metrics; exporter (JSON, CSV, Markdown); `driftwatch benchmark run`; a reproducible report.

**Not built:** scenarios 7, 8 and 10 (ADR-0003); a leaderboard or any comparison with other products; screens; HTTP endpoints; alert lifecycle; tuning of a detector.

## 2. Architecture

```text
scenario files --> schema --> runner (virtual or wall clock)
                                |  workload, changed at the declared injection point
                                v
          throwaway PostgreSQL: request_observations of a benchmark project
                                |
             Runner.cycle() and DetectionStore of Phase 6A, unchanged
                                |  detections, alerts with created_at
                                v
          labels (from the fault window only) + attribution --> metrics
                                |
             run records, each with a hash over all of it --> JSON, CSV, Markdown
```

| Part | Place |
|---|---|
| Schema, labels, attribution, metrics, intervals, report, guard (no database, no network) | new package `packages/benchmark` |
| Runner, injections, throwaway store | `apps/cli`, new module; it is a tool, not a service |
| Scenario files, sets, splits, ledger | new folder `benchmarks/` |

## 3. Delegated decisions

| Id | Decision | Alternative rejected, and why | Consequence; reversal |
|---|---|---|---|
| P7-D1 | **A new package `driftwatch-benchmark` for pure code** | Modules inside the detector package: files of Phase 6A may not change, and a detector must not know its benchmark | One more workspace member, no dependency from outside. Reversal: move files |
| P7-D2 | **The benchmark calls `Runner.cycle()` and `DetectionStore` of Phase 6A as they are** | Calling the pure `evaluate()` in a loop: faster, but it skips sampling in SQL, suppression, `created_at` and the baseline rule, which are what a user gets | Needs PostgreSQL. A test proves that the production functions are the ones called |
| P7-D3 | **One virtual clock for synthetic and fixture runs.** In the throwaway database only, a schema that comes first on the search path of the benchmark's connections holds functions named `clock_timestamp` and `now`. The production statements then read the injected time | Computing `created_at` afterwards: the figure would not come from the alert store. Real time: 80 minutes a run. A clock parameter in the store: a change to a file of Phase 6A | Tried in Stage 0. It depends on the statements naming these functions without a schema; a test fails if that changes |
| P7-D4 | **Every synthetic or fixture run uses a throwaway database that is removed afterwards**, with a project of its own | A benchmark project in the user's database: alerts are append only, so every benchmark would leave rows for ever, and `/v1/alerts` would show them | No clean-up problem and no way into another project's data. A live run uses a stack of its own for the same reason |
| P7-D5 | **Results are files with a hash over the whole record, checked when read. No new table and no migration** | Tables with rights and triggers: nothing queries benchmark results by API in this phase | AR-21 has nothing to apply to. The hash has no key: whoever changes a file and its hash together is found by the Git history only. Reversal: an additive migration later |
| P7-D6 | **Window is the unit of the confusion matrix, scenario run that of time-to-detect and misses** | Request: the detectors judge no single request. Run only: false alarms inside a run would vanish | Methodology sections 1 to 3 |
| P7-D7 | **Straddling windows are not scored, and counted** | Label by the larger part: a window that is 51 % faulty would be a miss when the detector dilutes it, which is known behaviour and not an error | Fewer scored windows; their number is in the report |
| P7-D8 | **Closed registries** for detectors, injection points, label granularities and evidence types; each is extended by adding an entry | Free text: a typing mistake would become a new kind | Phase 8 adds entries, not fields (P7-11) |
| P7-D9 | **Ground truth never reaches the detector's input.** The stored rows carry no scenario id, level or label; the project name is neutral | Marking the rows, which would be easier to join | Labels are joined afterwards by time. Tested |
| P7-D10 | **Scenario 1 replays the recorded answers of the two degraded prompts of Phase 6**, beside made-up levels | Made-up levels only: they would hide that a real prompt regression moved groundedness by less than 0.04, where the detector's limit is 0.20 | Misses are expected there and are published |
| P7-D11 | **Recorded scores are carried by marked fixture text**: an answer with d statements, n of them supported by its passage. The production evaluator scores it again | Handing the score to the detector: it would skip the evaluator. Recorded answers themselves: they were never stored | The text means nothing and is marked as fixture |
| P7-D12 | **Scenario 3 runs as a degraded stub only, labelled `synthetic`** | A larger model called "weaker": it would be false | The live variant is listed as "not run: no weaker model installed" |
| P7-D13 | **One LLM-side benign-change control: a changed mix of the same questions.** Every single answer stays as it was; only how often each question is asked changes. Named `benign-question-mix`; it is not scenario 8 | Stating the gap only: R-12 would stay unmeasured although the data are there. A reworded prompt: in Phase 6 it turned out not to be harmless | An alert there is a false alarm by definition |
| P7-D14 | **Controls run through the same harness:** a random detector with a seed and a fixed rate, one with an absurd threshold, one that always fires and one that never does | Testing the report with made-up numbers only | They are labelled as controls. The absurd threshold is a configuration made in memory; no file of Phase 6A is touched |
| P7-D15 | **The verdict on a detector is text made from its numbers by a fixed rule** | Written by hand: it could flatter | Rule in the pre-registration |
| P7-D16 | **Splits are by question**, with owner-approved and AI-drafted questions in the same share in both, and seeds that do not overlap | By seed only: both splits would draw the same recorded answers | Twenty questions a side. The recorded answers were used in Phases 6 and 6A already; section 9 |
| P7-D17 | **Exit codes:** 0 report written, 20 scenario or configuration refused, 21 run incomplete or invalid, 22 refused by the held-out guard, 23 output place refused; 1 to 3 keep their meaning in the whole command | New numbers for "unexpected error" and "wrong usage" as well: `argparse` itself ends with 2 | Phase 5 has 0 to 6 and Phase 6 has 0, 10, 11, 12. The codes that only the benchmark uses occur nowhere else |
| P7-D19 | **The freeze also covers the scoring:** labels, metrics and intervals, beside the runner, the configurations, the splits and the scenarios | Only what makes a run: a changed metric after a look at the held-out result would be tuning as well | A repair of the scoring after the freeze needs a new freeze and a reason in the ledger |
| P7-D20 | **Options and exit codes of the benchmark are in a module of their own** and not in the command's list of codes | Adding them there: tests of Phases 5 and 6 fix that list and the list of options with a path, and those tests may not change | The benchmark has its own test of both lists |
| P7-D21 | **All live faults of a split share one stack and one baseline and follow each other in blocks.** A healthy window between two faults ends an alert, so each block can raise its own | A stack for each fault: 20 minutes of baseline more for each, beyond the time that there is | The blocks are not independent: a disturbance of the laptop can touch several. No interval is formed over them |
| P7-D22 | **Who makes a run is looked up by the workload of its scenario** | A branch in the runner: Phase 8 would have to change it (P7-11) | [schema-review.md](schema-review.md) |
| P7-D23 | **The secret scan lets two values through: the SHA-256 of the configurations `tokens-input` and `tokens-output`**, each known by its first ten digits, because the scan can cut a value in two | A list of files or a pattern to skip: a real key in a result would no longer be found. Other names in the results: the detectors' names belong to Phase 6A. Taking the results out of the history: no history is rewritten | The default rule takes a hash behind a name with "token" for a key. A test compares them with the configurations; any other key in the same place is still reported, which was tried. A key that begins with the same ten digits would be missed: by chance once in 10^12 |
| P7-D24 | **After the harness failed on the held-out split: repair, whole calibration again, a second freeze, and one repeat with a reason.** The result of the synthetic set stays | Running the synthetic set again too: a second look at a split that had worked. Leaving out the prompt `degraded-2`: a configuration would be dropped because it was inconvenient. Filling in a duration: a made-up number | Nothing of the failed run had been shown or stored. The repeated calibration has to equal the first one, run by run; that shows that the repair changed nothing else |
| P7-D18 | **No new dependency, image, table, endpoint, error code or contract change** | A statistics library: the intervals need about 40 lines | |

## 4. The scenario schema

Strict JSON, format `driftwatch-scenario/1`; unknown fields, repeated keys and values out of range are refused, with the place and never the value.

| Field | Meaning |
|---|---|
| `scenario_id`, `scenario_version` | the pair names one content for ever; the hash is recorded with each run |
| `kind` | `synthetic`, `fixture` or `live-model` |
| `detector_under_test` | an id of the registry |
| `fault` | type, severity levels, or none for a control |
| `injection` | point from the registry, and its parameters |
| `timeline` | baseline, watch time, fault start and end |
| `expected` | which detectors should fire, from which level, judged per window or per run |
| `labels` | granularity `request`, `window`, `feature` or `scenario`, and the rule of derivation |
| `evidence` | types of evidence that a detection may refer to, requests or not |
| `seeds`, `repeats` | recorded with each run |

**P7-11.** Declarations of the six scenario families of P8-5 are kept as examples that are validated by a test and cannot be run: stable baseline, harmful feature shift, benign feature shift, concept drift, data-quality failure, delayed or partial labels.

## 5. The scenarios

| Scenario | Injection point | Kinds | Expected detector |
|---|---|---|---|
| 1 prompt regression | prompt change | fixture, live-model | `quality` |
| 2 retrieval degradation | retrieval change | synthetic, live-model | `quality` |
| 3 weaker model | adapter wrapper (degraded stub) | synthetic | `quality` |
| 4 groundedness regression | dataset transform | fixture | `quality` |
| 5 token increase | usage inflation | fixture, live-model | `tokens-input`, `tokens-output` |
| 6 latency increase | adapter wrapper (delay) | fixture, live-model | `latency` |
| 9 no-fault control | none | fixture, live-model | none |
| benign question mix | dataset transform | fixture | none |

Each fault has levels that the detector is **not** expected to find, so that misses are measured and not avoided.

## 6. Register rows

| Id | Row | Assignment |
|---|---|---|
| K1 | Benchmark CLI exit codes (P7-12) | do now: P7-D17 |
| K2 | Repeats, seeds, split sizes, unit, severity grid, benign control | do now: PREREGISTRATION, P7-D6, P7-D13 |
| K3 | P5-F12, length limit of the judge output untested at its edge | do now, stage B: a test only; the judge does not change |
| K4 | P5-F15, the lexical evaluator needs about 12 s at all limits | defer to Phase 11A, after the merge of Phase 6. The clean repair, splitting each passage into words once for a case, is in `evaluators.py`, which Phase 6 changed and this phase may not touch. A cache outside it would keep captured text in memory after its deletion date |
| K5 | P6-R1, an A/A test with real variance in the answers | defer to Phase 11A: it needs a temperature above 0, which is a change of the sample application and of the gate's protocol |
| K6 | P6-R2, more reviewed questions | defer: a person has to review them. Every result says how many questions are drafts |
| K7 | P6-R9, follow-up of P6-10 | do now: section 7 |

## 7. Follow-up of P6-10 (owner decision O1)

Through `driftwatch release check` with policy v2, unchanged. Retrieval is degraded by the registered retrieval configuration, so no wording changes.

**Known before the runs.** If nothing is retrieved, the application answers with a fixed sentence that nothing was found. The evaluators call this an abstention: `groundedness_lexical` and `citation_support` then do not apply, and the case leaves their average. Each rule needs 30 cases, so **a candidate that retrieves nothing at all is expected to end as `invalid` (exit code 11), not as a regression.** Degrading retrieval for part of the questions, or making the passages poor, can move the metric and keep enough cases.

Order: the movement is shown on fixtures first (AR-23); the candidates come from the pre-registered list; every one that is run is reported. The gate needs 30 cases and the dataset has 40, so a split by question is impossible here: **candidates are chosen and judged on the same questions, and the result is labelled so.**

## 8. Threat model

| Abuse | Answer |
|---|---|
| Tuning on the held-out split | ledger line before the first run, one run per configuration, comparison with the Git history in CI. A private copy cannot be stopped |
| A scenario tells the detector the truth | P7-D9 |
| A stored run or a report changed by hand | whole-record hash checked when read; the Markdown is made from the JSON and compared |
| Runs dropped to improve a figure | the set fixes the list of runs; a missing one makes the result incomplete, exit code 21 |
| Units or kinds mixed | one unit in each table header, one kind in each file; both tested |
| Hostile or oversized scenario | size, depth and count limits before parsing goes further |
| Benchmark data in another project | P7-D4 |
| Clock jump | virtual time only moves forward; a live run with a gap is invalid |
| Poisoned baseline | the baseline is made and declared by the scenario, and its counts are in the record |
| A path that overwrites something | the output guard of Phase 6 for every option that writes |
| Claims of superiority | the report has fixed sentences; a test searches the generated text |

## 9. Overlaps to be stated with every result

- The recorded answers come from the live runs of Phase 6: 40 questions, one model, one laptop. The first of them informed the detectors' limits, and the second their sweep. **Held-out here means held out from this phase's calibration, not unseen by the project.**
- q21 to q40 were drafted by an AI and reviewed by nobody.
- No claim label and no judge record is used. The judge is off; it is ADVISORY.

## 10. Interpretations (R-22)

1. "Detector under test" covers the four detectors of Phase 6A. The release gate is a detector under test for the follow-up of P6-10 only, because it judges a pair of releases and not a window.
2. "Cost increase" is measured as tokens: a local model costs nothing.
3. The roadmap allows a retrieval fault by top-k, filtering or configuration; all three count as a retrieval change.
4. "Benchmark report" is one report for each kind, with an index that forms no totals.


## 11. Limits

A file over a limit is refused with a stable reason and never cut.

| Limit | Value |
|---|---|
| Size of a scenario or set file | 64 KiB |
| Size of a run record or a stored result | 16 MiB |
| Nesting | 8 levels |
| Levels of one fault | 10 |
| Repeats | 100 |
| Seeds in one file | 100 |
| Scenarios in one set | 50 |
| Watch time | 24 hours; the baseline keeps the limits of Phase 6A |
| Requests of one run | 20,000 |
| Length of an id | 64 characters: lower-case letters, digits, hyphens |

## 12. Test plan

| Group | What it proves |
|---|---|
| Unit: schema | every field missing, unknown, repeated, out of range; limits at minus one, at, plus one; hostile and non-ASCII text; CRLF; the six example declarations are valid and refuse to run |
| Unit: labels, attribution, metrics | values computed by hand; fault in the middle of a window, shorter than a window, never; overlapping faults; alerts before the fault only; alerts of another detector; empty denominators |
| Unit: intervals | against published or hand-computed values; same result in two processes and with two hash seeds |
| Unit: records, report | whole-record hash; one byte changed is found; one unit in each table header; kinds never in one table; forbidden words; a weak control is called weak |
| Unit: guards | each option that writes, against an existing file, a dataset, the ledger, evidence, a place outside, read-only, missing, `..`, a symbolic link, a Windows path |
| Integration | production runner and store on the virtual clock; the time of an alert comes from the alert store; other projects unchanged; no truth in the stored rows; killed at each step; PostgreSQL restarted |
| Contract | released files byte for byte; facts and document check of Phase 7 |

Each guard has a kill proof: with the guard removed, its test must fail.

## 13. Privacy: channels to search

The canary matrix of the earlier phases is run with text that is made at run time, with content capture on and off, over: scenario files, run records, JSON, CSV and Markdown exports, the ledger, output and errors of the command, logs of every service, metrics, traces, the detection tables, and files left in the working and temporary folders. Expected everywhere: zero findings, except the content table with capture on.

The program that adds the fault works on the text of answers. It may hold it in memory and write it to the throwaway content table only.

## 14. Failures to inject

| Failure | Expected |
|---|---|
| Process killed during a scenario | no result file; the held-out ledger shows the start; no container left after the next start's check |
| Killed after computing, before storing | the same |
| Killed after storing, before exporting | the export can be made again from the stored runs and is identical |
| PostgreSQL restarted | the run is `invalid`, with its reason, and is repeated once |
| Redis restarted | no effect on a virtual run; a live run goes on or is invalid |
| Ollama down | a live run is refused or invalid; synthetic and fixture runs go on |
| One scenario fails | the others finish; the result says incomplete, exit code 21 |

## 15. Shared files that change

| File | Addition |
|---|---|
| `pyproject.toml`, `uv.lock` | the new workspace member, tasks for the benchmark and its check |
| `apps/cli/pyproject.toml` | packages of this repository and SQLAlchemy, in the version that is locked already |
| `apps/cli/src/driftwatch_cli/main.py` | registers `benchmark`: one import, two calls |
| `scripts/check_docs.py` | the documents, matrix, register, facts and test files of Phase 7 |
| `.gitleaks.toml` | new: two public hashes, nothing else (P7-D23) |
| `.github/workflows/ci.yml` | three steps, `poe check-benchmark`, `poe proof-benchmark` and, since 2027-01-01, `poe check-code-pins` |
| `README.md`, `CONTRIBUTING.md`, `docs/PROJECT_STATUS.md`, `docs/ADR/README.md` | what is new |

**No file of the detector library, its configurations, the runner, the stores, the release gate, the policies, the migrations or their tests changes.** The final check compares them with the base commit.

## 16. Owner decisions 2027-01-01, and delegated decisions after the audit

They change the state of no gate. Owner: **O2**, `P7-R5` becomes a small separate phase, "Phase 7B: error-rate detector (proposed)", after the merges of Phases 6, 6A and 7 and before Phase 10A. **O3**, `P7-R1` is deferred to v1.1.

Delegated, proposed on that day and **accepted by the owner on 2027-01-02** (section 17):

| Id | Decision | Alternative rejected, and why | Consequence; reversal | RTM |
|---|---|---|---|---|
| P7-D25 | **A versioned list of the code that made the held-out results**, `benchmarks/code-pins-1.json`, with a check of its own in CI. It is made from the Git history at the commit of the live session | A new freeze file: a frozen file is never edited, and a freeze made after the run would look like one made before. Only a sentence in the report: nobody would notice a changed detector | A wanted change of these files, for example in Phase 7B, needs the next list with a reason. Reversal: remove list, check and step | FX4 |
| P7-D26 | **The split of the prompts and the totals by kind are generated tables**, made from the stored runs, and a dated addendum names what it corrects | A sentence written by hand: the mistake that it corrects was one. A new run: the held-out split is used up | Results and report show the same tables. Reversal: remove the tables | FX5, FX6 |
| P7-D27 | **The fault sizes stand in the test a second time, as literals**, and are compared with the pre-registration, the scenario files and the code | Reading them from the scenario files: a wrong file would then agree with itself | A new scenario of these sets has to be written down in the test. Reversal: remove the test | FX7 |
| P7-D28 | **A row of a table, too, must name the kind of a number of runs or of false alerts**, in the documents that hold several kinds | Prose only, as P6-D41 had it: one of the three sums stood in the gate matrix | Applies from this branch on. Reversal: one condition in `scripts/statements.py` | FX6 |
| P7-D29 | **The lock of the held-out ledger stays as it is, and its test accepts the refusal that Windows gives** ("permission denied" for a lock that is being deleted). It is accepted on Windows only, and the test still requires that exactly one of 24 starts gets through | Correcting `ledger.py` now: the file is one of the pinned ones, and the fault is on the safe side, because the second start does not begin. Running the test again until it passes: it would hide the cause | On Windows a second start at the same moment can end with an unexpected error and not with the sentence that explains it: register row `P7-R7`. Reversal: remove the branch from the test | FX9 |

## 17. Owner decisions 2027-01-02

| About | Decision |
|---|---|
| Gates | P7-1, P7-3 to P7-5 and P7-8 to P7-12 are closed; P7-2, P7-6 and P7-7 are closed as limited. Table: [PHASE_GATES](../PHASE_GATES.md), section 2 |
| `P7-R7` | A known limit, target Phase 7B (proposed), where pinned files get a new version anyway. Nothing is changed now |
| P7-D25 to P7-D29 | Accepted, with the list of 63 pinned files |

P7-D1 to P7-D24 are not decided by this, and ADR-0024 stays Proposed.
