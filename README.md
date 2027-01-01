# DriftWatch

DriftWatch is intended to become a local-first platform that shows how an application built on language models behaves over time: whether requests fail or slow down, whether answer quality drops, and whether a new prompt or model is safe to release.

**Status: Phase 6 (release gate) is built and audited, and not merged; the fixes after the audit were not audited again; Phase 5 (offline evaluation) is built and audited.** Events are ingested, stored, measured and shown in dashboards. Answers can be evaluated offline; the optional local judge was measured against labels made by an AI and not by people, so its verdicts are advisory ([result](docs/evidence/phase-5/results.md)). In two live tests the gate stopped a deliberately degraded prompt only as inconclusive, not as a regression ([first](docs/evidence/phase-6/results.md), [second](docs/evidence/phase-6/results-v2.md)); in the second it also stopped a candidate that was meant to be harmless.

**Phase 6A (live detectors and a basic alert model) is built on its own branch, independently audited and not merged.** It has no detector for failed requests, and it finds large faults only. Its detection power was measured with recorded answers and made-up increases, not with a real fault ([the detectors](docs/phase-6a/live-detection.md)).

**Phase 7 (failure injection and a benchmark of the detectors) is built on its own branch, independently audited and not merged.** On recorded and made-up data the detectors found every large injected increase of latency and tokens and every large loss of support in the answers. **They missed both degraded prompts of Phase 6 in all 40 fixture runs** (only one of the two lowers groundedness, and only a little). Small changes are mostly missed, and no detector reacts to failed requests. Live runs, one of each fault, showed the same ([results](docs/evidence/phase-7/results.md)).

| Exists today | Does not exist yet |
|---|---|
| A versioned event contract, a validator and a Python SDK | Evaluation of live traffic, and a judge validated by people |
| An ingestion API, a Redis queue, a worker and PostgreSQL | Detection of slow drift, and of anything that nobody declared a baseline for |
| A sample question-answering application with traces, using a local model or a stub | Deployment or rollback of a release |
| Metrics, alert rules, four Grafana dashboards and a read-only query API | DriftWatch's own user interface |
| Offline evaluation of the sample application with a small dataset, and a release gate that compares two versions | A gate decision that rests on a judge's verdict |
| Optional capture of content, off by default, with redaction and a retention time | Sending alerts to anyone, and acknowledging or closing them |
| Detectors of latency, token usage and lexical groundedness on live traffic, with alerts in a read-only API | A proof that they find faults of real operation |

## Getting the code

Prerequisites:

