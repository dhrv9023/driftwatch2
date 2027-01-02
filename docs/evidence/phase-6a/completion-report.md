# DriftWatch: Phase 6A Completion Report

- **Format:** roadmap section 5; evidence fields of PHASE_GATES section 1.1. **Date (UTC):** 2026-12-28 to 2026-12-31.
- **Branch:** `phase-6a/implementation`, from `2f28df1`, the end of `phase-6/implementation`. Not merged, not tagged.
- **Machines:** `home` (Windows 11, about 15 GB of memory, a GPU with 4 GB) and `ci`. **Kinds:** `stub`, `fixture` and `live-model`, named per item.
- **Author:** Claude (AI), which wrote the plan, the values, the code and the tests. **This is not an independent validation.**
- **Gates:** all open. Only the owner closes one.
- **Addendum to the line above, 2027-01-02:** it tells of the day of this report. The owner has since closed ten gates, and 6A-4 as limited: section 16.

## 1. Verdict

**Built, and measured as pre-registered; every criterion of the live measurements was met.** I1 (Compose profile): PASS, so the runner stays in the core profile. I2 (quiet on real traffic): no alert, and every window `ok`. I3 (staleness): shown 101 s after the stop, and fresh again 5 s after the start. Figures, invalid runs and limits: [results.md](results.md) sections 2 to 5.

**This says "quiet here", not "false alerts are rare", and it says nothing about finding a fault.** The model repeats itself so exactly that the 24 windows of the token detectors hold two different patterns only. That small changes are found rests on the sweep with recorded answers. An independent audit followed on 2027-01-01: section 15.

## 2. What was built

- **Four detectors** ([guide](../../phase-6a/live-detection.md)): latency, input tokens, output tokens, and lexical groundedness of a sample of answers. Each compares a fixed window with a period that a person declared normal, and needs both a large enough change and a rank test.
- **Four states.** `ok` needs enough data on both sides. Missing data is `insufficient_data` or `not_evaluable`, and the database refuses an `ok` without a baseline.
- **Alerts** without a lifecycle: one for each condition, with a fingerprint and typed references. Detections and alerts can only be added by the application.
- **A runner of its own**, outside the path of the events, with a heartbeat; staleness is shown by the API and by a metric of the API.
- **Three endpoints:** `GET /v1/alerts`, `GET /v1/alerts/{alert_id}`, `GET /v1/detectors`.
- **Migration 0008** with a schema of its own, a sweep, a proof in CI, and a check of these documents against raw results.

No dependency from outside, no image and no model was added. The event contract and the error codes are unchanged.

## 3. Stages

| Stage | Commits | CI run | Result |
|---|---|---|---|
| A Plan, matrix, pre-registration | `0725e66`, `5943b45` | 52355203674 | green |
| B Register rows, document check | `8245be6` | 52365791648 | green |
| C Schema, alert store, endpoints | `dfeafe1`, `cc0ef2d` | the same | green |
| D Detectors, sweep | `e59ed8b`, `fd867a8` | the same | green |
| E Runner, Compose, CI | `27ada25` | the same | green |
| F Proof, facts, guide | `dc542f5`, `1bd65d3` | the same | green |
| G, H Self-review, records | `c9b9483` | 52392603872 | green |
| I Measurements | `532d24d` (plan of the runs) and the commit of this section | in the builder's final message | I1, I2 and I3 met their criteria |

## 4. Gate matrix

The states are the owner's decisions of 2027-01-02 (section 16). Before them the builder had stated "evidence ready" for ten gates and "limited" for 6A-4, which decides no gate. Every limitation stays in its row. Tests of each gate: [RTM](../../phase-6a/RTM.md), 78 rows. Files with their hashes: [manifest](MANIFEST.md).

