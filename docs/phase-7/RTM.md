# Phase 7 requirements traceability matrix

One row for each requirement. Status: `planned`, `built` (test or proof exists and passes), `open`, or deferred with its target. **No status closes a gate: only the owner does.** Decisions D1 to D18 are P7-D1 to P7-D18 of [PLAN.md](PLAN.md). Synthetic and fixture results say nothing about a model.

## Gates

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| G1 | PHASE_GATES, Phase 7, P7-1 | Each scenario declares: ID and version, detector under test, fault type and severity, injection point and parameters, start/end or affected range, expected behaviour, ground-truth labels, seed and repeat count, and kind (`synthetic`, `fixture`, `live-model`) **Evidence:** scenario files and schema validation | gate | D8, PLAN 4 | planned: schema tests | poe proof-benchmark | fixture | planned | decide after the audit |
| G2 | PHASE_GATES, Phase 7, P7-2 | Scenarios 1-6 (prompt regression, retrieval degradation, weaker model, groundedness regression, token/cost increase, latency increase) and 9 (no-fault control) are implemented; 7, 8, 10 are not (ADR-0003). A deterministic degraded-stub variant is labelled separately from a genuinely weaker local model **Evidence:** scenario list | gate | D10-D13, PLAN 5 | planned: scenario library tests | benchmark report | synthetic, fixture | planned | decide after the audit |
| G3 | PHASE_GATES, Phase 7, P7-3 | The unit of analysis (request, window, or scenario) is defined before metrics are computed; denominators are not mixed **Evidence:** methodology document | gate | D6, D7, methodology 1-3 | planned: unit header of every table | benchmark report | fixture | planned | decide after the audit |
| G4 | PHASE_GATES, Phase 7, P7-4 | Reports give TP, FP, TN, FN, precision, recall, F1, specificity, time-to-detect distribution, alert count per scenario and missed-scenario rate **Evidence:** benchmark report | gate | methodology 1, 6, 7 | planned: metrics against figures computed by hand | benchmark report | synthetic, fixture | planned | decide after the audit |
| G5 | PHASE_GATES, Phase 7, P7-5 | Time-to-detect is measured from an explicit fault-start timestamp to the `created_at` of the first alert attributable to the fault (ADR-0002) **Evidence:** test and report | gate | D3, methodology 5 | planned: time from the declared fault start | poe proof-benchmark | fixture | planned | decide after the audit |
| G6 | PHASE_GATES, Phase 7, P7-6 | Calibration data and held-out benchmark data are separate; thresholds are never tuned on the held-out data **Evidence:** split records, commit order | gate | D16, methodology 9 | planned: split separation and guard | commit order; ledger | fixture | planned | decide after the audit |
| G7 | PHASE_GATES, Phase 7, P7-7 | Seeded runs are repeated; every seed and run is recorded; sample size and uncertainty are reported **Evidence:** report | gate | PREREGISTRATION | planned: every seed and run in the record | benchmark report | synthetic, fixture, live-model | planned | decide after the audit |
| G8 | PHASE_GATES, Phase 7, P7-8 | At least one controlled failure is caught and at least one negative control demonstrates how false alarms are measured **Evidence:** report | gate | PLAN 5 | planned: a fault caught and a quiet control | benchmark report | fixture | planned | decide after the audit |
| G9 | PHASE_GATES, Phase 7, P7-9 | False negatives and false positives are published, not hidden; a deliberately weak detector is reported as weak (test) **Evidence:** report, test | gate | D14, D15 | planned: weak detector reported as weak | benchmark report | synthetic | planned | decide after the audit |
| G10 | PHASE_GATES, Phase 7, P7-10 | Synthetic/stub results are separated from real model-backed results **Evidence:** report structure | gate | methodology 8 | planned: one kind in each table and file | benchmark report | synthetic, fixture, live-model | planned | decide after the audit |
| G11 | PHASE_GATES, Phase 7, P7-11 | The scenario schema and runner need no change to host the Phase 8 scenarios **Evidence:** schema review | gate | D8, PLAN 4 | planned: Phase 8 declarations validate | schema review | fixture | planned | decide after the audit |
| G12 | PHASE_GATES, Phase 7, P7-12 | `driftwatch benchmark run` runs a scenario set and writes the report (F-33); stable exit codes (values TBD, Phase 7) **Evidence:** CLI tests | gate | D17 | planned: exit codes and command | poe proof-benchmark | fixture | planned | decide after the audit |
| G13 | PHASE_GATES, Phase 7 | **Do not build:** leaderboard or superiority claims; ML scenarios. | exclusion | PLAN 1 | planned: search of generated reports; no scenario 7, 8 or 10 in the library | none | fixture | planned | none |

