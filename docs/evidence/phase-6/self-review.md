# Phase 6: adversarial self-review

**This is the builder's own review (Claude, an AI, which also wrote the code and half of the questions). It is not an independent audit.** 2026-12-28, machine `home`, commit `93f11ec` unless named otherwise.

## 1. Findings

| # | Severity | Finding | Outcome |
|---|---|---|---|
| SR-1 | S2 | A saved run with more hits than there was to hit (5 of 1) was accepted. It lifts a mean above 1 and could hide a loss. Found by a probe; no evaluator writes such a result | Fixed in `c22279c`: refused as no saved run. A mutation of the check is caught |
| SR-2 | S3 | CI was red on `69ff9e3`: a test that lists every table did not know the two new ones | Fixed in `982a6be`. The cause was a push after a run of the new files only; since then the whole suite runs from a clean clone first |
| SR-3 | S3 | No test noticed P90 in place of P95, or one random stream shared by all rules | Two tests added; both mutations are caught now |
| SR-4 | S3 | The exit codes 10 to 12 were in the code and not in the pinned list, and no test compared them with the document | Pinned, and compared with [release-gate.md](../../phase-6/release-gate.md) |
| SR-5 | S4 | The document did not say for which project a token has to be. A reader with a token of another project gets a 404 | Corrected |
| SR-6 | S4 | The default output folder was not ignored by Git | `/release-check/` is ignored |
| SR-7 | S4 | The largest allowed decision (200 cases, 10 repeats, 20 metrics, 20,000 resamples) takes 33 s | **Not changed:** bounded, and far from the usual size of 40 cases |
| SR-8 | S4 | `--output` may point at a new folder inside an evidence folder. Nothing there is replaced | **Not changed:** the rule is about replacing |

## 2. Probes

| Probe | Result |
|---|---|
| 20 hostile saved runs: 100,000 levels, NaN, an infinite time, 1e999, a number of 5,000 digits, 60 MB, a repeated key, lone surrogates, a wrong encoding, NUL, a boolean as a number, negative and impossible counts | exit code 11, each in less than 0.4 s, no content repeated. A byte order mark and CRLF are read |
| 7 hostile policies: out of range, unknown field, empty, 1 MB | exit code 4, with the name of the field |
| Output paths with NUL, 400 characters, a device name | exit code 4 |
| Database not there, runtime not there, output not writable, and every error class of SQLAlchemy | exit code 3 or 4, the name of the class only |
| Hostile questions to the API | 422 or 401, nothing repeated ([outputs/proof-release.json](outputs/proof-release.json)) |

## 3. Privacy

Ten channels were searched for a canary and a secret in every answer of the model, for all questions, and for the secrets of the stack, with capture off and on: database dump, registry records, saved run, both reports, output and log of the command, answer of the API, logs of the services, metrics, and the record of the proof. **No hit in any.** The command sets up no exporter, so it sends no traces; that was read in the code and not measured. Prompt templates are stored in the registry on purpose; one that holds something like a credential is refused.

## 4. Faults put in on purpose

- 48 of 49 changes of the gate were caught; the last one changes nothing ([outputs/kill-self-review.txt](outputs/kill-self-review.txt)).
- 8 of 8 changes of the registry and the decision store were caught ([outputs/kill-registry.txt](outputs/kill-registry.txt)).
- 13 of 13 changes of the housekeeping of stage B were caught ([outputs/kill-housekeeping.txt](outputs/kill-housekeeping.txt)).

## 5. The audit rules

| Rule | Checked by |
|---|---|
| AR-1, AR-2, AR-4, AR-6, AR-7, AR-12, AR-15, AR-18 | the tests of their rows in the [RTM](../../phase-6/RTM.md) |
| AR-3 time | the probes above; the largest decision |
| AR-5 privacy | section 3 |
| AR-8, AR-16 documents | `poe check-docs`: tables of results are computed again from the saved answers; altered statements are noticed by `test_phase6_facts.py`. It knows figures of known forms; a wrong sentence without a figure passes |
| AR-9, AR-14, AR-20 measurement | [PREREGISTRATION](../../phase-6/PREREGISTRATION.md), committed before the code; [results.md](results.md) |
| AR-10 changed behaviour | listed in the completion report; the earlier proofs passed again ([outputs/earlier-proofs.txt](outputs/earlier-proofs.txt)) |
| AR-11, AR-19 order | the whole integration suite in three random orders ([outputs/integration-orders.txt](outputs/integration-orders.txt)) and each test alone ([outputs/integration-alone.txt](outputs/integration-alone.txt)); nothing left over |
| AR-13 documents | the commands of release-gate.md, literally, in a fresh clone with the stub and the whole stack |
| AR-17 thresholds | tests on both sides of each comparison; the mutations of section 4 |

**Do not build (G15, RE5):** the gate deploys nothing and rolls nothing back; there is no detector, no screen and no adapter for a paid service.
