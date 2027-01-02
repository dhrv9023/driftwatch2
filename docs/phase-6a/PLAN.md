# Phase 6A plan: live detectors and the basic alert model

- **Status:** written 2026-12-28 on `phase-6a/implementation`, before any code. Decisions were made by the builder under the owner's standing delegation: **accepted under standing delegation, owner review pending**. Also in [ADR-0023](../ADR/0023-phase-6a-decisions.md).
- **Authority:** CLAUDE.md, accepted ADRs, docs/PHASE_GATES.md, docs/ROADMAP.md. Where a source is silent, the narrowest reading is taken and listed in section 11.
- **Base:** `phase-6/implementation` at `2f28df1`, which is **not merged**. This deviates from the rule that a dependency is merged and tagged first; the owner authorised it on 2026-12-28. Merge order: Phase 6 first, then this branch.
- **Evidence kinds:** `stub`, `fixture`, `live-model` (Ollama, home laptop only).
- **Requirements and their tests:** [RTM.md](RTM.md). **Every value fixed before the code that uses it:** [PREREGISTRATION.md](PREREGISTRATION.md).

## 1. Scope

| Gate | Demonstrated by |
|---|---|
| 6A-1 configuration | four files under `packages/detection`, loader tests |
| 6A-2 latency | fixture tests, replay injection, sweep; live run "quiet on real baseline traffic" |
| 6A-3 tokens | the same, with the count of excluded `unknown` tokens |
| 6A-4 sampled quality | tests of sample, evaluator version and advisory judge |
| 6A-5 states | state tests, failure injection |
| 6A-6 no capture, no read | statement test, and a database role that cannot read the column |
| 6A-7 alerts | migration, store and API tests |
| 6A-8 APIs | API tests |
| 6A-9 placement | this plan, ADR-0023, import test |
| 6A-10 staleness | status API, metric, live check |
| 6A-11 Compose | clean-start log |

**Not built:** acknowledge, resolve, reopen, grouping, cooldown, evidence graph, investigation, any screen, alert delivery, ML drift, the Phase 7 scenario schema or runner.

## 2. Architecture

```text
API --> Redis --> worker --> request_observations          (unchanged; knows nothing of detectors)
                                     |  read only
                                     v
        detector runner: due windows --> pure detector --> one transaction:
                                                             detection.detections  (every state)
                                                             detection.alerts      (first of a condition)
                                                             detection.evidence_references
                           every cycle --> detection.heartbeats
                                     |
        GET /v1/alerts, /v1/alerts/{id}, /v1/detectors  <----+
```

| Part | Place |
|---|---|
| Configuration, states, statistics, detectors, replay helper (no database, no network) | `packages/detection` |
| Reading observations, storing and reading detections and alerts | `packages/ingest`, `detection_store.py`; migration 0008 |
| Loop, heartbeat, metrics, health | `apps/detector`, a process of its own |
| APIs and the heartbeat metric | `apps/api`, `alert_routes.py` |

## 3. Delegated decisions

Each: choice; rejected alternative and reason; consequence and reversal; RTM rows.