- Git: see the [official downloads](https://git-scm.com/downloads).
- uv **0.13.17**: see the [official installation instructions](https://docs.astral.sh/uv/getting-started/installation/). Other uv versions are refused.

You do not need to install Python. The project pins its own version and uv downloads it.

```text
git clone https://github.com/dhrv9023/driftwatch2.git
cd driftwatch2
```

## Set up

The commands are the same in PowerShell on Windows and in a shell on Linux. Run them in the repository folder:

```text
uv sync --locked --all-packages
uv run --locked poe check
uv run --locked poe build
uv run --locked poe verify-wheel
```

| Command | What it does |
|---|---|
| `uv sync --locked --all-packages` | Installs the exact versions from `uv.lock` into `.venv` |
| `uv run --locked poe check` | Checks format, lint, types and documents, then runs the tests that need no Docker |
| `uv run --locked poe build` | Builds the Python packages into `dist/` |
| `uv run --locked poe verify-wheel` | Installs the built packages into a temporary environment and checks them there |

No paid service or API key is needed.

## Run it

This needs Docker with Linux containers, and about 3.8 GiB of memory for it. Everything listens on `127.0.0.1` only.

1. Make a token for the project `sample-rag`. It is printed once, with its hash:

   ```text
   uv run --locked poe new-token sample-rag
   ```

2. Set five variables in your shell, never in a tracked file:

   | Variable | Value |
   |---|---|
   | `DRIFTWATCH_REDIS_PASSWORD`, `DRIFTWATCH_DATABASE_PASSWORD`, `DRIFTWATCH_DATABASE_OWNER_PASSWORD` | three different random texts, 16 characters or more. Only PostgreSQL and the migration get the last one; coming from an older version, see [the release gate](docs/phase-6/release-gate.md#the-two-database-roles) |
   | `DRIFTWATCH_PROJECT_TOKEN_HASHES` | the printed entry, `{"sample-rag": "..."}` |
   | `DRIFTWATCH_SAMPLE_API_TOKEN` | the printed token |

3. Start all services, with the stub in place of a model:

   ```text
   docker compose --profile sample --profile observe up --build --wait
   ```

4. Ask the sample application something:

   ```text
   curl -s http://127.0.0.1:8100/v1/ask -H "content-type: application/json" -d "{\"question\": \"How long does Prometheus keep samples by default?\"}"
   ```

   In Windows PowerShell 5.1, write `curl.exe` and put the JSON in a file (`-d "@question.json"`), because that shell changes the quotation marks.

| Address | What it shows |
|---|---|
| `http://127.0.0.1:3000` | Grafana dashboards, read-only, no login. New figures need about 20 s |
| `http://127.0.0.1:9090/alerts` | Alert rules in Prometheus |
| `http://127.0.0.1:16686` | Traces in Jaeger |
| `http://127.0.0.1:8000/v1/alerts`, `/v1/detectors` | [Alerts and the state of the detectors](docs/phase-6a/live-detection.md); the same token. Without a declared baseline every detector says `insufficient_data` |
| `http://127.0.0.1:8000/v1/summary` | [Query API](docs/phase-4/query-api.md); needs the token as `Authorization: Bearer ...` |

`docker compose --profile sample --profile observe down` stops it; with `--volumes` the stored data is deleted as well. To use a real model, see [the sample application](docs/phase-3/sample-rag.md).

## Evaluate offline

```text
uv run driftwatch eval run --dataset datasets/rag
```

Runs 15 questions through the sample application's own pipeline and scores retrieval, citations, groundedness, relevance and reference facts. It needs no container; with the default stub it needs no model either, and then the figures only show that the machinery works. What each figure means and what it cannot say: [docs/phase-5/evaluation.md](docs/phase-5/evaluation.md). `uv run driftwatch health` asks whether the API is ready.

## Compare two releases

```text
uv run driftwatch release check --baseline sample-rag@1 --candidate sample-rag@2 --dataset datasets/rag --policy release/policies/sample-rag-1.json
```

Asks both releases the same questions several times, compares quality, cost and latency under a policy, and ends with exit code 0 (pass), 10 (regression), 11 (invalid) or 12 (inconclusive). It needs PostgreSQL and two registered releases. How to set that up, what the figures mean and what they cannot say: [docs/phase-6/release-gate.md](docs/phase-6/release-gate.md).

## Measure the detectors

```text
uv run --locked poe benchmark-fixture --output benchmark-1
```

Injects known faults (slower answers, more tokens, answers without support) into recorded traffic, runs the live detectors over it on a simulated clock, and writes what they found, missed and reported wrongly, with intervals. It needs the PostgreSQL of the stack and the passwords from `.env` in the environment; it works in throwaway databases and never opens yours. No model is needed. **It shows how these detectors do on these injected faults, not on faults of real operation**, and it compares DriftWatch with no other product. How to read it: [docs/phase-7/benchmark.md](docs/phase-7/benchmark.md).

## Try the validator

Save this as `try_it.py` in the repository folder (Git and the checks ignore that name) and start it with `uv run --locked python try_it.py`:

```python
from driftwatch_core.validation import validate_json_text

for error in validate_json_text('{"schema_version": "1.0"}').errors:
    print(error.code, error.path)
```

It prints one `missing_field` line for each required field that is missing.

## Settings

Settings come from environment variables or an optional `.env` file. [.env.example](.env.example) lists all of them. An invalid or unknown `DRIFTWATCH_` name stops startup.

## Privacy

- Prompts, responses and documents are rejected unless content capture is switched on for that project. It is off by default, and an event cannot switch it on.
- Captured text is redacted before it is queued. Redaction [finds shapes, not secrets](docs/phase-4/redaction.md). The worker clears stored content after 30 days. Database backups, the PostgreSQL write-ahead log and, until Redis rewrites it, the append-only file of Redis are not covered.
- **Never put a secret into an event's `attributes`.** They are meant for non-sensitive metadata and are stored for every project. Known shapes are redacted before the event is queued, but rows from before Phase 5 stay as they were sent.
- Validation and configuration errors never contain the submitted value.
- Logs replace the values of sensitive field names. This is a safety net: it cannot recognise a secret inside a message.
- Secrets are never committed. The CI workflow scans for them.

## Repository layout

| Path | Contents |
|---|---|
| `packages/` | Contract and settings (`core`), storage and metrics (`ingest`), model providers (`providers`), offline evaluation (`evaluations`), detectors (`detection`), the detector benchmark (`benchmark`), the SDK (`python-sdk`) |
| `apps/` | The API, the worker, the detector runner, the sample application and the command `driftwatch` |
| `datasets/` | The evaluation dataset |
| `benchmarks/` | Failure scenarios, splits, and the ledger of the held-out split |
| `infra/` | Configuration of the Collector, Prometheus and Grafana |
| `migrations/` | The database schema |
| `examples/` | Using the SDK |
| `tests/` | Unit, contract and integration tests |
| `scripts/` | Checks, proofs and measurements |
| `.github/workflows/` | The automated checks |
| `docs/` | Plan, decisions, contract and evidence |

## Evidence

Each development step records the real output of its checks in `docs/evidence/`. Every result has a label that says how it was obtained:

| Label | Meaning |
|---|---|
| `stub` | Obtained with a stand-in for a real component |
| `fixture` | Obtained with prepared test data, or by a static check |
| `live-model` | Obtained with a real model |

Anything that was not run is listed as NOT RUN.

## Documentation

- [docs/CONTRACT.md](docs/CONTRACT.md): the event format and the error codes
- [docs/phase-5/evaluation.md](docs/phase-5/evaluation.md): offline evaluation, its metrics, denominators and limits
- [docs/phase-6a/live-detection.md](docs/phase-6a/live-detection.md): detectors, baselines, states and alerts
- [docs/phase-4/query-api.md](docs/phase-4/query-api.md) and [docs/phase-4/metrics.md](docs/phase-4/metrics.md): reading the figures, and what they mean
- [CONTRIBUTING.md](CONTRIBUTING.md): how to work on the project
- [docs/ROADMAP.md](docs/ROADMAP.md): the plan, phase by phase
- [docs/PHASE_GATES.md](docs/PHASE_GATES.md): what each phase must prove
- [docs/ADR/](docs/ADR/README.md): decisions with their reasons. An accepted decision overrides the roadmap
