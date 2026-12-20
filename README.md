# DriftWatch

DriftWatch is intended to become a local-first platform that shows how an application built on language models behaves over time: whether requests fail or slow down, whether answer quality drops, and whether a new prompt or model is safe to release.

**Status: Phase 1, the foundation. There is nothing to run as a service yet.**

| Exists today | Does not exist yet |
|---|---|
| A versioned event contract and a list of error codes | A server or API |
| A Python validator for events | A client SDK |
| Typed settings that reject invalid configuration | A database or queue |
| Structured logging with redaction | A dashboard |
| A CI workflow for Linux and Windows, with a secret scan | Model calls, evaluation, detection or alerts |

## Getting the code

Prerequisites:

- Git: see the [official downloads](https://git-scm.com/downloads).
- uv **0.13.17**: see the [official installation instructions](https://docs.astral.sh/uv/getting-started/installation/). Other uv versions are refused.

You do not need to install Python. The project pins its own version and uv downloads it.

```text
git clone https://github.com/dhrv9023/driftwatch2.git
cd driftwatch2
git switch phase-1/foundation
```

The last command is needed while Phase 1 is not merged: the default branch, `main`, holds the planning documents only.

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
| `uv run --locked poe check` | Checks format, lint and types, then runs the tests |
| `uv run --locked poe build` | Builds the Python package into `dist/` |
| `uv run --locked poe verify-wheel` | Installs the built package into a temporary environment and checks it there |

No paid service or API key is needed.

## Try the validator

Save this as `try_it.py` and start it with `uv run --locked python try_it.py`:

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
- Validation and configuration errors never contain the submitted value.
- Logs replace the values of sensitive field names. This is a safety net: it cannot recognise a secret inside a message.
- Secrets are never committed. The CI workflow scans for them.

## Repository layout

| Path | Contents |
|---|---|
| `packages/core/` | The `driftwatch-core` Python package, including the contract files |
| `tests/` | Unit and contract tests |
| `scripts/` | The wheel check |
| `.github/workflows/` | The automated checks |
| `docs/` | Plan, decisions, contract and evidence |

## Evidence

Each development step records the real output of its checks in `docs/evidence/`. Every result has a label that says how it was obtained:

| Label | Meaning |
|---|---|
| `stub` | Obtained with a stand-in for a real component |
| `fixture` | Obtained with prepared test data, or by a static check |
| `live-model` | Obtained with a real model |

There is no `live-model` result yet. Anything that was not run is listed as NOT RUN.

## Documentation

- [docs/CONTRACT.md](docs/CONTRACT.md): the event format and the error codes
- [CONTRIBUTING.md](CONTRIBUTING.md): how to work on the project
- [docs/ROADMAP.md](docs/ROADMAP.md): the plan, phase by phase
- [docs/PHASE_GATES.md](docs/PHASE_GATES.md): what each phase must prove
- [docs/ADR/](docs/ADR/README.md): decisions with their reasons. An accepted decision overrides the roadmap
