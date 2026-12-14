# ADR-0012: Repository hygiene and pending repository actions

- **Status:** Proposed. **Actions below are pending and have NOT been executed.**
- **Date:** 2026-12-14

## Context

Audit findings (docs/BASELINE_REPORT.md):

- The directory is not a Git repository.
- Files on disk are `claude.md` and `docs/roadmap.md`, while CLAUDE.md and the roadmap refer to `CLAUDE.md` and `docs/ROADMAP.md`. This works on Windows (case-insensitive) but not on case-sensitive systems (Linux CI, Docker bind mounts, and potentially tool discovery - UNVERIFIED).
- `claude.md` uses CRLF line endings; `docs/roadmap.md` uses LF.
- `user.name`, `user.email` and `core.autocrlf` are unset in the global Git config.

In the audit answers the project owner approved the rename, `git init`, and the hygiene changes. The Phase 0 documentation prompt then restricted this session to **documentation only** (no config files, no edits to docs/ROADMAP.md, no commit). These two instructions conflict on timing, so the actions are **deferred**, not abandoned.

## Decision

Execute the following only when the owner gives an explicit instruction in a later prompt:

1. `git init` with a default branch name chosen by the owner (name **TBD**).
2. Case-only rename of `claude.md` to `CLAUDE.md` and `docs/roadmap.md` to `docs/ROADMAP.md`. On Windows a case-only rename needs a two-step rename (through a temporary name) so Git records it correctly. File contents are not changed.
3. Add a `.gitattributes` (to normalise line endings) and a `.gitignore`. These are config and belong to Phase 1.
4. The owner creates the GitHub repository (Claude cannot) and adds the remote. Visibility is TBD.
5. The owner sets the Git identity on each machine. Claude does not set or invent one.
6. No commit or push happens unless the owner asks (CLAUDE.md).
7. Until the rename is done, all documents refer to `docs/roadmap.md` as it exists on disk and note the casing difference.

## Alternatives rejected

- **Leave names as they are:** works only on Windows; fragile for CI.
- **Rename now despite the documentation-only constraint:** would contradict the owner's later, more specific instruction.
- **Rename after `git init` using plain `git mv` in one step:** unreliable for case-only renames on case-insensitive file systems.

## Consequences

- Phase 1 begins with these actions as its first, owner-approved step.
- The SHA-256 of both existing files is recorded in docs/BASELINE_REPORT.md so a later rename can be shown to preserve content.

## Migration path

Not applicable (no history yet).
