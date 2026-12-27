# Phase 6 requirements traceability matrix

One row for each requirement. Status: `planned`, `built` (test or proof exists and passes), `open`, `accepted`. **No status closes a gate: only the owner does.** Decisions D1 to D25 are P6-D1 to P6-D25 of [PLAN.md](PLAN.md). Stub and fixture results say nothing about a model.

## Gates

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| G1 | PHASE_GATES, Phase 6, P6-1 | Prompt, model (with digest where available) and retrieval versions are immutable; changes create new versions **Evidence:** tests | gate | D1-D5 | planned: stage C | planned | fixture, stub | planned | none |
| G2 | PHASE_GATES, Phase 6, P6-2 | Paired comparison preserves case pairing; records seeds, dataset hash, evaluator version and runtime **Evidence:** tests | gate | D8, D10, D15 | planned: stage D | planned | fixture, stub | planned | none |
| G3 | PHASE_GATES, Phase 6, P6-3 | Quality, cost and latency rules are independently testable; missing token/cost data follows the explicit policy, not zero **Evidence:** tests | gate | D12, D16, D17 | planned: stage D | planned | fixture, stub | planned | none |
| G4 | PHASE_GATES, Phase 6, P6-4 | The gate fails closed on incomplete, invalid, insufficient-sample, unknown-baseline or unverifiable-metadata runs **Evidence:** tests | gate | PLAN 4, D13 | planned: stage D | planned | fixture, stub | planned | none |
| G5 | PHASE_GATES, Phase 6, P6-5 | **A/A test**: the gate run on a baseline against a repeat of itself does not report a policy regression above the tolerated false-fail rate (tolerance, repeats TBD, Phase 6) **Evidence:** A/A report | gate | D14, PREREGISTRATION 4 | planned: stage I | planned | live-model, fixture | planned | none |
| G6 | PHASE_GATES, Phase 6, P6-6 | **Repeat runs** are used by the gate (N TBD, Phase 6) and recorded **Evidence:** decision artifact | gate | PREREGISTRATION 2 | planned: stage D | planned | fixture, stub | planned | none |
| G7 | PHASE_GATES, Phase 6, P6-7 | **Uncertainty on paired differences** is reported for each gated metric (method and level TBD, Phase 6); resampling seeds are recorded **Evidence:** decision artifact | gate | D11 | planned: stage D | planned | fixture, stub | planned | none |
| G8 | PHASE_GATES, Phase 6, P6-8 | **Exit codes:** `driftwatch release check` returns stable, distinct codes for pass, policy regression, invalid/incomplete and **inconclusive** (codes TBD, Phase 6). Inconclusive is a non-pass outcome **Evidence:** tests, one per code | gate | D18 | planned: stage E | planned | fixture, stub | planned | none |
| G9 | PHASE_GATES, Phase 6, P6-9 | The same saved run yields the same decision under the same policy **Evidence:** repeat-decision test | gate | D20 | planned: stage D | planned | fixture, stub | planned | none |
| G10 | PHASE_GATES, Phase 6, P6-10 | A deliberately degraded prompt fails; a candidate within policy passes **Evidence:** `live-model` run on home; fixture variants in CI | gate | PREREGISTRATION 5 | planned: stage I | planned | live-model, fixture | planned | none |
| G11 | PHASE_GATES, Phase 6, P6-11 | JSON and Markdown decision artifacts contain identifiers, versions, deltas, intervals, thresholds, policy version, reason codes, failed cases, **A/A status and the repeat count** **Evidence:** artifact review | gate | D8, D20 | planned: stage D | planned | fixture, stub | planned | none |
| G12 | PHASE_GATES, Phase 6, P6-12 | CI states clearly whether a gate result came from fixtures or a real model run; an example pipeline file is provided **Evidence:** CI output, example file | gate | PREREGISTRATION 6; ci.yml; examples/release-gate.yml | planned: stage E | planned | fixture, stub | planned | none |
| G13 | PHASE_GATES, Phase 6, P6-13 | Judge-derived metrics are used for gating only if the validation record is passing and matches the judge identity (ADR-0006) **Evidence:** tests | gate | D23 | planned: stage D | planned | fixture, stub | planned | none |
| G14 | PHASE_GATES, Phase 6, P6-14 | **Comparison API (F-46):** returns, for one baseline/candidate comparison, paired deltas, intervals, A/A status, repeat count, advisory-judge status and the gate decision with reason codes; unknown id returns 404; bounded and versioned **Evidence:** API tests | gate | D22 | planned: stage E | planned | fixture, stub | planned | none |
| G15 | PHASE_GATES, Phase 6 | **Do not build:** automatic deployment or rollback, live detectors, UI. | exclusion | PLAN 1 | planned: stage G | planned | fixture | planned | none |

