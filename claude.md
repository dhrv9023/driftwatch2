# DriftWatch: standing rules

DriftWatch is an AI reliability, observability and evaluation platform.
The plan is docs/ROADMAP.md. Approved changes to it are recorded in docs/ADR/.
An accepted ADR overrides the roadmap.

## Working rules
- Implement only the phase I have explicitly approved. Never start the next one.
- Inspect before editing. Preserve uncommitted changes.
- Do not delete, rename or rewrite existing files without explaining why and getting approval.
- Never fabricate test results, command output, benchmarks or screenshots.
- Never report a skipped or unrun test as passed.
- Explain why before adding any dependency. Pin versions.
- Local-first: no paid API may be required. Ollama is the default runtime.
- Do not store raw prompts, responses or documents unless content capture is explicitly on.
- Never print or commit secrets.
- Do not commit or push unless I ask.
- If something is ambiguous or contradicts the roadmap, stop and ask.
- I must be able to defend this project in interviews: state the reason and the
  rejected alternative for every significant design decision.