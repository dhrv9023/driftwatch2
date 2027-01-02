# DriftWatch: Phase 7 Completion Report

- **Format:** roadmap section 5; evidence fields of PHASE_GATES section 1.1. **Date (UTC):** 2026-12-31 to 2027-01-01.
- **Branch:** `phase-7/implementation`, from `2fc2016`, the end of `phase-6a/implementation`. Not merged, not tagged.
- **Base, a deviation:** Phases 6 and 6A are not merged and not tagged, although the gates ask for it. The owner authorised this on 2026-12-31. **Merge order: Phase 6, then Phase 6A, then Phase 7.**
- **Machines:** `home` (Windows 11, about 15 GB of memory, a GPU with 4 GB) and `ci`. **Kinds:** `synthetic`, `fixture`, `stub` and `live-model`, named per item and never added up.
- **Author:** Claude (AI), which wrote the plan, the values, the code and the tests. **This is not an independent validation.**
- **Gates:** all open. Only the owner closes one.
- **Addendum to the line above, 2027-01-02:** it tells of the day of this report. The owner has since closed nine gates, and P7-2, P7-6 and P7-7 as limited: section 17.

## 1. Verdict

**The benchmark works, and it shows one clear gap.** On recorded and made-up data with known faults, the detectors of Phase 6A found every large increase of latency and tokens and every large loss of support in the answers, without an alert in the runs that had no fault (80 fixture and 80 synthetic runs, and 80 fixture runs with a harmless change). **They missed the two degraded prompts of Phase 6 in all 40 runs of the fixture set**, 20 runs each, and only the first of these prompts lowers groundedness at all (section 16). They mostly miss changes that are smaller than their limits. False alerts: three in the 480 fixture runs with a fault, one in the 200 synthetic runs with a fault. With a live model each fault ran once in each split, and the picture is the same: latency, tokens and wrong passages were found, both prompts were missed. **The release gate called no worse live candidate a regression, so P6-10 stays open.**

**What this does not say:** that the detectors find faults of real operation. Nothing is compared with another product. Every fault here was made by a program, in the data of one model on one laptop.

## 2. What was built

- **Scenario files** with a strict schema, a version and a hash: scenarios 1 to 6 and 9, a harmless change of the mix of questions, and controls. Scenarios 7, 8 and 10 belong to classical models and come in Phase 8 (ADR-0003).
- **A runner that drives the detectors of Phase 6A as they are**, with their own alert store, in throwaway databases whose clock is that of the simulated run.
- **Metrics with intervals**, for windows and for runs apart, and verdicts made from them by a fixed rule.
- **Exports** as JSON, CSV and Markdown, made from a hashed result file and equal byte for byte when made again.
- **A guard of the held-out split:** freeze, ledger, and a check against the Git history in CI.
- **`driftwatch benchmark run` and `benchmark report`** with exit codes of their own ([guide](../../phase-7/benchmark.md)).
- **Live runs** of the sample application with faults at its seams.

No dependency from outside, no image, no model, no table, no endpoint and no error code was added. The event contract is unchanged.

## 3. Stages

| Stage | Commits | CI run | Result |
|---|---|---|---|
| 0, A Recon and documents | `928efc8`, `f563443` | 53044349685 | green |
| B to E Housekeeping, schema, runner, scenarios | `916130a` to `755c787` | 53052308698, then 53056622916 | red (type check), then green |
| F Calibration and freeze | `1c16d46`, `8339f6e`, `755903f` | 53065079561 | green |
| G Held-out | `a626bc5`, `bd6f1f1`, `4ff1ed9`, `64ffaf5`, `35ec1e9` | 53079832831 | green after a repair of the secret scan (53077358460 red) |
| H to J Proof, self-review, report | `f95c327`, `97296b2` | 53095981082 | green |
| K Live | `406ea8e` (freeze), `697d33f` (held-out) | 53110674352 | green for the freeze; the rest: [PROGRESS](../../phase-7/PROGRESS.md) |

## 4. Gate matrix

The states are the owner's decisions of 2027-01-02 (section 17). Before them the builder had stated "evidence ready" for nine gates and "limited" for P7-2, P7-6 and P7-7, which decides no gate. Every limitation and correction stays in its row. Tests of each gate: [RTM](../../phase-7/RTM.md). Files with their hashes: [manifest](MANIFEST.md).