## Roadmap

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| R0 | ROADMAP, Phase 6, objective | compare a candidate prompt or model against a known baseline and fail a release when policy thresholds are breached. | roadmap | PLAN 2 | planned: stage E | planned | fixture | planned | none |
| RA1 | ROADMAP, Phase 6, A. Immutable version registry, item 1 | Register prompt identity, version, content hash, template, parameters and creation metadata. | roadmap | D1, D2, D5, D7 | planned: stage C | planned | fixture | planned | none |
| RA2 | ROADMAP, Phase 6, A. Immutable version registry, item 2 | Register model provider, exact model tag/digest where available, runtime and generation parameters. | roadmap | D5 | planned: stage C | planned | fixture | planned | none |
| RA3 | ROADMAP, Phase 6, A. Immutable version registry, item 3 | Register retrieval configuration and embedding model version. | roadmap | D5 | planned: stage C | planned | fixture | planned | none |
| RA4 | ROADMAP, Phase 6, A. Immutable version registry, item 4 | Never mutate a released version in place; create a new version. | roadmap | D2, D3 | planned: stage C | planned | fixture | planned | none |
| RB1 | ROADMAP, Phase 6, B. Paired evaluation | Run baseline and candidate against the same fixed cases. Preserve case pairing so comparisons are meaningful. | roadmap | D10, D15 | planned: stage D | planned | fixture | planned | none |
| RB2 | ROADMAP, Phase 6, B. Paired evaluation | Record sampling parameters, random seed where supported, model digest, dataset hash, evaluator version and runtime environment. | roadmap | D8 | planned: stage D | planned | fixture | planned | none |
| RC1 | ROADMAP, Phase 6, C. Release policy, item 1 | Minimum quality/groundedness. | roadmap | D12 | planned: stage D | planned | fixture | planned | none |
| RC2 | ROADMAP, Phase 6, C. Release policy, item 2 | Maximum allowed quality regression versus baseline. | roadmap | D12 | planned: stage D | planned | fixture | planned | none |
| RC3 | ROADMAP, Phase 6, C. Release policy, item 3 | Maximum estimated cost per request or per fixed evaluation batch. | roadmap | D17 | planned: stage D | planned | fixture | planned | none |
| RC4 | ROADMAP, Phase 6, C. Release policy, item 4 | Maximum P95 latency regression or absolute latency. | roadmap | D16 | planned: stage D | planned | fixture | planned | none |
| RC5 | ROADMAP, Phase 6, C. Release policy, item 5 | Minimum completed sample count. | roadmap | PREREGISTRATION 2 | planned: stage D | planned | fixture | planned | none |
| RC6 | ROADMAP, Phase 6, C. Release policy, item 6 | Maximum allowed error/incomplete-case rate. | roadmap | PREREGISTRATION 2 | planned: stage D | planned | fixture | planned | none |
| RC7 | ROADMAP, Phase 6, C. Release policy | A gate must fail closed when the evaluation is incomplete, invalid, has insufficient sample size, uses an unknown baseline or cannot verify required metadata. | roadmap | PLAN 4 | planned: stage D | planned | fixture | planned | none |
| RD1 | ROADMAP, Phase 6, D. Decision artifact, item 1 | Baseline and candidate identifiers. | roadmap | D4 | planned: stage D | planned | fixture | planned | none |
| RD2 | ROADMAP, Phase 6, D. Decision artifact, item 2 | Dataset and evaluator versions. | roadmap | D8 | planned: stage D | planned | fixture | planned | none |
| RD3 | ROADMAP, Phase 6, D. Decision artifact, item 3 | Quality metrics and paired deltas. | roadmap | D10 | planned: stage D | planned | fixture | planned | none |
| RD4 | ROADMAP, Phase 6, D. Decision artifact, item 4 | Cost and latency measurements. | roadmap | D16, D17 | planned: stage D | planned | fixture | planned | none |
| RD5 | ROADMAP, Phase 6, D. Decision artifact, item 5 | Thresholds and policy version. | roadmap | D19 | planned: stage D | planned | fixture | planned | none |
| RD6 | ROADMAP, Phase 6, D. Decision artifact, item 6 | Pass/fail decision and reason codes. | roadmap | PLAN 4 | planned: stage D | planned | fixture | planned | none |
| RD7 | ROADMAP, Phase 6, D. Decision artifact, item 7 | Failed cases and evidence links. | roadmap | D8 | planned: stage D | planned | fixture | planned | none |
| RE1 | ROADMAP, Phase 6, E. CI integration, item 1 | Provide a CLI such as `driftwatch release check`. | roadmap | D18 | planned: stage E | planned | fixture | planned | none |
| RE2 | ROADMAP, Phase 6, E. CI integration, item 2 | Return stable exit codes for pass, policy regression and invalid/incomplete run. | roadmap | D18 | planned: stage E | planned | fixture | planned | none |
| RE3 | ROADMAP, Phase 6, E. CI integration, item 3 | GitHub-hosted CI must run unit/contract tests and deterministic gate-engine tests using fixtures. | roadmap | ci.yml | planned: stage E | planned | fixture | planned | none |
| RE4 | ROADMAP, Phase 6, E. CI integration, item 4 | A genuine local-model release evaluation should run on the developer machine or a self-hosted runner with Ollama and the required model installed. Do not pretend a fixture-based GitHub job executed a new model inference. | roadmap | ci.yml; examples/release-gate.yml | planned: stage E | planned | fixture | planned | none |
| RE5 | ROADMAP, Phase 6, E. CI integration, item 5 | Make optional cloud-free-tier adapters non-blocking and never mandatory. | roadmap | none is built; Ollama and the stub only | planned: stage G | planned | fixture | planned | none |