| Id | Decision | Alternative rejected, and why | Consequence; reversal | RTM |
|---|---|---|---|---|
| A6-D1 | **A package `driftwatch-detection` for pure code and an app `driftwatch-detector` for the process** | One module in the worker: the worker is the ingestion path (6A-9) | Two more workspace members, no new dependency from outside. Reversal: move files | G9 |
| A6-D2 | **The new tables live in a schema of their own, `detection`** | In `public` with a line in `roles.RIGHTS`: that file is under audit in Phase 6 and may not be changed here, and its bootstrap takes every other right in `public` away after each migration | The Phase 6 list of rights stays complete for its schemas; the list for `detection` is in migration 0008 and is tested against the database. Reversal: a migration that moves the tables | G7, AR-21 |
| A6-D3 | **Migration 0008 gives the application role its rights itself**, and makes the role first (without login) if it does not exist; the Phase 6 bootstrap, which runs right after it, finishes the role | A call in `migrations/env.py`: part of the bootstrap under audit | If `DRIFTWATCH_DATABASE_USER` is changed later, the new role has no rights in `detection` and the runner fails visibly. Reversal: after the Phase 6 merge, one line in `roles.py` | AR-21 |
| A6-D4 | **Four states: `ok`, `detected`, `insufficient_data`, `not_evaluable`**, each with a fixed reason code (section 4). `ok` needs enough data on both sides and a finished comparison | A fifth state `error`: a failed evaluation stores nothing and shows as stale, so no reader can take it for a result | A detector that breaks is seen in the status API, not in the list of states | G5 |
| A6-D5 | **The baseline is a reference period that an operator declares** (`poe detector-baseline`): project, start, end. It is stored append-only with a hash; the newest one counts | A rolling period before the window: a slow drift moves the baseline with it, and a fault that lasts becomes the new normal. The first N requests, chosen by the program: nobody decided that they were healthy | Without a declaration every detector says `insufficient_data`, reason `no_baseline`. A poisoned baseline is the operator's risk; its counts and version ids are shown. Reversal: declare another | G1, G2 |
| A6-D6 | **Fixed windows aligned to UTC, step equal to length**, evaluated after a settling time. A window must hold data in most of its fifths | Overlapping windows: consecutive answers share data, so a false alert would be counted more than once | A short fault across two windows is diluted. If ingestion stops in the middle of a window, the result is `insufficient_data` (`uneven_window`), not `ok` | G1, G5 |
| A6-D7 | **A window is evaluated once; again only while its state is not `ok` or `detected` and its data or baseline has changed** (a new revision, at most 10), and only within the look-back time | Never again: after an outage of the worker the late events would never be judged (ARCHITECTURE 5, "detectors recompute"). Always again: results that were published would change | Late events that arrive after an `ok` do not change it. Windows older than the look-back are never evaluated; the gap is visible | G5, W |
| A6-D8 | **The clock is that of the database**, read once per cycle and injectable | The clock of the runner's host: a second clock that can be wrong | Producers with a wrong clock put events into the wrong window; events with more than 5 minutes between `occurred_at` and `received_at` are counted in the evidence | W |
| A6-D9 | **Latency signal: `duration_ms` of `request` events with status `success` or `timeout`.** `error` and `cancelled` are left out and counted | Successes only: when the slowest requests start to time out, the rest looks faster. Errors as well: a quick failure would look like a fast answer | A timeout is a lower limit of the true time; a rank test treats it correctly. The counts by status are in every record | G2 |
| A6-D10 | **Tokens: two detectors, input and output**, on successful `model_invocation` events. **Only measured counts are compared**; `estimated` and `unknown` are left out and counted apart | The sum: output is about one twentieth of it, so a doubled output would vanish. Mixing estimated and measured: a change of the producer's method would look like a change of usage | A producer that only estimates gets `not_evaluable` | G3 |
| A6-D11 | **Method: two conditions together.** The median (tokens, latency) is at least a factor above the baseline's, and a one-sided Mann-Whitney test with tie correction is below its level | A ratio of P95: at the minimum sample it rests on two values. A z-test on means: latencies are skewed. CUSUM: harder to explain, and it needs a model of the noise | A change that touches only the slowest few percent is not detected; P95 is shown for that reason. Only increases are detected | G2, G3 |
| A6-D12 | **Quality signal: `groundedness_lexical` of Phase 5** on a sample of successful requests with captured content: a drop of the mean, and the same rank test. `citation_support` and `answer_relevance` are shown and decide nothing. `retrieval_relevance` and `reference_correctness` need a reference and do not apply to live requests | A combined score: hides which one moved (ADR-0021 D13). Three deciding metrics: three chances of a false alert | Lexical groundedness compares words, not truth. Failed extractions count as 0, as in Phase 5 | G4 |
| A6-D13 | **Sampling by a hash** of a recorded seed and the event id: below the rate it is in, ordered by the hash, up to a cap | Random numbers: another sample at each run. The newest N: depends on the arrival order | Anybody can repeat the sample | G4 |
| A6-D14 | **The judge is off, and in version 1 of the configuration it never decides.** The record of its validation is read again at every evaluation of quality; judge output, if a caller supplies any, is shown with `advisory` true unless the record is passing, by a person, and for exactly this judge | Using a validated judge to detect: there is none, so the path could only be tested, not used | The runner builds no judge and loads no model. Reversal: a new configuration version | C1 |
| A6-D15 | **Configuration: strict JSON files inside the package**, one per detector: unknown fields, repeated keys and values out of range stop the start. The same id and version with another content is refused once a detection used it | Settings by environment: a threshold without a version. A folder given by path: could change without a trace | A new value needs a new version and a new image | G1 |
| A6-D16 | **Severity `warning` or `critical`**, by the size of the change only | More levels: nothing in this version would act differently | The severity of an alert is that of its first window and does not change | G7 |
| A6-D17 | **Fingerprint: SHA-256 over project, detector id, detector version, hash of the configuration, window length, baseline id and direction** | With the time of the window: nothing would ever be suppressed. With the severity: a growing fault would give a second alert | A new baseline or version gives a new fingerprint | G7 |
| A6-D18 | **An alert is open until a later window of the same detector, version and baseline is `ok`.** While it is open, a further `detected` window is stored and points to it, and gives no alert. `insufficient_data` and `not_evaluable` do not end it | A fixed time span: the same fault would give alerts in a rhythm. Until somebody resolves it: that is Phase 9 | A condition that comes and goes gives an alert each time (no cooldown). "Open" is computed, never stored: there is no transition to record | G7 |
| A6-D19 | **Detection, alert and references are written in one transaction** under a lock for the project and detector; unique keys are the second line of defence | Two steps: a kill between them loses an alert or doubles it | Two runners at once are harmless | G7, AR-12 |
| A6-D20 | **Every record is stored as canonical JSON with a SHA-256 over all of it**, checked by the database at writing and by the reader at reading, together with the columns beside it. A record that does not fit is shown as `integrity: failed` without its contents | Trusting the columns | The hash has no key: the owner of the database can write a record and its hash anew (as in Phase 6, P6-R7) | AR-22 |
| A6-D21 | **Append only:** the application role may SELECT and INSERT in the record tables, never UPDATE or DELETE; triggers that always fire stop the owner's mistakes too. **The heartbeat is one row that the role may update**, in named columns | A heartbeat per row: a table that only grows | A stolen application password can fake a heartbeat or add a detection, not change one | AR-21, G10 |
| A6-D22 | **Typed references:** `request`, `trace`, `prompt_version`, `model_version`, `retrieval_version`, `detector_evidence`. The list is closed in code and in a CHECK; Phase 8 widens both. At most 20 requests, 20 traces and 10 of each version | A free type: a reader could not know what an id means | The 20 requests are the most extreme ones of the window | G7 |
| A6-D23 | **APIs: `GET /v1/alerts`, `GET /v1/alerts/{alert_id}`, `GET /v1/detectors`.** Rules of the query API: token, bounded, `no-store`, the codes of registry v2. The list goes by pages with a cursor | Staleness as a field of the alert list: an empty list is what a reader sees when the runner is dead, so it deserves an answer of its own | No new error code and no new registry file. The alert routes have a rate budget of their own, of the same size | G8, G10 |
| A6-D24 | **Staleness in two places:** the status API and the metric `driftwatch_detector_heartbeat_age_seconds` **of the API**, not only a metric of the runner | A metric of the runner alone: it disappears together with the runner | Prometheus already reads the API, so nothing there changes. No alert rule is added: nobody receives them (J3) | G10 |
| A6-D25 | **The runner is a service of its own, `detector`**, from the same image. It gets no Redis password and publishes its port on loopback only | A thread in the worker or the API: in the ingestion path, and an evaluation could slow it down | One more container. Its Compose profile is decided by measurement | G9, G11 |
| A6-D26 | **Projects: those with a token in the settings and those with a declared baseline**, at most 100 | All rows of `projects`: any producer without authentication could add work. Only those with recent events: a project whose ingestion died would disappear instead of being shown | A project without events is `insufficient_data` | G5 |
| A6-D27 | **Replay injection of its own:** a pure helper that repeats recorded observations with durations, token counts or a share of scores changed by a factor, with a recorded seed | The Phase 7 scenario schema: forbidden by ADR-0016 item 6 | It is a test helper; nothing in the runner calls it | G2, G3 |
| A6-D28 | **No new dependency, image, error code, registry file or contract change** | A statistics library: the rank test is 30 lines | | C2 |