## Roadmap

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| RA1 | ROADMAP, Phase 7 | Scenario ID and version. | roadmap | PLAN 4, 5; methodology | planned: schema tests | benchmark report | synthetic, fixture | planned | none |
| RA2 | ROADMAP, Phase 7 | Detector under test. | roadmap | PLAN 4, 5; methodology | planned: schema tests | benchmark report | synthetic, fixture | planned | none |
| RA3 | ROADMAP, Phase 7 | Fault type and severity. | roadmap | PLAN 4, 5; methodology | planned: schema tests | benchmark report | synthetic, fixture | planned | none |
| RA4 | ROADMAP, Phase 7 | Injection point and parameters. | roadmap | PLAN 4, 5; methodology | planned: schema tests | benchmark report | synthetic, fixture | planned | none |
| RA5 | ROADMAP, Phase 7 | Start/end time or affected request range. | roadmap | PLAN 4, 5; methodology | planned: schema tests | benchmark report | synthetic, fixture | planned | none |
| RA6 | ROADMAP, Phase 7 | Expected detector behavior. | roadmap | PLAN 4, 5; methodology | planned: schema tests | benchmark report | synthetic, fixture | planned | none |
| RA7 | ROADMAP, Phase 7 | Ground-truth labels for affected observations. | roadmap | PLAN 4, 5; methodology | planned: schema tests | benchmark report | synthetic, fixture | planned | none |
| RA8 | ROADMAP, Phase 7 | Random seed and repeat count. | roadmap | PLAN 4, 5; methodology | planned: schema tests | benchmark report | synthetic, fixture | planned | none |
| RA9 | ROADMAP, Phase 7 | Whether the scenario is synthetic, deterministic-fixture-based or real model-backed. | roadmap | PLAN 4, 5; methodology | planned: schema tests | benchmark report | synthetic, fixture | planned | none |
| RB1 | ROADMAP, Phase 7 | **Prompt regression:** remove or weaken grounding/citation instructions. | roadmap | PLAN 4, 5; methodology | planned: scenario library tests | benchmark report | synthetic, fixture | planned | none |
| RB2 | ROADMAP, Phase 7 | **Retrieval degradation:** lower top-k, filter relevant chunks or change retrieval configuration. | roadmap | PLAN 4, 5; methodology | planned: scenario library tests | benchmark report | synthetic, fixture | planned | none |
| RB3 | ROADMAP, Phase 7 | **Weaker model:** compare against a genuinely different smaller/weaker local model where available; separately label any deterministic degraded stub experiment. | roadmap | PLAN 4, 5; methodology | planned: scenario library tests | benchmark report | synthetic, fixture | planned | none |
| RB4 | ROADMAP, Phase 7 | **Groundedness regression:** force unsupported answers in a controlled dataset. | roadmap | PLAN 4, 5; methodology | planned: scenario library tests | benchmark report | synthetic, fixture | planned | none |
| RB5 | ROADMAP, Phase 7 | **Token/cost increase:** inflate prompt/context length or simulate provider-reported usage; no paid calls required. | roadmap | PLAN 4, 5; methodology | planned: scenario library tests | benchmark report | synthetic, fixture | planned | none |
| RB6 | ROADMAP, Phase 7 | **Latency increase:** inject a controlled delay at the adapter boundary. | roadmap | PLAN 4, 5; methodology | planned: scenario library tests | benchmark report | synthetic, fixture | planned | none |
| RB7 | ROADMAP, Phase 7 | **Input distribution shift:** alter a known subset of input features. | roadmap | ADR-0003 | none: moved by ADR-0003 | none | none | deferred: Phase 8 | none |
| RB8 | ROADMAP, Phase 7 | **Benign input shift:** change input distribution without causing quality loss, to test whether the platform overreacts. | roadmap | ADR-0003 | none: moved by ADR-0003 | none | none | deferred: Phase 8 | none |
| RB9 | ROADMAP, Phase 7 | **No-fault control:** run the normal workload to measure false alarms. | roadmap | PLAN 4, 5; methodology | planned: scenario library tests | benchmark report | synthetic, fixture | planned | none |
| RB10 | ROADMAP, Phase 7 | **Missing/delayed labels:** verify the system does not report model-quality conclusions before the labels are available. | roadmap | ADR-0003 | none: moved by ADR-0003 | none | none | deferred: Phase 8 | none |
| RC1 | ROADMAP, Phase 7 | True positives | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC2 | ROADMAP, Phase 7 | False positives | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC3 | ROADMAP, Phase 7 | True negatives | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC4 | ROADMAP, Phase 7 | False negatives | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC5 | ROADMAP, Phase 7 | Precision | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC6 | ROADMAP, Phase 7 | Recall | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC7 | ROADMAP, Phase 7 | F1 | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC8 | ROADMAP, Phase 7 | Specificity | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC9 | ROADMAP, Phase 7 | Time-to-detect (fault start to first valid alert) | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC10 | ROADMAP, Phase 7 | Detection delay distribution | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC11 | ROADMAP, Phase 7 | Alert count per scenario | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RC12 | ROADMAP, Phase 7 | Missed scenario rate | roadmap | PLAN 4, 5; methodology | planned: metric tests | benchmark report | synthetic, fixture | planned | none |
| RD1 | ROADMAP, Phase 7 | Use separate data for threshold calibration and held-out benchmark evaluation. | roadmap | PLAN 4, 5; methodology | planned: hygiene tests | benchmark report | synthetic, fixture | planned | none |
| RD2 | ROADMAP, Phase 7 | Include clean/no-failure control runs. | roadmap | PLAN 4, 5; methodology | planned: hygiene tests | benchmark report | synthetic, fixture | planned | none |
| RD3 | ROADMAP, Phase 7 | Repeat seeded experiments; record every seed and run. | roadmap | PLAN 4, 5; methodology | planned: hygiene tests | benchmark report | synthetic, fixture | planned | none |
| RD4 | ROADMAP, Phase 7 | Report sample size and uncertainty; do not overstate small samples. | roadmap | PLAN 4, 5; methodology | planned: hygiene tests | benchmark report | synthetic, fixture | planned | none |
| RD5 | ROADMAP, Phase 7 | Record detector configuration and software commit. | roadmap | PLAN 4, 5; methodology | planned: hygiene tests | benchmark report | synthetic, fixture | planned | none |
| RD6 | ROADMAP, Phase 7 | Publish both successes and failures. | roadmap | PLAN 4, 5; methodology | planned: hygiene tests | benchmark report | synthetic, fixture | planned | none |
| RD7 | ROADMAP, Phase 7 | Do not tune thresholds on the final held-out benchmark and then present it as unbiased. | roadmap | PLAN 4, 5; methodology | planned: hygiene tests | benchmark report | synthetic, fixture | planned | none |
| RV1 | ROADMAP, Phase 7 | Scenario schema and runner | roadmap | PLAN 4, 5; methodology | planned: deliverable exists and is used by a test | benchmark report | synthetic, fixture | planned | none |
| RV2 | ROADMAP, Phase 7 | Initial failure-scenario library | roadmap | PLAN 4, 5; methodology | planned: deliverable exists and is used by a test | benchmark report | synthetic, fixture | planned | none |
| RV3 | ROADMAP, Phase 7 | Detector benchmark harness | roadmap | PLAN 4, 5; methodology | planned: deliverable exists and is used by a test | benchmark report | synthetic, fixture | planned | none |
| RV4 | ROADMAP, Phase 7 | Results exporter (JSON/CSV/Markdown) | roadmap | PLAN 4, 5; methodology | planned: deliverable exists and is used by a test | benchmark report | synthetic, fixture | planned | none |
| RV5 | ROADMAP, Phase 7 | Confusion matrices and time-to-detect calculations | roadmap | PLAN 4, 5; methodology | planned: deliverable exists and is used by a test | benchmark report | synthetic, fixture | planned | none |
| RV6 | ROADMAP, Phase 7 | Reproducible benchmark report | roadmap | PLAN 4, 5; methodology | planned: deliverable exists and is used by a test | benchmark report | synthetic, fixture | planned | none |
| RK1 | ROADMAP, Phase 7 | Every scenario is reproducible from its recorded configuration. | roadmap | PLAN 4, 5; methodology | planned: acceptance tests | benchmark report | synthetic, fixture | planned | none |
| RK2 | ROADMAP, Phase 7 | At least one controlled failure is caught and at least one negative control demonstrates how false alarms are measured. | roadmap | PLAN 4, 5; methodology | planned: acceptance tests | benchmark report | synthetic, fixture | planned | none |
| RK3 | ROADMAP, Phase 7 | False negatives and false positives are included, not hidden. | roadmap | PLAN 4, 5; methodology | planned: acceptance tests | benchmark report | synthetic, fixture | planned | none |
| RK4 | ROADMAP, Phase 7 | Time-to-detect is measured from an explicit fault start timestamp. | roadmap | PLAN 4, 5; methodology | planned: acceptance tests | benchmark report | synthetic, fixture | planned | none |
| RK5 | ROADMAP, Phase 7 | Synthetic/stub results are clearly separated from real model-backed results. | roadmap | PLAN 4, 5; methodology | planned: acceptance tests | benchmark report | synthetic, fixture | planned | none |
| RK6 | ROADMAP, Phase 7 | The benchmark can report a detector that performs poorly without changing its results to look successful. | roadmap | PLAN 4, 5; methodology | planned: acceptance tests | benchmark report | synthetic, fixture | planned | none |

