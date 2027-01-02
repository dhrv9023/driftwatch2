# The detector benchmark

`driftwatch benchmark run` injects known faults into made-up or recorded traffic, lets the live detectors of Phase 6A look at it, and writes down what they found, what they missed and what they reported wrongly. How it measures: [benchmark-methodology.md](../benchmark-methodology.md). Every value: [PREREGISTRATION.md](PREREGISTRATION.md). What came out: [results.md](../evidence/phase-7/results.md).

**What a result means.** These detectors, with these configurations, found or missed these injected faults in this data on one laptop. It says nothing about faults that nobody injected, and it is no comparison with another product.

## Run it

PostgreSQL has to run (`docker compose up --detach --wait`), and the command needs the passwords of `.env` in its environment, including `DRIFTWATCH_DATABASE_OWNER_PASSWORD`: it makes throwaway databases beside yours and removes them again. **It never opens your own database.** No model is needed.

```text
uv run --locked poe benchmark-fixture --output NEW_FOLDER
uv run --locked poe benchmark-synthetic --output NEW_FOLDER
```

Both use the calibration split. A run simulates 110 minutes in about 10 seconds; `--jobs 4` does four at a time. The folder must not exist or be empty; nothing is ever overwritten.

| File | Content |
|---|---|
| `results.json` | every run: seed, times, state of every window, every alert, with a hash over each run and over the file |
| `report.json`, `report.md` | the figures with intervals, the verdicts, every miss and every false alert |
| `windows.csv`, `runs.csv` | the figures by window and by run |

The exports can be made again from a stored result, byte for byte: `uv run driftwatch benchmark report --result results.json --output NEW_FOLDER`. A result that was edited by hand is refused.

**A poor detector is a result, not an error:** the exit code is then 0.

<!-- 7:exit-codes -->
| Code | Name | Meaning |
| --- | --- | --- |
| 0 | `WRITTEN` | report written, whatever it says of a detector |
| 3 | `NOT_READY` | PostgreSQL cannot be reached, or the throwaway database cannot be made |
| 20 | `SCENARIO_REFUSED` | a scenario, a set, a setting or a stored result was refused |
| 21 | `RUNS_MISSING` | report written, but runs are missing or invalid |
| 22 | `HELD_OUT_REFUSED` | the held-out split must not be used now |
| 23 | `OUTPUT_REFUSED` | the place of the output is not acceptable |
<!-- /7 -->

Codes 1 and 2 are an unexpected error and wrong usage, as in the other commands.

## The held-out split

`--split held_out` works once for each scenario. It needs `benchmarks/freeze.json`, which `scripts/benchmark_freeze.py` writes after the calibration; anything changed since then is refused. A line goes into `benchmarks/held-out-ledger.jsonl` before the first run starts, so an aborted run counts too. A second use needs `--reason`, and an attempt without one is written down as well. `uv run --locked poe check-benchmark` compares ledger, freeze and results with their Git history, also in CI. **It finds changes; it cannot prevent them, and it cannot see a run in a private copy.**

## How a verdict is made

By a fixed rule from the figures; nobody writes it by hand.

<!-- 7:rule -->
| Bar | Value |
| --- | --- |
| Lower bound of the share of runs detected, at least | 0.80 |
| Upper bound of the share of false windows, at most | 0.05 |
<!-- /7 -->

Both hold: "meets the bar here". One of them is missed even at the favourable end of its interval: "weak". Otherwise: "not shown either way". Live runs get no verdict, because each configuration ran once.

## The scenarios

