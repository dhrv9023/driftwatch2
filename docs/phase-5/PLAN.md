# Phase 5 plan: evaluation engine and human-validated groundedness

- **Status:** written 2026-12-27 on `phase-5/implementation`, before any code. Decisions were made by the builder under the owner's standing delegation. **The owner reviewed and accepted D1 to D24 on 2026-12-27**; P5-D25, made after the audit, waits for review. Also in [ADR-0021](../ADR/0021-phase-5-decisions.md) (accepted).
- **Authority:** CLAUDE.md, accepted ADRs, docs/PHASE_GATES.md, docs/ROADMAP.md. Where a source is silent, the narrowest reading is taken and recorded here.
- **Evidence kinds:** `stub` (stub provider), `fixture` (no model involved), `live-model` (Ollama, home laptop only).
- **Requirements and their tests:** [RTM.md](RTM.md). **Criteria fixed before any run:** [JUDGE-VALIDATION.md](JUDGE-VALIDATION.md), [EVALUATOR-BARS.md](EVALUATOR-BARS.md).

## 1. Scope

First the owner's task: error registry v2 and contract 1.1. Then the evaluation engine: datasets, five evaluators, the claim-level groundedness method, an optional local judge, a runner with a CLI, result tables with a read API, and the validation of the judge against the owner's labels.

| Gate | Demonstrated by |
|---|---|
| P5-1 dataset versioned, hashed, split | schema and hash tests; a changed file is refused |
| P5-2 reproducible | two runs with the same inputs give the same result hash |
| P5-3 independent evaluators, denominators, bars | common contract test; docs/phase-5/evaluation.md (stage E); fixture of EVALUATOR-BARS |
| P5-4 claim-level groundedness | tests of claims, evidence and extraction failures |
| P5-5 repeat runs | tests; seed and sampling parameters in every run record |
| P5-6 minimum committed before scoring | commit order; hash of the held-out file in the record |
| P5-7 judge report | results.md, after the owner's labels |
| P5-8 advisory flag | tests of the result contract, the API and the report |
| P5-9 judge unavailable | judge-off and judge-down tests |
| P5-10 one annotator | text of the report |
| P5-11 judge output checked | tests with malformed output |
| P5-12 `driftwatch health`, `driftwatch eval run` | CLI tests, one per exit code |
| P5-13 annotation guide first | commit order: guide before labels |

**Not in scope:** release blocking and any leaderboard (roadmap Phase 5, "Do not build"); live detectors (PHASE_GATES, Phase 5); the comparison of two runs and the immutable registry (Phase 6); dataset validation and comparison commands in the `driftwatch` CLI (ADR-0016 item 3: v1.2); a web page for labelling (no source asks for one).

## 2. Architecture of the additions

```text
datasets/rag/*  --> packages/evaluations --> run record (JSON file) --> optional: PostgreSQL
                      |  dataset, claims, evaluators, judge, runner          |
apps/cli (driftwatch) -+--> sample application's pipeline, in process        +--> GET /v1/evaluations...
                      +--> ModelProvider (stub or Ollama) for the judge
scripts/ (poe tasks): labelling kit, label check, judge tuning, held-out run
```

- `packages/evaluations` depends on `core` and `providers` only. It does not know the sample application, FastAPI or SQL.
- `apps/cli` joins the parts. It runs the sample application's own pipeline in process, with the vectors in memory, so `eval run` with the stub needs no container.
- Nothing is added to the ingestion path. The API gets two read-only endpoints; it never starts an evaluation (roadmap 2.2).

**What happens to an accepted event (AR-12).** Unchanged: evaluation reads no queue and writes to its own tables. An evaluation run is not an accepted event. If a run is killed, the results written so far stay, the run stays `running`, and every reader counts the missing results as incomplete.

## 3. Delegated decisions