## 4. The states and their reasons

Checked in this order; the first that holds is the answer.

| State | Reason | When |
|---|---|---|
| `not_evaluable` | `capture_off` | quality only: the project is not on the capture allowlist. No content is read |
| `insufficient_data` | `no_events` | no event of the signal in the window: no traffic, ingestion stopped, Redis or the worker down |
| `not_evaluable` | `nothing_measured` | events are there, and none has the value: all tokens unknown or estimated, no durations, no captured content |
| `insufficient_data` | `no_baseline` | none was declared |
| `insufficient_data` | `baseline_overlaps_window` | every declared one ends after the window starts |
| `insufficient_data` | `window_too_small` | fewer values than the minimum |
| `insufficient_data` | `uneven_window` | values in too few fifths of the window: it stopped or began in the middle |
| `insufficient_data` | `baseline_too_small` | fewer values than the minimum |
| `not_evaluable` | `baseline_too_low` | a ratio to 0 has no meaning, and a mean below the smallest drop that counts cannot fall that far |
| `detected` | `shift` | both conditions of A6-D11 or A6-D12 hold |
| `ok` | `no_shift` | the comparison was made and at least one condition does not hold |

**Invariant: missing data is never `ok`.** The database refuses an `ok` or `detected` row without a baseline.

## 5. What happens when something fails