<!-- 7:scenarios -->
| Scenario | Kind | What it does | Injection point | Detectors | Levels (* meant to be found) | Repeats, calibration and held-out |
| --- | --- | --- | --- | --- | --- | --- |
| `prompt-regression@1` | fixture | Recorded answers to a degraded prompt take over | `prompt_change` | `quality` | degraded *, degraded-2 * | 5 and 20 |
| `groundedness-regression@1` | fixture | A share of recorded answers loses its support | `dataset_transform` | `quality` | 0.1, 0.2, 0.3, 0.4, 0.5 *, 0.75 * | 5 and 20 |
| `token-increase-input@1` | fixture | Reported input tokens times a factor | `usage_inflation` | `tokens-input` | 1.1, 1.25, 1.5 *, 2 *, 3 * | 5 and 20 |
| `token-increase-output@1` | fixture | Reported output tokens times a factor | `usage_inflation` | `tokens-output` | 1.1, 1.25, 1.5 *, 2 *, 3 * | 5 and 20 |
| `latency-increase@1` | fixture | Time added to each model call | `adapter_wrapper` | `latency` | 50, 150, 300, 450 *, 700 *, 1400 * | 5 and 20 |
| `no-fault@1` | fixture | Recorded answers without any change | `none` | `latency`, `tokens-input`, `tokens-output`, `quality` | none | 5 and 80 |
| `benign-question-mix@1` | fixture | Half of the questions is asked three times as often | `dataset_transform` | `latency`, `tokens-input`, `tokens-output`, `quality` | 3 | 5 and 80 |
| `retrieval-degradation@1` | synthetic | A share of requests gets passages that do not fit | `retrieval_change` | `quality` | 0.1, 0.25, 0.5 *, 0.75 *, 1 * | 5 and 20 |
| `weaker-model-stub@1` | synthetic | A degraded stub gives a share of answers without support | `adapter_wrapper` | `quality` | 0.1, 0.25, 0.5 *, 0.75 *, 1 * | 5 and 20 |
| `no-fault-synthetic@1` | synthetic | Made-up requests without any change | `none` | `latency`, `tokens-input`, `tokens-output`, `quality` | none | 5 and 80 |
| `live-no-fault@1` | live-model | The sample application without any change | `none` | `latency`, `tokens-input`, `tokens-output`, `quality` | none | 1 and 1 |
| `live-latency-increase@1` | live-model | Time added to each chat call | `adapter_wrapper` | `latency` | 700 * | 1 and 1 |
| `live-token-increase@1` | live-model | The model reports twice the tokens, input and output | `usage_inflation` | `tokens-input`, `tokens-output` | 2 * | 1 and 1 |
| `live-retrieval-degradation@1` | live-model | Each question gets the passages found for the next one | `retrieval_change` | `quality` | 1 * | 1 and 1 |
| `live-prompt-regression@1` | live-model | A degraded prompt of Phase 6 is in use | `prompt_change` | `quality` | degraded *, degraded-2 * | 1 and 1 |
<!-- /7 -->

Scenarios 7, 8 and 10 of the roadmap belong to classical models and come in Phase 8 (ADR-0003). `weaker-model-stub` is a degraded stub, not a weaker model: none is installed.

**Fixture answers.** The numbers of the recorded answers (time, tokens, supported statements) come from the live runs of Phase 6; the texts were never stored. The text in the throwaway database is made up and marked, and the production evaluator finds exactly the recorded score in it.

## Live runs

`scripts/benchmark_live.py` runs the sample application with a local model on the home laptop, with a fault around its model or its store, against a throwaway stack in real time. Hours, Windows only, not a part of CI.

## What it does not do

- One fault at a time. The scenario schema has one fault, so overlapping faults cannot be declared.
- Events do not arrive late or out of order in a virtual run. How the detectors handle that is tested in Phase 6A.
- The detectors are not tuned here, and no result changes them.
- Known limit; Windows concurrent-benchmark refusal can carry the wrong error; nothing is counted twice; fix needs a pinned-file change; target Phase 7B (proposed) (`P7-R7`, 2027-01-02).

## What no live detector of v1 finds

Owner decisions O2 and O3, 2027-01-01.

- **There is no detector for failed requests.** The benchmark counts them, and no rule reacts to them. Phase 7B, an error-rate detector, is proposed and not built.
- **The live detectors catch large faults only. Small prompt changes are not detected live.** This is deferred to v1.1. The release gate is the tool for a changed prompt, and with 40 questions it has little power itself.
- **A miss of `prompt-regression@1` is two cases:** the prompt `degraded` lowers groundedness a little, and `degraded-2` raises it ([addendum](ADDENDUM-2027-01-01.md)).

## Which code made the stored results

`uv run --locked poe check-code-pins` compares the detectors, the runner, the planner and the scenarios with the list in `benchmarks/code-pins-1.json`, also in CI. Whoever changes one of these files on purpose adds the next list with a reason: `python scripts/check_code_pins.py --new "why"` prints it. The stored results then belong to older code, which their own list names.