## Accepted ADRs and requirements

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| X1 | ADR-0005, decision 1 | **A/A test.** The release-gate engine must be exercised by comparing a baseline against a repeat of itself. | requirement | D14 | planned: stage I | planned | fixture | planned | none |
| X2 | ADR-0005, decision 2 | Seed, temperature and sampling parameters are recorded per run; where the runtime cannot guarantee determinism, the record says so. | requirement | D8 | planned: stage D | planned | fixture | planned | none |
| X3 | ADR-0005, decision 3 | For each gated metric the report includes the paired difference and an uncertainty interval, using case pairing. Any resampling seed is recorded. | requirement | D11 | planned: stage D | planned | fixture | planned | none |
| X4 | ADR-0006, decision 4 | It cannot block a release; the gate must ignore judge-derived metrics for pass/fail, or treat the policy as requiring deterministic metrics. | requirement | D23 | planned: stage D | planned | fixture | planned | none |
| X5 | ADR-0006, decision 5 | The gate refuses judge metrics without a matching, passing record. | requirement | D23 | planned: stage D | planned | fixture | planned | none |
| X6 | ADR-0016, item 2 (F-46) | One baseline/candidate comparison: paired deltas, intervals, A/A status, repeat count, advisory-judge status, gate decision with reason codes. | requirement | D22 | planned: stage E | planned | fixture | planned | none |
| X7 | ADR-0016, item 3 (F-47) | The v1 CLI is `health`, `eval run`, `release check` and `benchmark run`. | requirement | D6 | planned: stage E | planned | fixture | planned | none |
| X8 | PRODUCT_REQUIREMENTS, criterion 7 | A fixed evaluation set compares a candidate with a baseline and returns a reproducible decision under a versioned policy. | requirement | D20 | planned: stage F | planned | fixture | planned | none |