<!-- 6a:gates -->
| Gate | State | Evidence |
| --- | --- | --- |
| 6A-1 | closed (owner, 2027-01-02) | configuration files, tests; values set before the code |
| 6A-2 | closed (owner, 2027-01-02) | increase: tests, proof, sweep. Quiet: replay, and 24 of 24 live windows ok without an alert (I2). Limitation: validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01 |
| 6A-3 | closed (owner, 2027-01-02) | increase: tests, proof, sweep; `unknown` and `estimated` left out and counted. Live: 24 of 24 windows ok for each detector, but only 2 different patterns among them. Limitation: validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01 |
| 6A-4 | closed as limited (owner, 2027-01-02) | tests, proof, sweep; live 12 of 12 windows ok. It compares words, finds a large drop only, and rests on 40 questions of which q21 to q40 are drafts that nobody reviewed; the judge is off and ADVISORY. Limitation: validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01. With one of twelve seeds of the sweep it does not meet the criterion (5 false alerts of 1,000). Known limit 6A-R1 (owner, 2027-01-02): across 12 seeds the quality detector gave 0 to 5 false alerts per 1,000 no-fault windows; the pre-registered criterion allows 4; one seed gave 5; nothing was changed |
| 6A-5 | closed (owner, 2027-01-02) | tests of every state, proof with every service down, and the database refuses an `ok` without a baseline |
| 6A-6 | closed (owner, 2027-01-02) | statements recorded: none names the content; a database role that cannot read content is enough |
| 6A-7 | closed (owner, 2027-01-02) | migration, store, suppression, references, kill of the runner at each step |
| 6A-8 | closed (owner, 2027-01-02) | tests, proof, random queries |
| 6A-9 | closed (owner, 2027-01-02) | ADR-0023, still Proposed; test of the imports |
| 6A-10 | closed (owner, 2027-01-02) | tests, proof, and live: stale 101.2 s after the stop, fresh 5.1 s after the start (I3). Limitation: validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01 |
| 6A-11 | closed (owner, 2027-01-02) | starts with the stack without an error (proof, README steps). Profile measured: PASS, core (I1) |
<!-- /6a -->

## 5. The values of the detectors

Set in the [pre-registration](../../phase-6a/PREREGISTRATION.md), commit `5943b45`, before any code of a detector, and not changed since. Every one of them waits for the owner's review.

<!-- 6a:detectors -->
| Detector | Signal | Window | Least values, window and baseline | Sample | `detected` when | `critical` from |
| --- | --- | --- | --- | --- | --- | --- |
| `latency` | `duration_ms` of `request` | 5 minutes | 40 and 120 | 100%, at most 5,000 and 5,000 | median at least 1.25 times, and p < 0.001 | 2 times |
| `tokens-input` | `input_tokens` of `model_invocation` | 5 minutes | 40 and 120 | 100%, at most 5,000 and 5,000 | median at least 1.25 times, and p < 0.001 | 2 times |
| `tokens-output` | `output_tokens` of `model_invocation` | 5 minutes | 40 and 120 | 100%, at most 5,000 and 5,000 | median at least 1.25 times, and p < 0.001 | 2 times |
| `quality` | `content` of `request` | 10 minutes | 60 and 180 | 75%, at most 200 and 400 | mean at least 0.20 lower, and p < 0.001 | 0.40 lower |
<!-- /6a -->

Also set there: settling time 60 s, look-back 1 hour, values in 4 of 5 parts of a window, at most 10 revisions, a baseline of 5 minutes to 7 days, seed `driftwatch-6a-1`, stale after 120 s, severity limits, fields of the fingerprint, and the criteria of the sweep and of the measurements.

## 6. How small a change is found

Kind `fixture`, run once. **It rests on recorded answers with multiplied figures, not on a real fault** ([results.md](results.md) section 1).

<!-- 6a:sweep -->
| Detector | Values, window and baseline | Target | Target detected | Smallest level detected in 80 % | False alerts of 1,000 | Upper bound of the rate | Criterion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `latency` | 40 and 120 | 1.5 | 98.1% | 1.35 | 0 | 0.0030 | met |
| `tokens-input` | 40 and 120 | 1.5 | 99.9% | 1.35 | 0 | 0.0030 | met |
| `tokens-output` | 40 and 120 | 1.5 | 97.0% | 1.5 | 0 | 0.0030 | met |
| `quality` | 60 and 180 | 0.5 | 97.5% | 0.5 | 0 | 0.0030 | met |
<!-- /6a -->

**One seed, and not a property of the detectors.** The sweep with twelve seeds (added 2027-01-01, kind `fixture`, [seed-sweep.md](../fix-close-audit-2027-01/seed-sweep.md)):