| # | Choice | Rejected, and why | Consequence | Reversal | RTM |
|---|---|---|---|---|---|
| **D1** registry v2 (owner-reviewed 2026-12-27) | New file `contracts/errors/v2.json`: the 17 codes of v1 unchanged in name, status, surface and meaning, plus `not_found` (404), `database_unavailable`, `query_timeout`, `query_busy` (503, retryable). Codes that Phase 2 produces are now marked `active` | Editing v1: released. A second registry for queries only: two sources for one client | The code reads v2; v1 stays for its hash test. This also closes the row about "reserved" codes | cheap until the tag, then never | C1 |
| **D2** answers of the query API (owner-reviewed 2026-12-27) | An error answer gains the list `errors` with the registry code; the field `error` stays with the same name | Removing `error`: breaks a client of Phase 4 | Every error of the API can be read in one way. Additive | cheap before Phase 10A | C1, C4 |
| **D3** contract 1.1, token counts (owner-reviewed 2026-12-27) | Three optional fields: `estimated_input_tokens`, `estimated_output_tokens`, `estimated_total_tokens` | A flag "counts are estimated": a reader that ignores it would take an estimate for a measurement | `input_tokens` keeps its meaning: measured. An estimate beside a measured number of the same kind is refused | after the tag: major version | C1 |
| **D4** contract 1.1, billed cost (owner-reviewed 2026-12-27) | `billed_cost_amount`, decimal text with at most 12 digits before and 12 after the point, and `billed_cost_currency`, three capital letters. Both or neither | A JSON number: read as an inexact float | Query API: state `measured`, basis `provider_billed`. Different currencies are never added | after the tag: major version | C1 |
| **D5** accepted versions (owner-reviewed 2026-12-27) | `1.0` and `1.1`, a fixed list. An event without a version is checked as before, against 1.0. The SDK writes 1.1 only when one of the new fields is used | SDK always 1.1: an older server would refuse every event | A 1.0 reader refuses a 1.1 event with `unsupported_schema_version` or `unknown_field`; documented | cheap | C1, C4 |
| **D6** proof that released files are unchanged (owner-reviewed 2026-12-27) | SHA-256 of both released files pinned in tests, and one comparison with the tag `phase-4-complete` in the evidence | Comparing with the tag in every test run: needs Git history where the tests run | An edit fails in CI on both systems | cheap | C1 |
| **D7** chunking (owner-reviewed 2026-12-27) | Frozen with the id `ck1-` and a hash of algorithm, corpus, size 1,200 and overlap 150. A committed list holds the SHA-256 of every chunk. Every item, label file and run record carries the id | Copying the chunk texts only: a moved id would go unnoticed | Other settings still work for experiments, but a labelled dataset refuses them | after labels exist: all labels are void | C2 |
| **D8** dataset format (owner-reviewed 2026-12-27) | A folder with `dataset.json` (format version, id, version, chunking id, and count, split and SHA-256 of each file) and JSONL files | CSV: no nested fields. A database: not reviewable in Git | The dataset hash is the hash of `dataset.json` with sorted keys | medium | P5-1 |
| **D9** categories (owner-reviewed 2026-12-27) | The four of the roadmap, with the definitions of JUDGE-VALIDATION section 1 | Two categories: the roadmap names four | The binding metrics use `supported` against the rest | after labels exist: relabel | P5-4 |
| **D10** size and split (owner-reviewed 2026-12-27) | 160 items in 40 question sets of 4; 60 development, 100 held-out, split by question | A split by item: the same passages on both sides | About 4 hours for the owner at 1.5 minutes per item | before labelling: cheap | P5-6 |
| **D11** harder questions (owner-reviewed 2026-12-27) | 20 new questions, drafted by the builder, marked `draft` until the owner reviews them. They serve as text for claims and as development cases for retrieval; no held-out **evaluation case** uses their expected documents | None: a register row asks for them | Owner, 2026-12-27: the questions q21 to q40 stay AI-drafted drafts | cheap | C3 |
| **D12** groundedness (owner-reviewed 2026-12-27) | Claims by deterministic splitting. Two evaluators: lexical (always available) and judge (optional). Ratio = supported / all claims that were extracted; a claim without a verdict stays in the denominator | Letting the model split: a second source of errors that no label covers | An answer without a claim gives the state `extraction_failed`, not a score | cheap | P5-4 |
| **D13** result contract (owner-reviewed 2026-12-27) | Each result: evaluator, version, state (`ok`, `incomplete`, `not_applicable`, `extraction_failed`), numerator, denominator, value, `advisory`, details with ids | One score per answer: hides the denominator | There is no combined score and none is called hallucination score | medium | P5-3, P5-8 |
| **D14** text in results (owner-reviewed 2026-12-27) | Claims and answers are model output. Results keep hashes, positions and source ids. **No text at all, also not with the capture allowlist** (narrowed in stage E: no evaluator needs it) | Always storing it: breaks CLAUDE.md. Text for allowlisted projects: a new path for captured content without a reader | A disagreement in the report is shown for the public corpus only | cheap | AR-5 |
| **D15** where results go (owner-reviewed 2026-12-27) | A JSON run record always; PostgreSQL with `--store`. Migration 0005: datasets, cases, runs, results | Only PostgreSQL: the CLI would need the stack | The JSON record is enough for the comparison in Phase 6 | medium | P5-2 |
| **D16** read API (owner-reviewed 2026-12-27) | `GET /v1/evaluations` (at most 100 runs, newest first) and `GET /v1/evaluations/{run_id}` (at most 1,000 results), with token, limits and errors of the query API | A command to start a run over HTTP: long work in the API | Another project's run answers 404 | before Phase 10A: cheap | roadmap deliverable |
| **D17** CLI (owner-reviewed 2026-12-27) | `argparse` from the standard library. Exit codes: 0 good; 1 unexpected error; 2 wrong usage; 3 a needed service is not ready; 4 dataset or settings refused; 5 run finished with incomplete cases; 6 degraded | Click or Typer: a dependency for two commands | The codes are fixed for later phases, which add their own from 10 upwards | expensive once scripts use them | P5-12 |
| **D18** judge (owner-reviewed 2026-12-27) | Behind the evaluator interface, through `ModelProvider`, JSON schema, temperature 0, seed 42, own context size and output limit. Passages and claim are marked as data; text that imitates the marks is escaped | Free text answers: cannot be checked | An injected instruction can still mislead a small model; measured on constructed cases, not excluded | cheap | P5-11 |
| **D19** held-out guard (owner-reviewed 2026-12-27) | The run command checks the pre-registration, the freeze record and all hashes, writes a line to a ledger **before** the first call, and refuses a second run or later tuning unless a reason is given; the reason is logged | Trust in the procedure alone: an audit could not see a second run | The guard stops mistakes, not a person who edits files; Git history shows that | cheap | P5-6 |
| **D20** label storage (owner-reviewed 2026-12-27) | Files in Git: the owner's CSV and the compiled JSONL. No table | A table: labels would exist in two places | Reviewable; the hash is in the freeze record | cheap | C6 |
| **D21** attributes (F3) (owner-reviewed 2026-12-27) | **Redact on intake.** String values of `attributes` are cleaned in the API before the queue write. A value that would become longer than the contract allows is replaced as a whole by `[REDACTED]` | Only documenting it: the leak found by the audit would stay | Changes audited behaviour: an attribute that looks like a secret or an address is no longer stored as sent | cheap | C3 |
| **D22** claims in Git (owner-reviewed 2026-12-27) | The claims of the labelling kit are model output or altered corpus text about a public corpus. They are committed as marked data | Keeping them out of Git: the labels could not be checked by an auditor | At most 160 short texts, scanned for the redaction shapes | cannot be taken back once pushed | 2.4 |
| **D23** intervals (owner-reviewed 2026-12-27) | Lower of Wilson and a bootstrap over questions, standard library only | SciPy: a large dependency for two formulas | Section 5 of JUDGE-VALIDATION | cheap | P5-7 |
| **D24** labels by an AI (owner-reviewed 2026-12-27) | On 2026-12-27 the owner handed the labelling to the builder (an AI model), which replaces condition C6. The labels get a file of their own, `labelled_by` stands in the dataset and the record, and the judge can never be TRUSTED on them | Entering them as the owner's labels: false. Stopping without labels: leaves the judge path untested on real data. Changing ADR-0006 or the roadmap: not delegated | The roadmap's human-labelled set and the gate lines that rest on it stay open | cheap: a person fills `labels.csv` | C6, RD4, RD5 |
| **P5-D25** guard after the audit (F1), 2026-12-27, **owner review pending** | The records of the held-out set are compared with their Git history. The ledger only grows: every version that was ever committed is the beginning of the present one. A raw output never changes or goes away once it is committed. `poe check-held-out`, a CI step and the commands themselves check this. Every freeze gets a line in the ledger; after the held-out run it is refused without a reason, and the refusal gets a line too. The engine works out the status of the judge from `dataset.json` and the raw output, and refuses to start if `judge-validation.json` claims something else | A signed or chained ledger (each line holds the hash of the one before): whoever edits the files can compute the chain again, so it shows nothing that the history does not, and the one existing line would have to be rewritten | Changes are **detected, not prevented**. Not seen: a history that was itself rewritten, a run on a copy outside the repository, calls that bypass the commands. The checks need the whole history, so a shallow clone fails | cheap: the check stands beside the engine; the extra lines in the ledger do no harm | F1, G6 |