| What | Then |
|---|---|
| Redis down or restarted | the runner does not use it. Windows without events: `insufficient_data` |
| Worker down | the same; when it has caught up, the windows of the look-back time are evaluated again |
| PostgreSQL down | the cycle fails: log, metric, no heartbeat, stale after the span. The API answers 503. The next cycle that works evaluates the missing windows |
| Ollama down | the runner needs no model. Failed requests are counted; with too few successes `insufficient_data` |
| Judge record missing or refused | judge standing is ADVISORY with the reason; quality goes on without it |
| One detector or project breaks | logged with its ids, counted, the others go on. Nothing is stored for it, so it shows as stale |
| Runner killed before the commit | nothing of the window exists; the next start evaluates it |
| Runner killed after the commit, before the heartbeat | the result exists once; the heartbeat is old until the next cycle |
| Laptop asleep | on waking, the windows of the look-back time; older ones stay a visible gap |

## 6. Register rows

| Id | Row | Assignment |
|---|---|---|
| J1 | Detector windows, baselines, methods, parameters, sample rate, severity levels; runner placement; alert fingerprint fields | do now, A: PREREGISTRATION and section 3 |
| J2 | Compose profile membership of the detector runner | do now, I: measurement I1 |
| J3 | Phase 4: operational alerts are sent to nobody | defer: Phase 11A, the owner decides. Alert delivery is outside this phase |
| J4 | Phase 5: with a time limit of 2 s or less, an Ollama that is not running is reported as `timeout` on Windows | do now, B |

The rows P6-F8 and P6-R1 to P6-R10 name other targets (Phase 7, Phase 11A, the owner, a metered provider) and are not touched. Risks: R-04 (no judge, no model in the runner), R-10 (no content in any record), R-11 (sweep, suppression), R-13 (section 1), R-22 (section 11).

## 7. Tests

| Kind | What |
|---|---|
| unit | statistics against known values; states; limits at one below, at and one above; configuration; fingerprint; judge standing; API answers and parameters; runner with a fake store |
| integration | migration up and down; rights read from the catalog; append only; hash; isolation; one transaction and kills; two runners; suppression across a restart; content not read; real error classes |
| proof | `poe proof-detection`: a whole stack, injection, outages, channels searched for canaries |
| sweep | `poe detector-sweep`: section 4 of the pre-registration |

Privacy matrix: HTTP bodies, logs, metrics, database rows of `detection`, API answers, evidence files, with capture off and on, searched for canaries made at run time.

## 8. Bounds

| What | Bound |
|---|---|
| Configuration file | 16 KiB |
| Projects per cycle | 100; more are counted and logged |
| Windows per detector and cycle | one hour of look-back: 12, or 6 for quality |
| Revisions of a window | 10 |
| Values read for a window or a baseline | 5,000, chosen by hash; the total is counted |
| Contents read for quality | 200 for a window, 400 for a baseline, each at most 256 KiB |
| Length of a baseline | 5 minutes to 7 days |
| Record | 128 KiB; the largest alert needs about 90 KiB |
| References of an alert | 70, each at most 700 characters |
| List of alerts | 1 to 100, default 50; time range at most 31 days |
| Statement of the runner | 10 s |
| Metric series | labels from fixed lists only; no project, no id |

## 9. Threat model

