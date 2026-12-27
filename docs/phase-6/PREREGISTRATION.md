# Phase 6 pre-registration: every value, procedure and criterion

**DELEGATED criterion, owner review pending.** Written on 2026-12-27 and committed before any code of the gate and before any run of it. After the commit nothing here is edited; a correction is a dated addendum, and results made before it keep the old value. **Results are reported exactly as they come out.**

What was known when this was written: the live run of Phase 5 on 15 development questions (`qwen2.5:1.5b`, 3 repeats: `groundedness_lexical` 0.578, `citation_support` 0.422, `answer_relevance` 0.800; 2 of 15 cases varied between repeats), and a P95 of 0.91 s for one answer in Phase 3. **The 15 questions are among the 40 used here**, so the values below are not independent of them. No answer to any other prompt was seen, and no claim label and no item of the judge's held-out set was used.

## 1. The rules

For each rule the point is the measured value and the interval is the two-sided percentile bootstrap interval of section 2.

| Rule | Fails if | Passes if | Otherwise |
|---|---|---|---|
| Quality regression, tolerance m (candidate minus baseline = d) | d < -m **and** the upper end < 0 | the lower end >= -m | inconclusive |
| Quality minimum v (candidate) | the upper end < v | the lower end >= v | inconclusive |
| Cost limit c (candidate) | the lower end > c | the upper end <= c | inconclusive |
| Latency ratio r (P95 candidate / P95 baseline = q) | q > r **and** the lower end > 1 | the upper end <= r | inconclusive |
| Latency limit t (P95 candidate) | the lower end > t | the upper end <= t | inconclusive |

The order of the outcomes is in [PLAN.md](PLAN.md) section 4. Figures are rounded to 9 places before they are compared.

## 2. The values

| Value | Choice | Reason |
|---|---|---|
| Uncertainty method | percentile bootstrap over the paired cases; 10,000 resamples; seed 20261228, recorded | a case is the independent unit; repeats of one case are not |
| Level | 95 %, two-sided | usual; a rule without a true change fails by chance in at most about 2.5 % |
| Repeats per arm (N) | 3 (minimum and default); at most 10 | the runtime is nearly deterministic at temperature 0, so more repeats tell little about quality; they steady the latency |
| Minimum sample | 30 paired cases for each gated metric | below that a percentile interval of a mean is not to be trusted. `reference_correctness` applies to fewer reviewed cases, so it is shown and not gated |
| Highest share of failed answers | 0.05 of the answers of any arm | 6 of 120; more means that the runtime was ill, not the prompt |
| Quality tolerance | 0.15 for `groundedness_lexical`, `citation_support`, `answer_relevance` | with 40 cases and a standard deviation of about 0.35 of the differences the interval is about 0.11 wide on each side: a smaller tolerance could never be shown to hold |
| Quality minimum | 0.30 for `groundedness_lexical` | a floor against a collapse, about half of the known figure |
| Cost limit | 0.01 USD per question | local models cost 0; the rule matters for metered providers |
| Latency | P95 at most 1.5 times the baseline and at most 5,000 ms | 1.5 is the limit of the measurements of Phases 2 to 4; a P95 over 40 questions rests on the longest answers |
| Missing cost | `fail` | fail closed |
| Exit codes | 0 pass, 10 regression, 11 invalid or incomplete, 12 inconclusive | P6-D18 |

They are the content of `release/policies/sample-rag-1.json`, committed with this file.

## 3. Cases

All 40 questions of `datasets/rag`, version 2, SHA-256 `685f7bdf2d6e549da17c9a4fb573f8ad023c633169fc78c55cee106131964874`: q01 to q20 approved by the owner, **q21 to q40 drafted by an AI and not reviewed**. All, because 20 would be fewer than the minimum sample. The judge is off.

## 4. A/A test (P6-5, measurement I1)

- **Trial:** 6 passes of the baseline release, 3 for each side, in the order A B B A A B. "B" is the same release. The policy above decides as if B were a candidate.
- **False fail:** the trial has at least one rule that fails. Inconclusive and invalid trials are counted and shown apart.
- **Number:** 30 trials with passes of their own.
- **Tolerated rate:** 0.10.
- **Criterion**, with the exact (Clopper-Pearson) one-sided 95 % bounds of the rate: **PASS** if the upper bound is at most 0.10; **FAIL** if the lower bound is above 0.10; else **INCONCLUSIVE**. With 30 trials PASS needs 0 false fails (upper bound 0.095).
- The trials share the 40 cases, the machine and the night, so the rate holds for these, not in general.

## 5. Live checks (P6-10, measurements I2 to I4)

| | Prompt | Expected |
|---|---|---|
| Baseline | `release/prompts/baseline.json`: the prompt in use, version 1 | |
| I2 degraded | `release/prompts/degraded.json`: the same without the instructions for grounding (use only the passages; as written in the passages; say if the answer is missing) and for citations | regression, exit code 10 |
| I3 within policy | `release/prompts/reworded.json`: other words, every instruction kept. **Benign by intention, declared before any run** | pass, exit code 0 |

One `driftwatch release check` for each, with 3 repeats and the policy above. The form of the answer still asks for a list of citations, also in I2, so that the model may cite without being told to. If a result is not the expected one, it is reported as it is; prompt, policy and thresholds stay.

I4: the saved runs of I2 and I3 are decided again, twice, in two processes with different `PYTHONHASHSEED`. The decision files must be the same byte for byte.

## 6. When a run is invalid

Judged without looking at any figure of quality or latency:

1. the process ended before the run was complete, or the computer slept (more than 120 s between two answers);
2. Ollama did not answer at the start or stopped during the run;
3. the computer was on battery;
4. a model other than the two of the sample application was loaded by someone during the run;
5. a file of the run could not be written.

An invalid run is listed with its reason and repeated **once**. Any other run counts. An outcome `invalid` of the gate for another reason is a result, not an invalid run.

Machine: `home`, mains power, no container running except what the check needs (PostgreSQL), no other program started by the builder. Recorded: free memory, power, models loaded and their share on the GPU, before and after. Every observation is saved. Order: I1, I2, I3, I4.

## 7. Evidence kinds in CI (P6-12)

Hosted CI has no model. Its gate runs are `fixture` or `stub` and say so in the output of the command, in the artifact and in the summary of the job. The example pipeline for a runner with Ollama is not enabled in this repository.