## Features and decision records

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| F31 | PRODUCT_REQUIREMENTS, F-31 | Failure-injection scenario framework and runner | feature | PLAN 2 to 5 | planned: tests of the gates | benchmark report | synthetic, fixture, live-model | planned | none |
| F32 | PRODUCT_REQUIREMENTS, F-32 | LLM-side failure scenario library (scenarios 1-6 and the no-fault control 9) | feature | PLAN 2 to 5 | planned: tests of the gates | benchmark report | synthetic, fixture, live-model | planned | none |
| F33 | PRODUCT_REQUIREMENTS, F-33 | Detector benchmark metrics (TP/FP/TN/FN, precision, recall, F1, specificity, time-to-detect to first alert) and reports | feature | PLAN 2 to 5 | planned: tests of the gates | benchmark report | synthetic, fixture, live-model | planned | none |
| X1 | ADR-0002, 4 | Time-to-detect is measured from an explicit fault-start timestamp to the `created_at` of the first alert attributable to the injected fault. | decision record | D3 | planned: time from the declared fault start | none | fixture | planned | none |
| X2 | ADR-0002, 2 | Suppression of duplicate alerts with the same fingerprint while one is open, so "alert count per scenario" (Phase 7) is meaningful. | decision record | D2 | planned: alert count of a lasting fault | none | fixture | planned | none |
| X3 | ADR-0003, 2 | Phase 7 keeps scenarios 1-6 (LLM-side faults) and scenario 9 (the no-fault control for the live LLM detectors). | decision record | PLAN 5 | planned: scenario library tests | none | fixture | planned | none |
| X4 | ADR-0003, Migration path | The scenario schema must be generic enough that Phase 8 scenarios do not require a schema change (a Phase 7 acceptance criterion). | decision record | D8 | planned: Phase 8 declarations validate | none | fixture | planned | none |
| X5 | ADR-0005 and P6-R9 | The release gate is used as it is, with its repeats, A/A comparison and intervals (paraphrase). | decision record | PLAN 7 | planned: none: a measurement through the unchanged command | none | fixture | planned | none |
| X6 | ADR-0006 | An unvalidated judge is advisory and decides nothing (paraphrase). | decision record | PLAN 9 | planned: the harness makes no judge | none | fixture | planned | none |
| X7 | ADR-0016, 3 | The v1 CLI is `health`, `eval run` (Phase 5, P5-12), `release check` (Phase 6, P6-8) and `benchmark run` (Phase 7, P7-12). | decision record | D17 | planned: command tests | none | fixture | planned | none |