**The owner's words about the labels (D24),** 2026-12-27, 20:48 IST (UTC+05:30): "i will label anything later , currently everything has to be ai made i will make chages once the whoe project is made". The labels by a person come later; the register in [PHASE_GATES.md](../PHASE_GATES.md) section 6 has the row.

### 3.1 Settings

| Name | Default | Bounds |
|---|---|---|
| `DRIFTWATCH_JUDGE_MODEL` | `none` | `none` or a model tag; set after the selection |
| `DRIFTWATCH_JUDGE_TIMEOUT_MS` | 120000 | 1,000 to 600,000 |
| `DRIFTWATCH_JUDGE_CONTEXT_TOKENS` | 8192 | 2,048 to 32,768 |
| `DRIFTWATCH_EVAL_MAX_CLAIMS` | 20 | 1 to 100 |

### 3.2 Where the 160 claims come from

For each of the 40 questions the real retrieval gives four passages. Four claims are then chosen with the recorded seed:

| Slot | Source |
|---|---|
| 1, 2 | sentences of the sample application's real answer, which saw the passages |
| 3 | a sentence of the same model's answer **without** passages |
| 4 | in turn: a sentence of slot 1 or 2 with one mechanical change (number, name or negation), or a sentence of another question's answer |

If an answer has too few sentences, a sentence of a retrieved passage and an altered one fill the slots in turn. **Corrected in stage F, before any label or judge run:** the first version filled with unaltered sentences only, which would have left few claims that are not supported; it also offered fragments and the same claim in several sets. Now no claim occurs twice, and a claim from another question comes from the same split. **Disclosed:** the builder read some claims, held-out ones among them, while checking their form. No label was written or suggested, and the judge prompts must not be changed because of what was read there. The source of a claim is not a label: a sentence from a real answer can be wrong, and an altered one can still be right. Only the owner decides.