Assets: captured content, the truth of a "quiet" answer, the ingestion path. Actors: a producer with a token, a reader with a token, somebody with the application password, the owner of the database.

| Abuse | Answer |
|---|---|
| Reading alerts of another project | the token decides the project; unknown and foreign ids give the same 404 |
| Flooding with alerts | one open alert for each fingerprint; four detectors, one window in five or ten minutes |
| Making two conditions collide, or one condition look new | the fingerprint covers seven named fields in canonical JSON; a producer controls none but the project |
| Content in evidence | records are built from numbers, fixed codes and ids; there is no text field |
| Hiding a fault by missing data | section 4: never `ok`; a gap does not end an alert |
| Poisoning the baseline | declared by an operator, append-only, never moved by traffic; its counts are shown. A healthy-looking bad period is not recognised |
| Clock jump | unique windows; windows in the future give `insufficient_data` and are evaluated again |
| Changing a stored detection or alert | no right to; the hash shows a change by the owner that forgot it. A heartbeat can be faked with the application password |
| Editing the judge record | read by the Phase 5 check at each evaluation; a refused record is ADVISORY |
| Oversized windows, references, parameters | section 8 |
| The runner in the ingestion path | an import test; no Redis password in its container |

## 10. Shared files that change

Only additions, each with a test: `pyproject.toml` and `uv.lock` (two workspace members, tasks), `Dockerfile` if a member must be named there, `docker-compose.yml` (service), `.env.example` and `settings.py` (new settings), `apps/api` `app.py` and `main.py` (router, metric), CI workflow, `tests/integration` helpers and the tests that list all tables or the newest migration, `scripts/check_docs.py` (matrix, register, new test files), README, CONTRIBUTING, PROJECT_STATUS, `docs/PHASE_GATES.md` section 6 (register rows of this phase only), `docs/ADR/README.md`. J4 changes `packages/providers`, which is not under audit. **No file of Phase 6 named in the owner's rules changes**; a hash test compares them with the base.

## 11. Interpretations (R-22)

1. ADR-0002 calls its own boundary an assumption to be confirmed at planning: taken as written there.
2. "While one is open" without a lifecycle: A6-D18.
3. "A sample of requests": A6-D13, also for an evaluator that could afford every request.
4. "Baseline source and selection": a declared period, A6-D5.
5. "Staleness visible": A6-D24.
6. "Token usage" means input and output apart: A6-D10.
7. ARCHITECTURE 5 says "UI shows last-detection time": the status API gives it; no screen is built.
8. "Prompt/model/retrieval version IDs" are the names and versions that the event contract carries, not the numbers of the Phase 6 registry: live events do not refer to that registry.

## 12. Owner decisions 2027-01-01, and one more delegated decision

Given after the independent audit. They change the state of no gate.

| Id | Decision |
|---|---|
| O2 | No rule for failed requests in this phase. A small separate phase after the merges of Phases 6, 6A and 7 and before Phase 10A: "Phase 7B: error-rate detector (proposed)" |
| O3 | A detector for small prompt changes is deferred to v1.1. The documents say that the live detectors catch large faults only |

The missing start conditions of I2 and I3 (A-1) are stated as a limitation, and the runs are not repeated: also the owner's decision of that day.

| Id | Decision | Alternative rejected, and why | Consequence; reversal | RTM |
|---|---|---|---|---|
| A6-D29 | **The sweep is run again with eleven more seeds, fixed in a commit before the first run** (`scripts/detector_seed_sweep.py`), and every seed is shown. Accepted by the owner on 2027-01-02 | One larger sweep: it would hide how much one seed can differ from the next, which is the question. A new criterion over all seeds: it would be made after the result was seen | The result of one seed is no longer given as a property of a detector. One seed misses the criterion for `quality`, which is a finding (`6A-R1`). Reversal: remove the program | FX1 |

## 13. Owner decisions 2027-01-02

| About | Decision |
|---|---|
| Gates | 6A-1 to 6A-3 and 6A-5 to 6A-11 are closed; 6A-4 is closed as limited, because it compares words, not truth. Table: [PHASE_GATES](../PHASE_GATES.md), section 2 |
| `6A-R1` | A known limit. No detector and no threshold is changed |
| A6-D29 | Accepted |

A6-D1 to A6-D28 are not decided by this, and ADR-0023 stays Proposed.