<!-- 7:gates -->
| Gate | State | Evidence |
| --- | --- | --- |
| P7-1 | closed (owner, 2027-01-02) | schema, ten scenario files and the six example declarations; 1,600 hostile files refused or valid |
| P7-2 | closed as limited (owner, 2027-01-02) | scenarios 1 to 6 and 9; 7, 8 and 10 refused. Scenario 3 exists only as a degraded stub, labelled synthetic |
| P7-3 | closed (owner, 2027-01-02) | [methodology](../../benchmark-methodology.md), fixed before the first run; one unit in each table |
| P7-4 | closed (owner, 2027-01-02) | [results](results.md) and the report of each stored run |
| P7-5 | closed (owner, 2027-01-02) | from the declared fault start to `created_at` of the first alert that belongs to the fault |
| P7-6 | closed as limited (owner, 2027-01-02) | split files, freeze and ledger against the Git history. The fixture set was started twice; held out from this phase only. The freezes do not cover the code of detectors, runner and planner; a list of its hashes was made afterwards |
| P7-7 | closed as limited (owner, 2027-01-02) | 20 repeats for each level of recorded and made-up data, every seed and run stored, intervals at 95 %. Live: one run of each fault, no interval |
| P7-8 | closed (owner, 2027-01-02) | faults found; no false alarm in the held-out runs without a fault: 80 fixture and 80 synthetic runs, and 80 fixture runs with a harmless change. Live, three faults found once each, and a quiet half hour |
| P7-9 | closed (owner, 2027-01-02) | missed prompts published: `degraded` 20 of 20 fixture runs, `degraded-2` 20 of 20 fixture runs, and only the first lowers groundedness. Every false alert published: three in fixture runs, one in synthetic runs. Four weak controls called weak |
| P7-10 | closed (owner, 2027-01-02) | one kind in each file and table; fixture, synthetic and live results are never added up; three sums in the report were corrected after the audit |
| P7-11 | closed (owner, 2027-01-02) | [schema review](../../phase-7/schema-review.md), a review on paper with example files; Phase 8 is not built |
| P7-12 | closed (owner, 2027-01-02) | exit codes 0, 3 and 20 to 23, tests of the command and `poe proof-benchmark` |
<!-- /7 -->

## 5. Every stored result

<!-- 7:runs -->
| Result | Kind | Split | Commit | Planned runs | Valid | Invalid | Missing | Hash |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `calibration-fixture-1` | fixture | calibration | `127ce51fa56b` | 130 | 130 | 0 | 0 | `5cbca20257f8` |
| `calibration-fixture-2` | fixture | calibration | `bd6f1f1deb32` | 130 | 130 | 0 | 0 | `60be57f49eda` |
| `calibration-live-1` | live-model | calibration | `7c50ae1f65ea` | 5 | 5 | 0 | 0 | `02dadbe96f85` |
| `calibration-synthetic-1` | synthetic | calibration | `127ce51fa56b` | 55 | 55 | 0 | 0 | `1e03b2f114ed` |
| `calibration-synthetic-2` | synthetic | calibration | `bd6f1f1deb32` | 55 | 55 | 0 | 0 | `d0912a247b39` |
| `held-out-fixture-2` | fixture | held-out | `da5aa74942ed` | 640 | 640 | 0 | 0 | `10991207e822` |
| `held-out-live-1` | live-model | held-out | `406ea8ebe22e` | 6 | 6 | 0 | 0 | `f7fe72aec7b0` |
| `held-out-synthetic-1` | synthetic | held-out | `24b05381ee7a` | 280 | 280 | 0 | 0 | `fbcd4d758024` |
<!-- /7 -->

**Held-out runs and false alerts by kind** (added 2027-01-01). Kinds are never added up:

<!-- 7:by-kind -->
| Kind | Runs without a fault | Runs with a harmless change | Runs with a fault | False alerts in the runs without a fault or with a harmless change | False alerts of a tested detector in runs with a fault | Alerts of another detector in runs with a fault |
| --- | --- | --- | --- | --- | --- | --- |
| fixture | 80 | 80 | 480 | 0 | 1 | 2 |
| synthetic | 80 | 0 | 200 | 0 | 1 | 0 |
| live-model | 1 | 0 | 5 | 0 | 0 | 0 |
<!-- /7 -->

