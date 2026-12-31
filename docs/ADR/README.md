# Architecture Decision Records

An **Accepted** ADR overrides docs/ROADMAP.md (CLAUDE.md). A **Proposed** ADR does not override anything until the project owner accepts it.

Each ADR records: context, decision, alternatives rejected, consequences. Amendments to the roadmap also record the reason, impact, migration path and affected phase gates.

| ADR | Title | Status | Origin |
|---|---|---|---|
| [0001](0001-live-llm-detectors.md) | Live LLM detectors before the failure benchmark | Accepted | Amendment A1 |
| [0002](0002-basic-alert-model-before-phase-7.md) | Basic alert model ahead of Phase 7 | Accepted | Amendment A2 |
| [0003](0003-classical-ml-scenarios-to-phase-8.md) | Classical-ML benchmark scenarios move to Phase 8 | Accepted | Amendment A3 |
| [0004](0004-redis-aof-durability-and-no-trim-of-unprocessed.md) | Redis AOF, loss window, no trimming of unprocessed entries | Accepted | Amendment A4 |
| [0005](0005-release-gate-aa-repeats-uncertainty.md) | Release gate: A/A test, repeat runs, uncertainty | Accepted | Amendment A5 |
| [0006](0006-judge-minimum-accuracy-and-advisory-status.md) | Judge minimum accuracy fixed before held-out testing; advisory below it | Accepted | Amendment A6 |
| [0007](0007-release-scoping-v1-v1.1-v1.2.md) | Release scoping v1 / v1.1 / v1.2 | Accepted | Amendment A7 |
| [0008](0008-docker-compose-from-phase-2.md) | Docker Compose from Phase 2 | Accepted | Amendment A8 |
| [0009](0009-stack-and-service-topology.md) | Stack and service topology | Accepted | Phase 0 |
| [0010](0010-local-first-inference-and-provider-boundary.md) | Local-first inference and provider boundary | Accepted | Phase 0 |
| [0011](0011-two-machine-development-model.md) | Two-machine development model | Accepted | Phase 0 |
| [0012](0012-repository-hygiene-and-repository-actions.md) | Repository hygiene and repository actions | Accepted (actions executed 2026-12-18) | Phase 0 |
| [0013](0013-defer-frontend-toolchain-to-phase-10a.md) | Defer frontend toolchain to Phase 10A | Accepted | Phase 0 (delegated) |
| [0014](0014-sample-use-cases.md) | Sample use cases | Accepted | Phase 0 (delegated) |
| [0015](0015-postgresql-outage-does-not-consume-retry-budget.md) | A PostgreSQL outage must not consume the event retry budget | Accepted | Phase 0 follow-up (completion report section 10) |
| [0016](0016-scope-decisions-from-phase-0-remediation.md) | Scope decisions recorded during Phase 0 remediation | Accepted | Phase 0 closing audit |
| [0017](0017-phase-1-engineering-decisions.md) | Phase 1 engineering decisions | Accepted | Phase 1 planning |
| [0018](0018-phase-2-ingestion-decisions.md) | Phase 2 ingestion decisions | Accepted (2026-12-22) | Phase 2 planning |
| [0019](0019-phase-3-decisions.md) | Phase 3 decisions | Accepted (2026-12-26) | Phase 3 planning |
| [0020](0020-phase-4-decisions.md) | Phase 4 decisions | Accepted (2026-12-26) | Phase 4 planning |
| [0021](0021-phase-5-decisions.md) | Phase 5 decisions | Accepted (2026-12-27) | Phase 5 planning |
| [0022](0022-phase-6-decisions.md) | Phase 6 decisions | Accepted (2026-12-28) | Phase 6 planning |
| [0023](0023-phase-6a-decisions.md) | Phase 6A decisions | Proposed (standing delegation, owner review pending) | Phase 6A planning |
| [0024](0024-phase-7-decisions.md) | Phase 7 decisions | Proposed (standing delegation, owner review pending) | Phase 7 planning |

## Conventions

- File name: `NNNN-short-title.md`. Numbers are never reused.
- Statuses: Proposed, Accepted, Superseded (with a link to the replacing ADR), Rejected.
- Numeric parameters that are not yet decided are written `TBD (Phase N)` and are never given placeholder values.
- The roadmap file is `docs/ROADMAP.md` and the standing rules file is `CLAUDE.md`. Both were renamed from lowercase on 2026-12-18 (ADR-0012).
- Accepted ADRs 0001-0016 were approved by the project owner (0001-0008 as amendments A1-A8 on 2026-12-14; 0009-0016 in conversation on 2026-12-18). ADR-0017 was approved in conversation on 2026-12-20. ADR-0019 was written under standing delegation on 2026-12-25 and accepted by the owner on 2026-12-26. ADR-0020 was written under standing delegation and accepted by the owner on 2026-12-26. ADR-0021 was written under standing delegation and accepted by the owner on 2026-12-27. ADR-0022 was written under standing delegation and accepted by the owner on 2026-12-28; its addendum holds later decisions of the builder whose review is pending.