## Conditions of the owner's prompt

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| O1 | owner's prompt for Phase 7, 1.7 (paraphrase) | Retrieval-level degradation and harmless candidates through the unchanged release check, after a fixture shows that the metric moves; reported exactly. | condition | PLAN 7 | planned: fixture demonstration of the metric | live runs K3 | fixture, live-model | planned | decide on P6-10 |
| C1 | owner's prompt for Phase 7, 1.6 (paraphrase) | The judge is advisory, is not run and its model is not loaded. | condition | PLAN 9 | planned: the harness makes no judge | live record of loaded models | fixture, live-model | planned | none |
| C2 | owner's prompt for Phase 7, 1.6 (paraphrase) | Released files stay byte-identical; no contract change, no endpoint, no edited registry. | condition | D18 | planned: hashes of released files | final check in a fresh clone | fixture | planned | none |
| C3 | owner's prompt for Phase 7, 1.6 (paraphrase) | Every register row that names Phase 7 is assigned. | condition | PLAN 6 | planned: assignment of the register | check-docs | fixture | planned | none |
| C4 | owner's prompt for Phase 7, 1.6 (paraphrase) | No regression of Phases 2 to 6A. | condition | D18 | planned: the earlier suites | earlier proofs | stub | planned | none |
| C5 | owner's prompt for Phase 7, 1.6 (paraphrase) | Drafts, synthetic, fixture and replayed data and every overlap are stated with the result. | condition | PLAN 9 | planned: disclosures in the report | benchmark report | synthetic, fixture, live-model | planned | none |
| C6 | owner's prompt for Phase 7, 1.6 (paraphrase) | AR-1 to AR-26 are binding. | condition | rows below | planned: rows below | self-review | fixture | planned | none |
| C7 | owner's prompt for Phase 7, 1.6 (paraphrase) | Only the owner closes a gate. | condition | this matrix | planned: states of the gates in every document | check-docs | fixture | planned | close or keep open |

