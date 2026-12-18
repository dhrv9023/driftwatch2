# ADR-0010: Local-first inference and the optional-provider boundary

- **Status:** Accepted, 2026-12-18. Approved by the project owner in conversation on that date.
- **Date:** 2026-12-14 (written); 2026-12-18 (accepted)
- **Source:** roadmap principles 1-2 and Phase 3 §A; CLAUDE.md "Local-first: no paid API may be required. Ollama is the default runtime."

## Context

Every core workflow must run locally with no paid API. Model execution happens on the home machine (ADR-0011): an RTX 2050 with 4096 MiB VRAM and 15.2 GB RAM (VERIFIED 2026-12-18, docs/BASELINE_REPORT.md section 8.2). The office laptop has no GPU and 7.9 GB RAM, so it cannot run models (verified in docs/BASELINE_REPORT.md).

## Decision

1. **Ollama is the default and only required runtime.** It runs on the host by default; a container profile is optional (Docker-to-host networking is a known risk, RISK_REGISTER R-06).
2. A **minimal `ModelProvider` interface** covers: chat/generation, embeddings, model identity and capabilities, usage reporting and normalised timeout/error types (roadmap Phase 3 §A). The sample app and the judge depend only on this interface.
3. A **deterministic stub provider** is part of the contract. CI and the office laptop use it; no test that claims to be "live" may use it. The 2026-12-18 amendment of ADR-0011 makes it the default provider for day-to-day development.
4. **Optional providers** are separate adapters, isolated, never imported by core packages, never required, and non-blocking in CI.
5. Model identity records provider, tag and, where available, digest. A model without a recorded identity cannot be a baseline (roadmap Phase 6 §A).
6. Results are labelled `stub`, `fixture` or `live-model` everywhere they are stored or reported (supports roadmap Phase 7 and 6 requirements).
7. Actual models are chosen in Phase 3 by measurement on the home machine (memory use, tokens per second, ability to produce structured judge output). No model names or sizes are fixed in Phase 0.
8. Provider-reported usage is stored as measured; missing usage is `unknown`, not zero (roadmap Phase 4).

## Alternatives rejected

- **llama.cpp directly:** more setup and no model management layer; Ollama is simpler to document for a reviewer.
- **vLLM:** targets larger-GPU Linux deployments; a poor fit for 4 GB VRAM.
- **OpenAI-compatible endpoint as the only abstraction:** convenient, but model identity (digest) and embedding behaviour may differ from Ollama's native API (UNVERIFIED; to be checked in Phase 3). The interface may still use that endpoint internally.
- **A hosted API as default:** violates the no-paid-API rule.

## Consequences

- Live-model evidence can only be produced on the home machine (or a self-hosted runner), never on hosted CI (roadmap line 1018).
- GPU inference may be nondeterministic across runs; repeat runs and A/A tests (ADR-0005) are the response, not an assumption of determinism.
- A 4 GB VRAM limit probably restricts the model choices; this is a Phase 3 measurement item.

## Migration path

None (no existing code).