<!-- 6a:seeds -->
| Detector | False alerts of 1,000, seed by seed | Range | Highest upper bound of the rate | Target detected | Seeds that meet the criterion |
| --- | --- | --- | --- | --- | --- |
| `latency` | 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0 | 0 to 1 | 0.0047 | 97.6% to 98.8% | 12 of 12 |
| `tokens-input` | 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 | 0 to 0 | 0.0030 | 99.9% to 100.0% | 12 of 12 |
| `tokens-output` | 0, 1, 0, 0, 1, 0, 0, 1, 0, 2, 0, 0 | 0 to 2 | 0.0063 | 95.9% to 98.0% | 12 of 12 |
| `quality` | 0, 2, 0, 1, 1, 0, 2, 0, 5, 0, 0, 1 | 0 to 5 | 0.0105 | 97.1% to 99.1% | 11 of 12 |
<!-- /6a -->

## 7. Tests

<!-- 6a:tests -->
| Group | Result | Tree |
| --- | --- | --- |
| Unit and contract tests (`fixture`) | 4,333 passed, 0 failed, 1 skipped: a path case that Windows does not have | `7002781`, fresh clone |
| Stage I: unit and contract tests (`fixture`) | 4,341 passed, 0 failed, the same 1 skipped | the documents of `ec7b719` |
| The whole integration suite, seeds 631, 632 and 633 (`stub`) | 310 passed each time | `7002781`, fresh clone |
| Each of the new integration tests alone (`stub`) | 48 passed | `7002781`, fresh clone |
| Stage I: each of the 310 integration tests alone (`stub`) | 310 passed, 0 failed | `ec7b719`, see [integration-alone.txt](outputs/integration-alone.txt) |
| Stage I: the whole integration suite in the default order (`stub`) | 310 passed, 0 failed | `ec7b719`, fresh clone |
| Proofs of Phases 2 to 6 again (`stub`) | five of five passed | `7002781`, fresh clone |
| `poe proof-detection` (`stub`) | 36 of 36 checks | `7002781`, fresh clone |
| Faults put in on purpose (`fixture`, `stub`) | 78 of 80 caught at first, all 80 after two tests were added | `dc542f5` with the added tests |
| False statements in documents (`fixture`) | 53 of 53 noticed | the commit of this report |
| Build and `verify-wheel` | every wheel passed, the two new ones among them | `7002781`, fresh clone |
| gitleaks over the whole history | 0 findings | `7002781` |
<!-- /6a -->

The [self-review](self-review.md) has the faults put in on purpose and the probes.

## 8. The proof and privacy

`poe proof-detection`, kind `stub`, a whole system without a model:

<!-- 6a:proof -->
| Check of the proof | Result |
| --- | --- |
| the runner starts with the stack and is fresh | pass |
| the log of the start has no error | pass |
| without any event no detector is ok | pass |
| every accepted event is stored | pass |
| a baseline is declared | pass |
| without capture quality is not evaluable, and the others are ok | pass |
| no statement named the content while no project had capture | pass |
| without a baseline nothing is ok | pass |
| usual traffic again is ok for every detector | pass |
| the increase is detected by every detector | pass |
| one alert for each condition, although it lasted two windows | pass |
| alerts have verified records, a baseline, a fingerprint and typed references | pass |
| the judge is advisory and not the basis | pass |
| with capture on the content is read | pass |
| get gives what the list gives | pass |
| the pages together are the list | pass |
| filters choose | pass |
| another project's alert is an unknown one, though the request ids are the same | pass |
| hostile parameters are refused | pass |
| a project cannot be named, and no token opens nothing | pass |
| restart and kill of the runner add no alert | pass |
| and no detection | pass |
| worker down: insufficient data, never ok | pass |
| the late events are judged afterwards | pass |
| Redis down: events are refused | pass |
| Redis down: insufficient data, never ok | pass |
| a window of failed requests only is never ok | pass |
| PostgreSQL down: 503, not an empty list | pass |
| the runner recovers by itself and doubles nothing | pass |
| a stopped runner is shown as stale in time | pass |
| started again it is fresh, without a second alert | pass |
| the search finds the canary where it belongs | pass |
| no text of a request is in a channel of the detectors | pass |
| there was something to search in | pass |
| no detection of all of them is ok or detected without its data | pass |
| all four states occurred, and no other | pass |
<!-- /6a -->

Texts of requests found in the channels of this phase. In the observations, where captured text belongs, the same search finds it:

<!-- 6a:channels -->
| Channel | Texts of requests found |
| --- | --- |
| answers of the new endpoints | 0 |
| tables of the detectors | 0 |
| log of the runner | 0 |
| log of the API | 0 |
| metrics of the detector | 0 |
| metrics of the api | 0 |
<!-- /6a -->

## 9. Register rows, and behaviour of audited code that changed

| Row | Outcome |
|---|---|
| J1 values, placement, fingerprint | set in the pre-registration and ADR-0023 |
| J2 Compose profile | measured (I1): PASS, core. The runner was there already, so Compose was not changed |
| J3 operational alerts go to nobody | moved to Phase 11A; the owner decides |
| J4 an Ollama that is not running | reported as `unavailable` also with a short time limit; test and fix in `8245be6` |

Changed in files of earlier phases, additions only except where said:

- **Changed behaviour:** the Ollama provider maps a time limit while connecting to `unavailable` instead of `timeout` (J4).
- The API has three more endpoints, one more metric and one more thread, which reads the heartbeat.
- Two more settings; one more service in Compose and one more step in CI, whose time limit for the integration job went from 30 to 45 minutes.
- Test helpers and the tests that name every table, every migration and every service know the new ones.
- **No protected file of Phase 6 was changed** (compared by hash with `2f28df1`), and no released file (compared with the tags).

### Changes to Phase 6 files by this branch

**One Phase 6 test was edited: `tests/integration/test_database_roles.py`. This is flagged for the independent audit.**

- What changed: `test_the_role_has_exactly_the_listed_rights` asks the catalog of the database for the rights of the application role. Two of its queries, for tables and for columns, got the condition `table_schema <> 'detection'`. So the new schema is left out of the comparison with the Phase 6 list. Nothing else in the file changed.
- Why: the list (`roles.py`) is a protected Phase 6 file. Without the condition the test fails, because the new tables are not on it.
- What covers the new tables: `test_the_role_has_exactly_these_rights_on_the_new_tables` in `tests/integration/test_detection_store.py` compares their rights with a list of their own. A right to update or delete that was added on purpose is noticed.
- The risk: a right in the schema `detection` is seen by the second test only.

## 10. DECISIONS FOR OWNER REVIEW

All were made under delegation; [ADR-0023](../../ADR/0023-phase-6a-decisions.md) is **Proposed**. Look first at A6-D5 (a person declares the baseline), A6-D18 (what "open" means for an alert), A6-D16, and at the traffic that the detectors need: below about 8 requests a minute they say `insufficient_data`.

<!-- 6a:decisions -->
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
<!-- /6a -->

## 11. Known limits

- A detector needs a declared baseline; a bad one is followed (self-review SA-3).
- Only increases of time and tokens and drops of groundedness are found, and not a change of the slowest few percent.
- Lexical groundedness compares words with passages, not truth.
- A condition that comes and goes gives an alert each time. Nobody is notified.
- The hash of a record has no key: the owner of the database can write a record and its hash anew. The application's password allows adding false records (SA-2).
- PostgreSQL gets four rows for each project and window, and nothing removes them.

## 12. NOT RUN and not verified

- An independent audit (when this was written; it took place on 2027-01-01, section 15).
- A real fault in a real application; another model, corpus or computer; traffic of real users.
- Quiet over days: the live run lasted two hours, with 40 questions that return again and again.
- More than a few hours of running; a database with weeks of detections.
- Linux as a machine that runs the whole system by hand; CI runs the tests and the proof there.

## 13. Disclosures