The criterion was fixed in `f563443`, before the first line of the benchmark. Calibration was committed in `1c16d46` and the freeze in `8339f6e`, both before the held-out runs, whose results name the commit they were made at.

**The fixture set was started twice on the held-out split.** The first start ended with an error of the harness after 156 s, before any result was written or shown. After the repair the whole calibration was repeated, with all 130 fixture runs and all 55 synthetic runs equal; then came a second freeze and one repeat ([FREEZE-2](../../phase-7/FREEZE-2.md), [ledger](../../../benchmarks/held-out-ledger.jsonl)).

## 6. Results on the held-out split

All figures, every miss and every false alert: [results.md](results.md).

### Fixture

<!-- 7:verdicts-held-out-fixture -->
| Scenario | Detector | Runs detected at levels meant to be found | Share | Share of false windows without a fault | Verdict |
| --- | --- | --- | --- | --- | --- |
| `prompt-regression@1` | `quality` | 0 of 40 | 0.000 [0.000, 0.088] | 0.000 [0.000, 0.045] | **weak** |
| `groundedness-regression@1` | `quality` | 40 of 40 | 1.000 [0.912, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `token-increase-input@1` | `tokens-input` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `token-increase-output@1` | `tokens-output` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `latency-increase@1` | `latency` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `latency-increase@1` | `control-random` | 38 of 60 | 0.633 [0.499, 0.754] | 0.091 [0.075, 0.107] | **weak** |
| `latency-increase@1` | `control-always` | 60 of 60 | 1.000 [0.940, 1.000] | 1.000 [0.955, 1.000] | **weak** |
| `latency-increase@1` | `control-never` | 0 of 60 | 0.000 [0.000, 0.060] | 0.000 [0.000, 0.045] | **weak** |
| `latency-increase@1` | `control-absurd` | 0 of 60 | 0.000 [0.000, 0.060] | 0.000 [0.000, 0.045] | **weak** |
<!-- /7 -->

The 40 fixture runs of `prompt-regression@1` are two cases (post-hoc, audit finding B-1):

<!-- 7:prompts -->
| Kind | Split | Prompt | Runs found | Exact 95 % interval of the share | Change of groundedness in the recorded answers |
| --- | --- | --- | --- | --- | --- |
| fixture | calibration | `degraded` | 0 of 5 | 0.000 to 0.522 | -0.022 |
| fixture | calibration | `degraded-2` | 0 of 5 | 0.000 to 0.522 | +0.009 |
| fixture | held-out | `degraded` | 0 of 20 | 0.000 to 0.168 | -0.036 |
| fixture | held-out | `degraded-2` | 0 of 20 | 0.000 to 0.168 | +0.073 |
| live-model | calibration | `degraded` | 0 of 1 | none: one run | not stored |
| live-model | calibration | `degraded-2` | 0 of 1 | none: one run | not stored |
| live-model | held-out | `degraded` | 0 of 1 | none: one run | not stored |
| live-model | held-out | `degraded-2` | 0 of 1 | none: one run | not stored |
<!-- /7 -->

### Synthetic

<!-- 7:verdicts-held-out-synthetic -->
| Scenario | Detector | Runs detected at levels meant to be found | Share | Share of false windows without a fault | Verdict |
| --- | --- | --- | --- | --- | --- |
| `retrieval-degradation@1` | `quality` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
| `weaker-model-stub@1` | `quality` | 60 of 60 | 1.000 [0.940, 1.000] | 0.000 [0.000, 0.045] | **meets the bar here** |
<!-- /7 -->

### Live model

**One run of each fault, so these are single events without a share, an interval or a verdict.** Sample application with `qwen2.5:1.5b` on the home laptop, 30 questions a minute, real time.

<!-- 7:levels-held-out-live -->
| Scenario | Level | Meant to be found | Detector | Runs detected | Median time-to-detect | Alerts | False alerts | Windows TP / FP / FN / TN | Windows not judged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `live-no-fault@1` | none | no fault | `latency` | no fault | none | 0 | 0 | 0 / 0 / 0 / 6 | 0 |
| `live-no-fault@1` | none | no fault | `tokens-input` | no fault | none | 0 | 0 | 0 / 0 / 0 / 6 | 0 |
| `live-no-fault@1` | none | no fault | `tokens-output` | no fault | none | 0 | 0 | 0 / 0 / 0 / 6 | 0 |
| `live-no-fault@1` | none | no fault | `quality` | no fault | none | 0 | 0 | 0 / 0 / 0 / 3 | 0 |
| `live-latency-increase@1` | 700 | yes | `latency` | 1 of 1 | 211 s | 1 | 0 | 3 / 0 / 0 / 2 | 0 |
| `live-token-increase@1` | 2 | yes | `tokens-input` | 1 of 1 | 523 s | 1 | 0 | 3 / 0 / 0 / 2 | 0 |
| `live-token-increase@1` | 2 | yes | `tokens-output` | 1 of 1 | 223 s | 1 | 0 | 3 / 0 / 0 / 2 | 0 |
| `live-retrieval-degradation@1` | 1 | yes | `quality` | 1 of 1 | 1062 s | 1 | 0 | 1 / 0 / 0 / 1 | 0 |
| `live-prompt-regression@1` | degraded | yes | `quality` | 0 of 1 | none | 0 | 0 | 0 / 0 / 1 / 1 | 0 |
| `live-prompt-regression@1` | degraded-2 | yes | `quality` | 0 of 1 | none | 0 | 0 | 0 / 0 / 1 / 1 | 0 |
<!-- /7 -->

47 of 6,023 questions failed, always the same question under the same fault, and no detector reported it. Details: [results.md](results.md), section 5.

## 7. The release gate and worse retrieval (O1, P6-10)

<!-- 7:release -->
| Candidate | Release | Run valid | Outcome | Exit code | Reasons |
| --- | --- | --- | --- | --- | --- |
| `r1-one-passage` | `sample-rag@2` | yes | inconclusive | 12 | `interval_too_wide` (quality:answer_relevance:regression), `interval_too_wide` (quality:citation_support:regression), `interval_too_wide` (quality:groundedness_lexical:regression) |
| `r2-one-small-passage` | `sample-rag@3` | yes | inconclusive | 12 | `interval_too_wide` (quality:answer_relevance:regression), `interval_too_wide` (quality:citation_support:regression), `interval_too_wide` (quality:groundedness_lexical:regression) |
| `r3-nothing-found` | `sample-rag@4` | yes | invalid | 11 | `insufficient_sample` (quality:citation_support:regression), `insufficient_sample` (quality:groundedness_lexical:minimum), `insufficient_sample` (quality:groundedness_lexical:regression), `quality_regression` (quality:answer_relevance:regression) |
| `h1-same-content` | `sample-rag-copy@1` | yes | pass | 0 | `within_policy` |
| `h2-five-passages` | `sample-rag@5` | yes | inconclusive | 12 | `interval_too_wide` (quality:citation_support:regression) |
<!-- /7 -->

**Two of four expectations were not met.** One small passage in place of four was expected to be a regression and was inconclusive; five passages were expected to pass and were inconclusive. Nothing found was invalid, as expected, and the same content passed. For the fifth candidate, one passage, nothing was expected. A fixture had shown first which metric moves for which kind of bad retrieval ([results.md](results.md), section 6).

**P6-10 stays open:** the gate let no worse candidate through, but it did not call one a regression. With 40 questions its intervals are wider than the tolerance.

## 8. Tests

<!-- 7:tests -->
| Group | Result | Tree |
| --- | --- | --- |
| Unit | 3,590 passed, 5 skipped (Windows: links, read-only folders, a path case; CI on Linux runs them) | `bd8fbce` |
| Contract | 1,102 passed | `bd8fbce` |
| Integration | 322 passed | `f95c327` |
| Integration, the whole suite in three random orders | 321 passed, three times | `755c787`, `755c787`, `8339f6e` |
| Integration, each test alone | 322 passed | `bd8fbce` |
<!-- /7 -->

The proofs of Phases 2, 3, 4, 5, 6 and 6A were run again in a clone of `755903f`: all passed.

## 9. Privacy

- **No contract, table or channel for content was added.** Scenario files, results, reports and the ledger hold names, versions, hashes, seeds, numbers, states and times. The schemas have no field that takes a question, an answer or a passage.
- **Canary search in `poe proof-benchmark`:** a text put into the user's database, both passwords, and the folder, computer and user name are searched in every file written and in the output of the command. None was found, and a planted one is found.
- **The benchmark cannot read the user's data.** Its role has no right to connect to that database ([probes](outputs/probes.txt), group 6).
- **Secret scan:** clean. Two public hashes are let through by name (P7-D23), and the probe in group 7 measured that this hides nothing else.

## 10. Register rows, and behaviour of audited code that changed

| Row | Outcome |
|---|---|
| Exit codes of the benchmark (P7-12) | done: 20 to 23, and 0 and 3 as before |
| Repeats, seeds, splits, unit, levels, harmless control | done: pre-registration and methodology |
| `P5-F12` | done: a test of both sides of the length limit of the judge's output. The judge did not change |
| `P5-F15` | **deferred to Phase 11A:** the clean repair is in a file that this phase may not touch |
| `P6-R1`, `P6-R2` | deferred, with reasons in [PLAN](../../phase-7/PLAN.md) section 6 |
| `P6-R9` | done: section 7 |

**No file of Phases 6 and 6A changed, and no audited behaviour** ([comparison with the base](outputs/final-check.txt)). Shared files that changed are listed in PLAN section 15.

## 11. DECISIONS FOR OWNER REVIEW

Made under the standing delegation; the values are in the [pre-registration](../../phase-7/PREREGISTRATION.md), marked as delegated.

<!-- 7:decisions -->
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
| P7-D22 | **Who makes a run is looked up by the workload of its scenario** | A branch in the runner: Phase 8 would have to change it (P7-11) | [schema-review.md](../../phase-7/schema-review.md) |
| P7-D23 | **The secret scan lets two values through: the SHA-256 of the configurations `tokens-input` and `tokens-output`**, each known by its first ten digits, because the scan can cut a value in two | A list of files or a pattern to skip: a real key in a result would no longer be found. Other names in the results: the detectors' names belong to Phase 6A. Taking the results out of the history: no history is rewritten | The default rule takes a hash behind a name with "token" for a key. A test compares them with the configurations; any other key in the same place is still reported, which was tried. A key that begins with the same ten digits would be missed: by chance once in 10^12 |
| P7-D24 | **After the harness failed on the held-out split: repair, whole calibration again, a second freeze, and one repeat with a reason.** The result of the synthetic set stays | Running the synthetic set again too: a second look at a split that had worked. Leaving out the prompt `degraded-2`: a configuration would be dropped because it was inconvenient. Filling in a duration: a made-up number | Nothing of the failed run had been shown or stored. The repeated calibration has to equal the first one, run by run; that shows that the repair changed nothing else |
| P7-D18 | **No new dependency, image, table, endpoint, error code or contract change** | A statistics library: the intervals need about 40 lines | |
<!-- /7 -->

## 12. Known limits

- **The data.** Forty questions, one small model, one laptop. Half of the questions are drafts by an AI that nobody reviewed.
- **Held-out means held out from the calibration of this phase.** Phases 6 and 6A knew the recorded answers.
- **Made-up faults start at once and stay.** A slow drift is not tested, and the detectors are not built for it.
- **Groundedness is lexical.** It compares words. An answer that is grounded in the wrong passage looks right.
- **The harmless change is one.** Other harmless changes may cause false alarms (risk R-12 is smaller, not gone).
- **Repeats draw other answers and another start.** They are not other days, models or users, and the intervals cover only what was drawn.
- **Events do not arrive late or in the wrong order here.** Phase 6A tests that; the benchmark does not model it.
- **The guard of the held-out split finds changes and does not prevent them.** It cannot see a run in a private copy.
- **`P7-R7`, added on 2027-01-02.** Known limit; Windows concurrent-benchmark refusal can carry the wrong error; nothing is counted twice; fix needs a pinned-file change; target Phase 7B (proposed).

## 13. NOT RUN and not verified

| What | Why |
|---|---|
| More than one live run of each fault | the budget of time in the pre-registration |
| Scenario 3 with a model that is really weaker | none is installed, and a download was not allowed |
| Slow drift, overlapping faults, late events in the benchmark | outside the schema or the detectors; see section 12 |
| An independent audit of this phase | it was the owner's to order; it took place afterwards, on 2027-01-01 (section 16) |
| How the detectors do with real users | there are none |

## 14. Disclosures

- **The judge took no part.** Its status is ADVISORY: its labels were made by an AI. No claim label and no validation record of the judge was read or used.
- Questions q21 to q40 are drafts by an AI, without a review. Each split has ten of them among its twenty questions.
- Scenario texts, fixture sentences, degraded prompts and this report were written by the AI that wrote the code.
- The recorded answers come from the live runs of Phase 6, and the detectors' limits of Phase 6A were set with them.
- Three pushes of this phase had a red CI run: a type check, and twice a secret scan that took two public hashes for keys ([PROGRESS](../../phase-7/PROGRESS.md)). No secret was in them.

## 15. Proposed rows for the register

| Proposed row | Reason | Target |
|---|---|---|
| `P7-R1` A detector that finds prompt changes of the size seen in Phase 6 | `degraded` missed in 20 of 20 fixture runs: it lowers groundedness by about a fifth of the limit. `degraded-2` raises groundedness and is no loss to find | **deferred to v1.1** (owner decision O3, 2027-01-01) |
| `P7-R2` Scenario 3 with a genuinely weaker local model | none installed | when the owner installs one |
| `P7-R3` Repeats of live runs | one live run per configuration allows no interval | owner decides |
| `P7-R4` `test_s04_redis_restart_under_load[kill]` failed once on the base commit and passed twice | cause not established | Phase 11A |
| `P7-R5` No detector reports a question that always fails: the detectors count failed requests and have no rule for them | 47 failed questions in the live session, no alert | **Phase 7B (proposed)**, after the merges and before Phase 10A (owner decision O2, 2027-01-01) |
| `P7-R6` More questions for the release gate (with `P6-R2`), or another criterion for P6-10 | its intervals are wider than the tolerance with 40 questions | owner decides |

## 16. Addendum, 2027-01-01: after the independent audit

An independent audit of `b262395` gave the verdict READY WITH LIMITATIONS: no S1, no S2. All gates stay open; only the owner closes one. Nothing was measured again. Details: [ADDENDUM-2027-01-01.md](../../phase-7/ADDENDUM-2027-01-01.md).

- **B-1:** "0 of 40" in the fixture runs is 0 of 20 for a prompt that lowers groundedness by 0.036, and 0 of 20 for one that raises it. Only the first half says something about a missed loss.
- **B-2:** sums over fixture and synthetic runs are taken out of sections 1 and 4, and the document check refuses them (P7-D28).
- **B-3:** the freezes do not cover the code of the detectors, the runner and the planner. A list of 63 files with their Git hashes at `406ea8e` was written afterwards, and CI checks it (P7-D25).
- **B-4, B-5:** tests for a forged held-out result, and for the exact size of every injected fault.
- **O2:** there is no detector for failed requests in v1 until a proposed Phase 7B. **O3:** small prompt changes are not detected live; deferred to v1.1. The live detectors catch large faults only, and the release gate, which is the tool for a changed prompt, is underpowered itself.
- The document check was made stronger in Phase 6 (P6-D39 to P6-D41). What it found here, and what was a false alarm: [SUMMARY.md](../fix-close-audit-2027-01/SUMMARY.md).

## 17. Addendum, 2027-01-02: the owner's decisions

Given by the owner after the report of the fixes. Nothing was measured again, and no detector, threshold, frozen or pinned file changed.

- **Closed:** P7-1, P7-3, P7-4, P7-5, P7-8, P7-9, P7-10, P7-11 and P7-12.
- **Closed as limited:** P7-2, because scenario 3 exists only as a deterministic stub; P7-6, because the recorded held-out set was started twice (P7-D24); P7-7, because there is one live run of each fault.
- The corrections B-1 (`degraded-2` did not lower groundedness) and B-2 (figures by kind, no sums) stay in the rows of section 4.
- **`P7-R7` is a known limit**, target Phase 7B (proposed). On Windows a second benchmark that starts at the same moment is refused, sometimes with the wrong error. Nothing was changed for it.
- **P7-D25 to P7-D29 are accepted**, with the list of 63 pinned files. P7-D1 to P7-D24 keep the state they have, and ADR-0024 stays Proposed.
- The branch is not merged and not tagged; both are the owner's.
