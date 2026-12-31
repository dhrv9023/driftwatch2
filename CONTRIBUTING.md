# Contributing to DriftWatch

[CLAUDE.md](CLAUDE.md) holds the standing rules of this project. If this guide and CLAUDE.md disagree, CLAUDE.md applies.

## Set up and run the checks

Follow "Getting the code" and "Set up" in [README.md](README.md). Before you push, run all of these:

```text
uv run --locked poe check
uv run --locked poe build
uv run --locked poe verify-wheel
gitleaks git --redact .
gitleaks dir --redact .
```

The parts of `uv run --locked poe check` can be run alone: `uv run --locked poe format-check`, `uv run --locked poe lint`, `uv run --locked poe types`, `uv run --locked poe check-docs` (names, links and many of the figures in the documents against the code and the recorded facts; row AR-8 of [the Phase 5 matrix](docs/phase-5/RTM.md) lists what is covered and what is not), `uv run --locked poe check-held-out` (the records of the held-out set against their Git history; it needs a full clone and committed files), `uv run --locked poe check-decisions` (the committed release decisions against their saved runs) and `uv run --locked poe test`. To format the code, run `uv run --locked ruff format .`.

gitleaks is a separate program, version 8.30.1. Download it from its [release page](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1) and compare the SHA-256 with the vendor's checksum file. Always use `--redact`, so that a secret it finds is not printed. With an installed `.venv`, `gitleaks dir` ends with exit status 1 and two false findings in the package `sqlalchemy` (`orm/mapped_collection.py`, `orm/unitofwork.py`); any other finding is a real question. CI scans a checkout without `.venv`.

The same checks run on Linux and Windows for every push ([ci.yml](.github/workflows/ci.yml)). Hosted checks never run a real model.

## Integration tests and the proofs

These need Docker Desktop (Linux containers) running. Build the image once after a code change, then run the suite:

```text
docker build --tag driftwatch-app:local .
uv run --locked poe test-integration
uv run --locked poe proof
```

Each test run starts its own Compose project with a random name, free loopback ports and passwords made at run time, and removes its containers and volumes afterwards, whatever the outcome. `poe proof` runs the 11 scenarios of [docs/phase-2/PLAN.md](docs/phase-2/PLAN.md) section 8.1 and writes their counts to `docs/evidence/phase-2/outputs/scenarios.json`. CI runs the integration suite on Linux only (job `integration (linux)`): hosted Windows runners cannot run Linux containers.

The suite also runs the whole `sample` profile of Phase 3 with the stub provider (`tests/integration/test_sample_stack.py`): question, answer, events, rows and trace. No model is needed. Two commands prove Phase 3 from question to stored event and trace, and write ids, counts and checks, never content, to `docs/evidence/phase-3/outputs/`:

```text
uv run --locked poe proof-rag
uv run --locked poe proof-rag-live
```

The second one needs Ollama with the two default models (`ollama pull qwen2.5:1.5b` and `ollama pull nomic-embed-text:v1.5`). The sample application is described in [docs/phase-3/sample-rag.md](docs/phase-3/sample-rag.md).

Phase 4 has a proof of its own, with Prometheus and Grafana. It asks questions, compares Grafana, the query API and PostgreSQL, and then breaks things on purpose. It writes to `docs/evidence/phase-4/outputs/`:

```text
uv run --locked poe proof-observability
uv run --locked poe proof-observability-live
```

Phase 5 has one for evaluation runs, both contract versions, and failures of the judge and of every service. CI runs the first command. They write to `docs/evidence/phase-5/outputs/`:

```text
uv run --locked poe proof-evaluation
uv run --locked poe proof-evaluation-live
```

The live one also needs the frozen judge, `ollama pull qwen2.5:7b`. The held-out set is used up: do not run `scripts/judge_validation.py held-out` again.

Phase 6 has one for the release gate: every outcome by command and API, deciding again, a runtime that fails, a command that is killed, restarts, and a search for text in every channel. CI runs it and puts the report of the stub's decision into the summary of the job. It writes to `docs/evidence/phase-6/outputs/`:

```text
uv run --locked poe proof-release
```