### 3.3 Bounds (AR-4)

| What | Bound |
|---|---|
| Dataset file | 16 MiB, 10,000 cases, 32 passages per case, 20,000 characters per text |
| Claims per answer | `DRIFTWATCH_EVAL_MAX_CLAIMS`; more is an extraction failure, not a silent cut |
| Repeats | 1 to 20 |
| Judge output | 256 tokens; more than 4,096 characters is malformed |
| Label file | 1 MiB, note at most 500 characters |
| API answers | 100 runs, 1,000 results |

## 4. Threat model

**Assets:** the labels and the untouched held-out set; captured content; the separation of projects. **Actors:** the builder who tunes; a text in the corpus or in an answer; a holder of another project's token; a local process.

| # | Abuse | Mitigation | Test (file) |
|---|---|---|---|
| T1 | A label is changed after the fact | SHA-256 in the freeze record; Git history | `test_labels` |
| T2 | The judge is tuned on held-out items | separate files; the tuning command refuses held-out ids; ledger | `test_heldout_guard` |
| T3 | The held-out set is run until the result fits | ledger line before the first call; second run refused | `test_heldout_guard` |
| T4 | Text in a passage or claim gives the judge orders | marked as data, escaped marks, schema with fixed categories | `test_judge` |
| T5 | Reading another project's results | project from the token; one 404 | `test_evaluation_api` |
| T6 | Claims of a project without capture are stored | D14 | `test_evaluation_store`, `test_runner` |
| T7 | Oversized or hostile dataset, label file or answer | bounds of 3.3; time-bounded tests | `test_dataset`, `test_labels`, `test_claims` |
| T8 | The judge hangs or takes hours | time-out per call; a run counts failures and goes on; three failed calls in a row that say "unavailable" end the judging of that run | `test_runner` |
| T9 | The kit shows the owner hints | no origin, split or verdict in the shown files | `test_labelling_kit` |
| T10 | A path in a dataset file leaves its folder | only plain file names are accepted | `test_dataset` |

**Not prevented:** a person with write access can change files and rewrite local history. Pushed commits and the ledger make that visible, not impossible.

## 5. Dependencies, images, models

**New Python dependencies: none** (limit 6). Statistics, CSV, JSON and argument parsing are in the standard library. **New images: none** (limit 2); the six older digests are refreshed (register row of D24). **New models: none**; the judge candidates are already installed.

## 6. The register rows of Phase 5