## Register rows

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| K1 | PHASE_GATES, section 6 | Benchmark CLI exit-code values (P7-12) | register | D17 | planned: exit codes | none | fixture | planned | none |
| K2 | PHASE_GATES, section 6 | Benchmark repeats, seeds, calibration/held-out split sizes, unit of analysis, severity grid; LLM-side benign-control decision | register | D6, D13, PREREGISTRATION | planned: values of the code against the pre-registration | none | fixture | planned | none |
| K3 | PHASE_GATES, section 6 | P5-F12: The length limit of the judge output can be off by one without a failing test | register | PLAN 6 | planned: output at the limit and one above | none | fixture | planned | none |
| K4 | PHASE_GATES, section 6 | P5-F15: The lexical evaluator needs about 12 s for one case at all limits together | register | PLAN 6 | planned: time of the largest case | none | fixture | planned | none |
| K5 | PHASE_GATES, section 6 | P6-R1: An A/A test with real variance in the answers | register | PLAN 6 | none: deferred | none | fixture | deferred: Phase 11A | none |
| K6 | PHASE_GATES, section 6 | P6-R2: More reviewed questions | register | PLAN 6 | none: a person has to review them | none | fixture | open | review questions |
| K7 | PHASE_GATES, section 6 | P6-R9: P6-10 follow-up | register | PLAN 7 | planned: fixture demonstration of the metric | none | fixture | planned | none |