`uv run --locked poe release-register --prompt FILE` registers a release and `uv run --locked poe check-decisions --database` checks the chain of the stored decisions: see [docs/phase-6/release-gate.md](docs/phase-6/release-gate.md).

Phase 6A has one for the detectors: usual traffic and an increase, alerts and their API, a project without capture, restarts and kills of the runner, outages of every service, a stopped runner, and a search for text in every channel. CI runs it. It takes about four minutes, because a stopped runner counts as stale after two. It writes to `docs/evidence/phase-6a/outputs/`:

```text
uv run --locked poe proof-detection
```

`uv run --locked poe detector-sweep` refuses to run: its result was recorded once and is never replaced. `uv run --locked python scripts/detector_sweep.py --check` computes it again and compares. The detectors themselves are described in [docs/phase-6a/live-detection.md](docs/phase-6a/live-detection.md).

Phase 7 has one for the benchmark: a small set of recorded faults with the real command, a fault that is found and one that is missed, false alarms, the exports made twice, a result that was edited by hand, the guard of the held-out split, and a search for texts, secrets and names. CI runs it. It takes about three minutes and needs no model. It shows its checks; `--output` also writes them to a new file, never over one that exists:

```text
uv run --locked poe proof-benchmark
```

`uv run --locked poe check-benchmark`, a part of `poe check`, compares the held-out records of the benchmark with their Git history. **Do not run the held-out split again:** it was made to be used once, and every use is a line in `benchmarks/held-out-ledger.jsonl`. How to run the benchmark on the calibration split: [docs/phase-7/benchmark.md](docs/phase-7/benchmark.md).

To find tests that depend on their order, set the environment variable `DW_TEST_SEED` to a number: the test files, and the tests inside each file, then run in an order that this number decides.

The evaluation dataset and the labelling kit (Phase 5) have tasks of their own: `uv run --locked poe dataset-build` makes `datasets/rag` again, `uv run --locked poe labels-check` checks `labels.csv` (it reports missing labels as long as nobody has filled it). No script writes a label. The committed labels were made by an AI (`labels-ai.csv`), and `labels.csv` stays empty for a person: see [docs/phase-5/JUDGE-VALIDATION.md](docs/phase-5/JUDGE-VALIDATION.md).

Other tasks: `uv run --locked poe new-token <project_id>` prints a project token and the hash for `DRIFTWATCH_PROJECT_TOKEN_HASHES`; `uv run --locked poe reconcile` prints the reconciliation counts of a running stack (see [docs/phase-2/durability.md](docs/phase-2/durability.md)).

To run the stack yourself, set `DRIFTWATCH_REDIS_PASSWORD`, `DRIFTWATCH_DATABASE_PASSWORD`, `DRIFTWATCH_DATABASE_OWNER_PASSWORD` (three different texts, 16 characters or more each) and `DRIFTWATCH_PROJECT_TOKEN_HASHES` in your environment, never in a tracked file, then `docker compose up --build --wait`. The API listens on `127.0.0.1:8000`. README.md, "Run it", has the commands for the whole system with dashboards.

## Branches and commits

- Work on a branch named after the phase, such as `phase-1/foundation`. Do not commit to `main`, force-push or rewrite history.
- Commit and push only with the project owner's approval.
- Start the subject with `feat:`, `fix:`, `docs:` or `build:`, and name the phase and step.
- Record a decision in its own commit before the code that depends on it.
- Explain why a new dependency is needed and get approval before adding it. Pin the exact version.

## Phases and gates

Work proceeds one phase at a time, and only after the owner approves that phase. Each phase follows five prompts ([PHASE_GATES.md](docs/PHASE_GATES.md), section 1):

| Prompt | Purpose |
|---|---|
| A | Look at the current state and write a plan |
| B | Implement |
| C | Validate independently, without changing code at first |
| D | Fix what validation found, with regression tests |
| E | Write the closeout report |

A gate closes only at closeout and only with evidence: the exact command, its real output, the result counts, the commit and the kind (`stub`, `fixture` or `live-model`). Report a check that was skipped or not run as `NOT RUN`, never as passed.

Every value marked `TBD` is decided and recorded before the code that depends on it is written.

## Record a decision (ADR)