| # | Row | Assignment |
|---|---|---|
| E1 | Names of the query errors | **Do now (B):** D1, D2 |
| E2 | Contract gaps: estimated counts, billed cost | **Do now (B):** D3 to D5 |
| E3 | CONTRACT.md calls produced codes reserved (target: next registry version) | **Do now (B):** D1 |
| E4 | Six older image digests | **Do now (C):** compared with the registry on 2026-12-27. Two tags had moved, redis and python; both are refreshed. pgvector, the OpenTelemetry Collector, Jaeger and uv still have the digest in use. pgvector 1.0.0 exists; a new major version needs a decision record, so it is a new register row and not part of this |
| E5 | F3, secrets in attributes | **Do now (C):** D21 |
| E6 | F5, redaction misses | **Do now (C)** |
| E7 | F6, test for SQL NULL in new rows | **Do now (C)** |
| E8 | F7, local-only filter | **Do now (C):** confirm the test with a mutation, then close |
| E9 | F8, Grafana short links | **Accept (tried in C):** Grafana has no switch for them. `GF_SHORT_LINKS_EXPIRE_TIME=0` was tried: a link that nobody opened still worked after 21.5 minutes, as without the setting, so it was not added. A link holds a path inside Grafana and no data, the port is loopback only, and the links go with the container |
| E10 | F9, wording of the Phase 4 plan | **Do now (C):** dated note |
| E11 | F11, `try_it.py` and the left-over volume | **Do now (C)** |
| E12 | F13, document check | **Do now (C)** |
| E13 | Raw samples of throughput and latency | **Do now (C):** in the measurement tooling |
| E14 | B1 to B17: alternative and reversal | **Do now (C):** dated addition to the Phase 4 plan |
| E15 | Harder retrieval questions | **Do now (E):** D11 |
| E16 | `all-minilm` refuses 1,200-character passages (target: when chunking changes) | **Accept (D):** chunking is frozen and the model is not used |
| E17 | Status 503 of the sample application (target: if it recurs) | **Watch:** investigate if it recurs in this phase's runs |
| E18 | No vulnerability scan of the images | **Defer to Phase 11A:** needs a scanner image and its database; belongs to hardening, after the refresh of E4 |
| E19 | Behaviour over days, several API processes | **Defer to Phase 11A:** the load test is there |
| E20 | Grafana in a real browser | **Defer to Phase 10A:** browser tooling arrives with the UI; the owner's attestation stands |
| E21 | Kill proof KD5 not repeated | **Do now (C)** |
| E22 | `content_omitted` in a running stack | **Do now (C)** |
| E23 | Judge metrics, minimums, size, interval; guide; counts | **Do now (A, F, G):** JUDGE-VALIDATION.md |
| E24 | Bars of the deterministic evaluators; CLI framework and exit codes | **Do now (A):** EVALUATOR-BARS.md, D17 |

Rows with the target "next contract version" that the owner did **not** approve for 1.1 stay where they are: NUL in attribute values and the character policy need a tighter rule, which is a major version; fields for top-k, similarity and the embedding model were not part of the approval.

## 7. Behaviour of audited code that changes (AR-10)

- Events of version 1.1 are accepted. Events of version 1.0 are validated exactly as before.
- Error answers of the query API gain `errors`. A cost can be `measured`. A token figure can be `estimated` because the producer said so.
- String attributes are redacted on intake (D21). Redaction finds more shapes (E6).
- Limits, defaults, retry rules, codes of registry v1 and the null rule D25 do not change.

## 8. Measurements

**No Phase 5 gate asks for a resource measurement**, so stage K runs only the final verification. The runs of JUDGE-VALIDATION.md are measurements of accuracy; the memory filter J2 and the time per claim J4 are recorded with raw samples.

## 9. Test plan

| Level | Where | What |
|---|---|---|
| Unit | `tests/unit` | dataset, claims, evaluators and their fixture, judge parsing, statistics, guard, labels, CLI, settings, redaction |
| Contract | `tests/contract` | both contract versions through schema and views, both registries, chunk list, documents against code |
| Integration (Linux CI, stub provider) | `tests/integration` | migrations, mixed versions through API and worker, evaluation store and API, privacy matrix, outages |
| Proof | `proof-evaluation`, `proof-evaluation-live` | every gate end to end |

Kill proofs only for privacy, contract versions and the held-out guard. Two fix loops per issue.

## 10. Risks and limits

- **The judge may fail its minimum** (RISK_REGISTER R-05). That is an accepted outcome: it becomes advisory.
- **Balance is not in the builder's hand.** If the labels give fewer than 30 held-out items in one class, the status is INCONCLUSIVE.
- **Free memory is about 4 GB** with Docker running. Integration tests run one file at a time; judge runs use the model alone except for filter J2.
- **Not verifiable here:** agreement between annotators; other domains; whether the owner read the origin file before labelling.