## Values to be determined and register

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| H1 | PHASE_GATES, section 6 | A/A tolerance and repeats; N repeats; uncertainty method and level; minimum sample; policy thresholds; exit codes | register | PREREGISTRATION | none: values, fixed in PREREGISTRATION before the code | commit order | fixture | built | review the values |
| H2 | PHASE_GATES, section 6 | The labels of the judge validation are made by an AI; until a person labels, the judge is ADVISORY | register | D23: the gate does not rely on it | none: a person has to label | none | fixture | open | label the claims |
| H3 | PHASE_GATES, section 6 | The judge accepted 2 of 15 held-out claims with an added negation; a better prompt or model needs new labelled held-out claims | register | accepted: no judge is used in this phase | none: accepted, see PLAN 6 | none | fixture | accepted | review |
| H4 | PHASE_GATES, section 6 | P5-F5. Pooled figures leave out the claims of a failed case | register | PLAN 6 | `test_the_pooled_figures_hold_the_claims_of_a_failed_case`, `test_the_api_gives_the_same_figures_as_the_record` | outputs/kill-housekeeping.txt | fixture, stub | built | none |
| H5 | PHASE_GATES, section 6 | P5-F6. `eval run --output` overwrites any existing file outside the dataset folder | register | D24 | `test_a_file_that_is_not_a_run_is_never_replaced`, `test_evidence_is_never_replaced_not_even_a_run`, `test_an_earlier_run_is_replaced`, `test_the_output_never_goes_into_the_dataset_folder` | outputs/kill-housekeeping.txt | fixture | built | none |
| H6 | PHASE_GATES, section 6 | P5-F7. Attributes named `authorization`, `cookie`, `secret_id`, `passwords`, `bearer` or `credit_card` are stored as sent | register | PLAN 6 | `test_a_name_whose_value_has_no_shape_is_enough`, `test_a_name_that_only_looks_like_one_keeps_its_value` | outputs/kill-housekeeping.txt | fixture | built | none |
| H7 | PHASE_GATES, section 6 | P5-F10. The threshold of lexical similarity can change from 0.7 to 0.6 without a failing test | register | PLAN 6 | `test_the_share_of_words_that_supports_a_claim`, `test_the_share_of_a_question_that_an_answer_needs`, `test_the_share_of_a_question_that_the_passages_around_need`, `test_the_share_of_an_answer_that_a_sentence_around_needs` | outputs/kill-housekeeping.txt | fixture | built | none |
| H8 | PHASE_GATES, section 6 | P5-F11. The integration suite depends on test order | register | PLAN 6 | `test_s03_worker_killed`, `test_s05_redis_unavailable` | the suite in random orders | stub | built | none |
| H9 | PHASE_GATES, section 6 | P5-F13. A question of stop words only gets answer relevance 1 for any answer | register | PLAN 6 | `test_a_question_of_stop_words_does_not_apply` | outputs/kill-housekeeping.txt | fixture | built | none |
| H10 | PHASE_GATES, section 6 | P5-F14. Some httpx errors are neither mapped nor listed | register | PLAN 6 | `test_every_request_error_of_httpx_has_a_kind`, `test_an_address_that_is_no_url_has_a_kind`, `test_no_class_of_httpx_errors_is_forgotten` | outputs/kill-housekeeping.txt | fixture | built | none |

## Owner conditions

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| C1 | owner's prompt for Phase 6, 1.5 | The judge is advisory. Judge metrics are gated only with a passing record, labelled by a person, for the judge in use; read at every decision. | condition | D23 | planned: stage D | planned | fixture | planned | none |
| C2 | owner's prompt for Phase 6, 1.5 | Contract 1.0 and registry v1 are as at phase-4-complete; contract 1.1 and registry v2 as at the end of Phase 5. No change of the event contract. | condition | D25 | `test_released_files_are_unchanged`, `test_the_released_files_are_those_of_the_tag` | hashes of e73291e for contract 1.1 and registry v2; the tag did not exist yet | fixture | built | tag phase-5-complete |
| C3 | owner's prompt for Phase 6, 1.5 | Every register row for Phase 6 is assigned. | condition | PLAN 6 | `test_the_documents_agree_with_the_code` | PLAN 6 | fixture | built | none |
| C4 | owner's prompt for Phase 6, 1.5 | No regression of Phases 2 to 5. | condition | tests; proofs | planned: stage F | planned | fixture | planned | none |
| C5 | owner's prompt for Phase 6, 1.5 | Results that use q21 to q40 say so. Claim labels and the held-out judge set are never used to tune a policy. | condition | D9; PREREGISTRATION 3 | planned: stage I | planned | fixture | planned | none |
| C6 | owner's prompt for Phase 6, 1.5 | The lessons of the audits, AR-1 to AR-20, are binding. | condition | rows below | planned: stage G | planned | fixture | planned | none |
| C7 | owner's prompt for Phase 6, 1.5 | The owner closes gates. | condition | completion report | planned: stage H | planned | fixture | planned | none |

## Rules from the audits

