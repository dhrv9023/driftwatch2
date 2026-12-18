# ADR-0012: Repository hygiene and repository actions

- **Status:** Accepted, 2026-12-18. Approved by the project owner in conversation on that date. The actions below were executed on that date (see the execution record). **Nothing was committed or pushed.**
- **Date:** 2026-12-14 (written as Proposed); 2026-12-18 (accepted and executed)

## Context

Audit findings at the time (docs/BASELINE_REPORT.md section 1, as recorded then):

- The directory was not a Git repository. The owner then ran `git init` (branch `main`) and made commit `50eae5e`.
- Files on disk were `claude.md` and `docs/roadmap.md`, while CLAUDE.md and the roadmap refer to `CLAUDE.md` and `docs/ROADMAP.md`. This works on Windows (case-insensitive) but not on case-sensitive systems (Linux CI, Docker bind mounts, and potentially tool discovery - UNVERIFIED).
- `claude.md` used CRLF line endings; `docs/roadmap.md` used LF.
- `user.name`, `user.email` and `core.autocrlf` were unset in the global Git config of the office laptop.

In the audit answers the project owner approved the rename, `git init`, and the hygiene changes. The Phase 0 documentation prompt then restricted that session to **documentation only** (no config files, no edits to the roadmap, no commit). These two instructions conflicted on timing, so the actions were **deferred**, not abandoned. On 2026-12-18 the owner gave the explicit instruction to carry them out.

## Decision

1. `git init`: done by the owner before this ADR was accepted. The default branch is `main`; confirmation of that name remains an owner point (PRODUCT_REQUIREMENTS section 9).
2. Case-only rename of `claude.md` to `CLAUDE.md` and `docs/roadmap.md` to `docs/ROADMAP.md`, through a temporary name because a case-only rename needs two steps on Windows for Git to record it. File contents are not changed.
3. Add a `.gitattributes` (to normalise line endings) and a `.gitignore`. This ADR fixes their purpose, not their contents: the contents are minimal, were chosen by Claude, and are for the owner to review.
4. The owner creates the GitHub repository (Claude cannot) and adds the remote. Visibility is TBD.
5. The owner sets the Git identity on each machine. Claude does not set or invent one.
6. No commit or push happens unless the owner asks (CLAUDE.md).
7. All documents refer to `CLAUDE.md` and `docs/ROADMAP.md`. Sections of docs/BASELINE_REPORT.md recorded before the rename keep the names as recorded.

## Execution record (2026-12-18)

| Item | Result |
|---|---|
| 1 | `git init` done by the owner (branch `main`); commits `50eae5e` and `ca6046a` exist |
| 2 | Done: `git mv claude.md claude.md.tmp`, `git mv claude.md.tmp CLAUDE.md`, and the same for `docs/roadmap.md` to `docs/ROADMAP.md`. Git reports both as renames with 0 changed lines; the committed content hashes are unchanged (docs/BASELINE_REPORT.md section 8.4) |
| 3 | Done: `.gitattributes` (`* text=auto`) and `.gitignore` (secrets, Python, Node, logs, editor and OS files) created; `git status --short` shows both as ` A` (intent-to-add, `git add -N`), not committed. On 2026-12-18 `.gitignore` also gained entries for local service data (`*.rdb`, `appendonlydir/`, `pgdata/`) |
| 4 | Not done: the owner's |
| 5 | Not done by Claude. Home: set. Office: unset at the 2026-12-18 re-probe |
| 6 | Honoured: nothing committed or pushed |
| housekeeping | On 2026-12-18 this file was renamed from `0012-repository-hygiene-and-pending-actions.md` to `0012-repository-hygiene-and-repository-actions.md` so that the name matches the title (`git mv`; links updated) |

## Alternatives rejected

- **Leave names as they are:** works only on Windows; fragile for CI.
- **Rename in the original documentation-only Phase 0 session despite the constraint:** would contradict the owner's later, more specific instruction. (It was done on the owner's explicit instruction instead.)
- **Rename using plain `git mv` in one step:** unreliable for case-only renames on case-insensitive file systems.
- **`* text=auto eol=lf` in `.gitattributes`:** would force LF in every working tree, including Windows checkouts, which the owner has not asked for; `* text=auto` normalises the stored form and leaves the working-tree choice to `core.autocrlf`.

## Consequences

- The renames are staged and the two new files are intent-to-add, so the working tree differs from `HEAD` until the owner commits.
- The on-disk bytes of `docs/ROADMAP.md` are CRLF (the checkout applies `core.autocrlf=true`), so a SHA-256 of the file on disk differs from the LF value recorded in docs/BASELINE_REPORT.md section 1; the committed blob hashes match. This is a line-ending effect of the checkout, not an edit (section 8.4).
- Case-sensitivity on Linux CI is not yet proven, because nothing is pushed.

## Migration path

Not applicable (no history to rewrite; the renames are the first change recorded under the new names).