- **Phase 6A began before Phase 6 was merged**, which the owner allowed. Merge order: Phase 6 first, then this branch. A later change on the Phase 6 branch is not in here.
- The stages were not pushed one by one: B to F went out together after the whole suites had passed.
- The sweep uses answers recorded in Phase 6 to 40 questions, **q21 to q40 are drafts by an AI that nobody reviewed.** The spread of the first measurement was known when the values were set; the sweep used the second. They are separate runs with the same questions, model and laptop.
- No claim label, judge record or held-out item was used for a value. The judge was not run. Its labels are an AI's.
- The first run of the suites at the base was not valid, because the application image was old; it was repeated ([PROGRESS](../../phase-6a/PROGRESS.md)).
- **The live runs.** A first start on 2026-12-29 was not a run: a start rule was not met. In I1, run 1 was invalid (input at the laptop) and was repeated once. I2 was stopped after 23 minutes at the owner's request, who needed the laptop; it is recorded as invalid, and the second attempt counts. Its record `run-1.json` was written by hand after the stop, because the script saves at the end only.
- An overnight start planned for the second attempt never began, because the session that waited for it had ended. The second attempt was started the next evening by a throwaway script that only waits for the start rules and calls the documented command. Before it, Docker Desktop was started and its window closed again.
- The raw durations and token counts of I2 (`samples-1.json`, `samples-2.json`) were read from the database by a throwaway script, after the quiet run had been saved.
- **One field of two raw files was written differently after the runs.** In `i1/sequence.json` and `i2/run-2.json` the hashes of the four configurations stood beside names with the word "tokens", which the secret scan takes for keys. They are now a list with the same values; nothing else changed, and the scan was not loosened. SHA-256 as the script wrote them: `9195cfcabdc2877da79e7cb4dac78ddbfd88e708dc0949f80d2dd88ac4950b45` and `1067447bd3b7b2c79b694c8d9ac234433c9091f0af8ac9e07157ceabf2f30240`.
- In I1 the load begins 4 s before a look of the runner, so that its work falls into the load of a few seconds. That detail is in the script and not in the pre-registration.
- The integration tests ran with less than 4 GB of free memory, one group at a time; the 310 single tests of Stage I ran three at a time with about 3 GB free.

## 14. Proposed rows for the register

| Row | Target |
|---|---|
| Detections and observations are never removed: a time limit for `detection` | Phase 11A |
| The rights of the application in `detection` are given by migration 0008; bring them into the bootstrap of Phase 6 after the merge (A6-D3) | after both merges |
| The latency detector with a real fault, not a multiplied one | Phase 7, the failure-injection benchmark |
| Values for traffic below 8 requests a minute | owner |
| The test suites do not notice that the application image is older than the code (SA-4) | Phase 11A |

## 15. Addendum, 2027-01-01: after the independent audit

An independent audit of `2fc2016` gave the verdict READY WITH LIMITATIONS: no S1, no S2, two S3, three S4. All gates stay open; only the owner closes one.

- **A-1:** validity of the I2 and I3 live runs rests on the builder's own flags; no start conditions or power, memory and model samples were recorded for these runs; not re-run; owner decision 2027-01-01. The rows 6A-2, 6A-3, 6A-4 and 6A-10 of section 4 say so. No run file and no hash was changed.
- **B7:** the false alerts of the sweep depend on the seed. **With one of the twelve seeds the quality detector does not meet the criterion** (5 false alerts of 1,000, at most 4 allowed). Nothing was changed in a detector; register row `6A-R1`.
- **O2 (owner):** there is no detector for failed requests. A small separate phase is proposed after the merges and before Phase 10A: "Phase 7B: error-rate detector (proposed)".
- **O3 (owner):** small prompt changes are not detected live; this is deferred to v1.1. The live detectors catch large faults only. The release gate is the tool for prompt changes, and at 40 questions it is underpowered itself.
- The document check was made stronger (Phase 6, P6-D39 to P6-D41). What it found in the documents of this phase, and what was a false alarm: [SUMMARY.md](../fix-close-audit-2027-01/SUMMARY.md).

## 16. Addendum, 2027-01-02: the owner's decisions

Given by the owner after the report of the fixes. Nothing was measured again, and no detector, threshold or frozen file changed.

- **Closed:** 6A-1, 6A-2, 6A-3, 6A-5, 6A-6, 6A-7, 6A-8, 6A-9, 6A-10 and 6A-11. **Closed as limited:** 6A-4. It compares words, not truth.
- The limitations in the rows of section 4 stay, among them the one on the live runs I2 and I3.
- **6A-R1 is a known limit:** across 12 seeds the quality detector gave 0 to 5 false alerts per 1,000 no-fault windows; the pre-registered criterion allows 4; one seed gave 5 ([seed-sweep.md](../fix-close-audit-2027-01/seed-sweep.md)).
- **A6-D29 is accepted.** A6-D1 to A6-D28 keep the state they have, and ADR-0023 stays Proposed.
- The branch is not merged and not tagged; both are the owner's.