| Id | Source | Verbatim text | Type | Design element | Test ids | Proof or measurement | Evidence kind | Status | Owner action |
|---|---|---|---|---|---|---|---|---|---|
| AR-1 | owner's prompt for Phase 6, part 4 | Boundary tests at limit-1, limit, limit+1 through the real interface. | rule | tests | planned: stage D | planned | fixture | planned | none |
| AR-2 | owner's prompt for Phase 6, part 4 | Error mappings tested with the real exception classes of the libraries. | rule | tests | planned: stage E | planned | fixture | planned | none |
| AR-3 | owner's prompt for Phase 6, part 4 | Hostile-input timing: bounded at maximum size. | rule | tests | planned: stage G | planned | fixture | planned | none |
| AR-4 | owner's prompt for Phase 6, part 4 | Every new path, store, report and response has an explicit bound. | rule | PLAN 8 | planned: stage D | planned | fixture | planned | none |
| AR-5 | owner's prompt for Phase 6, part 4 | Privacy channel matrix with canaries made at run time. | rule | D7 | planned: stage F | planned | fixture | planned | none |
| AR-6 | owner's prompt for Phase 6, part 4 | Every new setting has a safe default, fails startup closed and never echoes a value. | rule | tests | planned: stage D | planned | fixture | planned | none |
| AR-7 | owner's prompt for Phase 6, part 4 | Every error mapping and branch is reached through the real path. | rule | tests | planned: stage E | planned | fixture | planned | none |
| AR-8 | owner's prompt for Phase 6, part 4 | Every number in a document matches the facts source, code or output. | rule | tests | planned: stage H | planned | fixture | planned | none |
| AR-9 | owner's prompt for Phase 6, part 4 | Procedure and criterion committed before the first run; every run listed. | rule | PREREGISTRATION | planned: stage I | planned | fixture | planned | none |
| AR-10 | owner's prompt for Phase 6, part 4 | Behavioural changes to audited code are listed and tested. | rule | tests | planned: stage H | planned | fixture | planned | none |
| AR-11 | owner's prompt for Phase 6, part 4 | No leftovers; the whole integration suite passes in three random orders and each test alone. | rule | tests | planned: stage F | planned | fixture | planned | none |
| AR-12 | owner's prompt for Phase 6, part 4 | Every persisted step has an answer to being killed. | rule | PLAN 5 | planned: stage F | planned | fixture | planned | none |
| AR-13 | owner's prompt for Phase 6, part 4 | README, CONTRIBUTING and API examples work from a fresh clone. | rule | tests | planned: stage G | planned | fixture | planned | none |
| AR-14 | owner's prompt for Phase 6, part 4 | Resource and quality claims state load, duration, machine and noise. | rule | tests | planned: stage I | planned | fixture | planned | none |
| AR-15 | owner's prompt for Phase 6, part 4 | Every guard of a record is backed by committed, checkable state; its limits are documented. | rule | D21 | planned: stage E | planned | fixture | planned | none |
| AR-16 | owner's prompt for Phase 6, part 4 | The document check covers figures, gate states and the judge status of Phase 6 documents. | rule | tests | planned: stage H | planned | fixture | planned | none |
| AR-17 | owner's prompt for Phase 6, part 4 | Every threshold comparison has tests on both sides, and a mutation of it is caught. | rule | PLAN 7 | planned: stage G | planned | fixture | planned | none |
| AR-18 | owner's prompt for Phase 6, part 4 | No writer of files overwrites anything outside its own output. | rule | D24 | planned: stage B | planned | fixture | planned | none |
| AR-19 | owner's prompt for Phase 6, part 4 | Tests are independent of order and of each other. | rule | tests | planned: stage F | planned | fixture | planned | none |
| AR-20 | owner's prompt for Phase 6, part 4 | AI-written data, mechanical items, overlaps and shared passages are disclosed with every result. | rule | tests | planned: stage I | planned | fixture | planned | none |

## Not in scope

| Item | Source |
|---|---|
| Automatic deployment or rollback | ROADMAP Phase 6, "Do not build"; PHASE_GATES Phase 6 |
| Live detectors, alerts | PHASE_GATES Phase 6 and 6A |
| Screens for comparisons | PHASE_GATES Phase 6 (UI) and Phase 10A |
| Failure injection and detector benchmark | ROADMAP Phase 7 |
| Dataset validation, comparison and report export in the command | ADR-0016 item 3 (v1.2, F-53) |
| A list of comparisons in the API | PHASE_GATES P6-14: "for one baseline/candidate comparison" |