1. Copy the structure of an existing file in [docs/ADR/](docs/ADR/README.md): context, decision, rejected alternatives and consequences.
2. Name it `NNNN-short-title.md` with the next free number. Numbers are never reused.
3. Set the status to Proposed. Only the project owner can accept it.
4. If it changes the roadmap, also record the reason, impact, migration path and affected gates. Do not edit `docs/ROADMAP.md`.
5. Add it to the table in `docs/ADR/README.md`.

Accepted text is not rewritten. Add a dated addendum, or a new ADR that supersedes the old one.

## Change the contract

- **Never edit a released contract file.** Create a new version. [docs/CONTRACT.md](docs/CONTRACT.md) says which changes are minor and which are major.
- Change the schema, the typed views, the fixtures and docs/CONTRACT.md together. The contract tests fail if they disagree.
- Never rename an error code or give it a new meaning within a contract version.

## Tests, secrets and content

- Put unit tests in `tests/unit` and contract tests in `tests/contract`.
- Never put a secret, a real prompt, a real response or a real document in a test, a fixture or a log.
- Build fake secrets ("canaries") at runtime, for example with `secrets.token_hex`. A fake secret written in a file sets off the secret scan.
- Do not add an exception to the secret scan to hide a finding.
- Do not weaken an assertion to make a test pass.
- Log identifiers and error codes, not content. Redaction recognises field names only.
- Pass data as named fields, never inside the message text. `%`-style arguments and non-string messages are turned into text when a record is formatted, so they are cleaned first: dictionaries are redacted by key; strings, `None` and numbers (including `Decimal` and `Fraction`) keep their value; every other object appears as its type name. That includes datetime values and UUIDs: their text comes from their own code and cannot be judged by key, so for safety it is not used. Convert such a value with `str()` first if it should appear. Text that is already inside a message string is not recognised.
- Bounds of the logger (ADR-0018 D19): a string is cut after 2,048 characters, a record keeps at most 64 of its own keys, and a value whose own code fails while it is read is replaced by `[unreadable: <type>]`. Names that contain `token` and similar words are hidden; seven counts, such as `input_tokens`, are shown when they are whole numbers (ADR-0020 B13).

## Local environment

- uv installs Python and all packages into `.venv`. Do not install packages by hand.
- Copy `.env.example` to `.env` if you need other settings. Git ignores `.env`.
- Tests must not depend on your environment variables or on your `.env`.
- Text files are stored with LF line endings. JSON files also have LF endings on Windows.

## Health and readiness

Every service follows this convention (ADR-0017 D12); the Phase 2 API implements it ([docs/phase-2/api.md](docs/phase-2/api.md)):

| State | Meaning | HTTP status |
|---|---|---|
| ready | Every dependency works | 200 |
| degraded | The service still does its main job, but a dependency that this job does not need is down. Example: PostgreSQL for the ingestion API | 200 |
| not ready | The service cannot do its main job. Example: Redis is unavailable for the ingestion API | 503 |

- The response body names the state and the checks that failed.
- Liveness, whether the process itself runs, is a separate endpoint.

## Container images

Images are pinned by digest in `docker-compose.yml` and the `Dockerfile`, because a tag can move. A pinned image also stops receiving security fixes, so the digests are refreshed by hand (ADR-0019 D22):

- once per phase, before its measurements, and at once when an advisory affects how DriftWatch uses the image;
- one image per commit, with the old and the new digest and the reason in the commit message;
- `poe test-integration` must pass before the next image is changed. A new major version needs a decision record.

## Database migrations

From Phase 2 (ADR-0017 D9; gates P2-8 and P2-12); the migrations are in `migrations/versions/`:

- The database schema changes only through migrations, with Alembic and SQLAlchemy Core.
- Each migration can be applied and reverted on a clean database, and a test proves both.
- A pull request that needs a schema change contains its migration.
- Never edit a migration that has been applied; fix forward with a new migration.
- Migration `0008` adds the schema `detection` and its rights for the application role; its downgrade drops all baselines, detections and alerts.
- Migration `0002` adds the `vector` extension and the schema `sample_rag`; its downgrade drops the sample application's index, which is built again on the next start.
- The downgrade of the first migration (`0001`) drops every table and all of its data; use it on clean development databases only, never on one that holds events you need.