## Rules from the audits

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| AR-1 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Boundary tests at limit-1, limit, limit+1 through the real interface. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-2 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Error mappings tested with the real exception classes of the libraries. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-3 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Hostile-input timing: bounded at maximum size. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-4 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Every new path, store, report and response has an explicit bound. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-5 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Privacy channel matrix with canaries made at run time. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-6 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Every new setting has a safe default, fails startup closed and never echoes a value. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-7 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Every error mapping and branch is reached through the real path. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-8 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Every number in a document matches the facts source, code or output. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-9 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Procedure and criterion committed before the first run; every run listed. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-10 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Behavioural changes to audited code are listed and tested. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-11 | owner's prompt for Phase 6, part 4, kept by Phase 7 | No leftovers; the whole integration suite passes in three random orders and each test alone. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-12 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Every persisted step has an answer to being killed. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-13 | owner's prompt for Phase 6, part 4, kept by Phase 7 | README, CONTRIBUTING and API examples work from a fresh clone. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-14 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Resource and quality claims state load, duration, machine and noise. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-15 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Every guard of a record is backed by committed, checkable state; its limits are documented. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-16 | owner's prompt for Phase 6, part 4, kept by Phase 7 | The document check covers figures, gate states and the judge status of Phase 6 documents. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-17 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Every threshold comparison has tests on both sides, and a mutation of it is caught. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-18 | owner's prompt for Phase 6, part 4, kept by Phase 7 | No writer of files overwrites anything outside its own output. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-19 | owner's prompt for Phase 6, part 4, kept by Phase 7 | Tests are independent of order and of each other. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-20 | owner's prompt for Phase 6, part 4, kept by Phase 7 | AI-written data, mechanical items, overlaps and shared passages are disclosed with every result. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-21 | owner's prompt for Phase 6A, 1.6 (paraphrase) | New tables follow the pattern of application role and owner role; the application role has only the rights each table needs. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-22 | owner's prompt for Phase 6A, 1.6 (paraphrase) | Every stored record that a decision rests on is covered by a hash over the whole record and verified when it is read. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-23 | owner's prompt for Phase 6A, 1.6 (paraphrase) | Thresholds are checked against the effects they must detect by a sweep before any live run. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-24 | owner's prompt for Phase 6A, 1.6 (paraphrase) | The document check covers the figures, gate states and judge status of Phase 6A; at least 45 false statements in at least 9 categories are all caught. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-25 | owner's prompt for Phase 6A, 1.6 (paraphrase) | The whole unit, contract and integration suites run before every push that changes code, migrations, Compose or schemas. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |
| AR-26 | owner's prompt for Phase 6A, 1.6 (paraphrase) | No live trial of variants; parameters are pre-registered and run once. | rule | PLAN 2, 8 | planned: tests of this rule, named when they exist | self-review | fixture | planned | none |

## Not in scope

| What | Why |
|---|---|
| Scenarios 7, 8 and 10 | ADR-0003: Phase 8 |
| Leaderboard, superiority claims | PHASE_GATES, Phase 7, do not build |
| Screens | Phase 10A |
| New query endpoints | PHASE_GATES, Phase 10A: the UI consumes F-45, F-46 and F-30 |
| Acknowledge, resolve, grouping, cooldown | Phase 9 (ADR-0002) |
| Dataset validation, comparison and report export as commands | F-53, Phase 10B |
| Tuning a detector | owner's prompt for Phase 7, 2.2 |
