# Schema review for Phase 8 (gate P7-11)

**Question:** can the scenario schema and the runner host the scenarios of Phase 8 without a change? **Reviewed by the builder on 2027-01-01, not by a second person.**

**Answer.** The schema: yes, for the six families that gate P8-5 names. Each is written as a file in `benchmarks/examples/`, and a test validates it and shows that it is refused as a run. The runner: yes for its order of work, the held-out guard, records, metrics, intervals, exports and exit codes. **Phase 8 has to add code of its own in two places**, both of them tables made for it:

| Place | What Phase 8 adds |
|---|---|
| `registries.py` | sets `runnable` for its detectors, faults, workload, granularities and evidence types, which are listed there already |
| `WORKLOADS` in `benchmark.py` | one function that makes a run from a public dataset and gives back a `RunRecord` |

A test does exactly this with a stand-in for a dataset: `test_workload_of_phase_8_needs_one_entry_and_no_change_of_the_harness`.

## The six families

| Family of P8-5 | Example | Fields that carry it |
|---|---|---|
| stable baseline | `p8-stable-baseline.json` | `fault` is null, `behaviour` is `no_alert` |
| harmful feature shift | `p8-harmful-shift.json` | `fault.harmful` is true, unit `sd`, two detectors under test |
| benign feature shift | `p8-benign-shift.json` | `fault.harmful` is false: every window is then labelled negative, so an alert is a false alarm |
| concept drift | `p8-concept-drift.json` | `judged_per` is `run`, evidence `labels` |
| data-quality failure | `p8-data-quality.json` | a fault with an end, granularity `feature` |
| delayed or partial labels | `p8-delayed-labels.json` | unit `hours`, granularity `scenario` |

## What was looked at

| Need of Phase 8 | In the schema | Finding |
|---|---|---|
| Data of a dataset, not requests | `workload`, `evidence` | a closed list; `requests` need not be among the evidence, so an alert without request ids is possible |
| Labels that come with the data | `labels.rule` = `declared` | can be declared; **nothing here reads such labels**, Phase 8 writes that |
| More than one feature | `granularity` = `feature` | `detectors` names detectors, not features. A record keeps one series of windows for each name, so a detector for each feature needs a name of its own, such as `feature-drift-income` in the registry |
| A long baseline | `baseline_s` up to 7 days | enough for the examples. A dataset without real times needs made-up ones |
| Windows of a day | `length_s` of a series up to 86,400 | enough |
| A fault that ends | `fault_length_s` | present |
| Two faults at once | none | **not possible**, on purpose: attribution would be a guess. Gate P8-5 does not ask for it |

## Risk that stays

The examples were written by the person who wrote the schema, before Phase 8 has a plan. If Phase 8 needs a field that nobody thought of, that is a new version of the format, `driftwatch-scenario/2`; files of version 1 stay valid.
