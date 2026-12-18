# ADR-0015: A PostgreSQL outage must not consume the event retry budget

- **Status:** Accepted, 2026-12-18. Written the same day as Proposed; approved by the project owner in conversation on that date.
- **Date:** 2026-12-18
- **Overrides:** docs/ROADMAP.md Phase 2 (worker retry and dead-letter behaviour): the roadmap's "retry and backoff" no longer means one counter for every failure
- **Affected phases:** 2 (primary), 4 (alerting on backlog), 11A (restart-under-load)
- **Related:** ADR-0004 (Redis durability, no trimming of unprocessed entries), ADR-0009 item 4 (accept path depends on Redis only), PHASE_GATES P2-4 and P2-7, ARCHITECTURE section 5

## Context

The worker reads an event from the Redis stream, persists it to PostgreSQL in one transaction, and acknowledges only after commit (ADR-0004). A failed event is retried and, when retries are exhausted, moved to the dead-letter stream with a reason.

The failure cases differ in kind:

- **Message-specific:** this event cannot succeed however often it is retried (for example it fails re-validation, or violates a constraint other than the unique `event_id`).
- **Infrastructure:** PostgreSQL is down, unreachable, or timing out. Every event fails during the outage, including events that are perfectly valid.

If both kinds share one retry counter, a database outage long enough to exhaust the budget dead-letters every healthy event that happened to be in flight, and the system loses the ability to say "nothing is wrong with these messages". When this ADR was written, the completion report (docs/evidence/phase-0/completion-report.md, section 10) recorded that the policy existed only as a design statement in ARCHITECTURE section 5 and PHASE_GATES P2-4, with no ADR behind it. This ADR is that decision.

## Definitions used by this ADR and the gates

- **Poison message:** a message that fails for a **non-transient** reason, one that cannot succeed on retry, and is moved to the dead-letter stream **with a recorded reason**. An infrastructure outage is never a reason to treat a message as poison.
- **Stable error code:** defined once, in PHASE_GATES P1-6 (the documented, versioned error-code list of the API contract). The recorded dead-letter reason uses these codes.

## Decision

1. The worker **classifies every failure** as `transient-infrastructure` (PostgreSQL or Redis unreachable, connection refused, timeout, a failed health probe, a serialisation or deadlock failure that the database itself says is retryable) or `message-specific` (everything the contract and the schema define as invalid for that event). The classification table is a documented artefact of Phase 2.
2. **Only `message-specific` failures count against an event's retry budget.** A `transient-infrastructure` failure leaves the attempt counter unchanged.
3. During an infrastructure failure the worker **leaves the entry pending**, does not dead-letter it, and backs off with its own bounded delay (values TBD, Phase 2). It keeps probing the dependency and resumes when it recovers.
4. The ingestion API keeps accepting events into Redis while PostgreSQL is down (ADR-0009 item 4); readiness reports **degraded**, not failed. Back-pressure at the stream size guard still applies (ADR-0004), so an outage cannot grow the stream without bound.
5. The attempt counter is **owned by DriftWatch**, not read from Redis's pending-entry delivery count, because that count rises on every redelivery whatever the cause.
6. Numbers (retry count, backoff, outage backoff, probe interval) are `TBD (Phase 2)` and are fixed before any result that depends on them is seen (PHASE_GATES section 1, rule 5).

## Alternatives rejected

| Alternative | Why rejected |
|---|---|
| **One retry counter for all failures** (the roadmap's literal wording) | A long enough outage dead-letters healthy events. It also makes the dead-letter stream a record of outages instead of bad messages |
| **Use Redis's delivery count as the budget** | It increments on every redelivery, including those caused by an outage or a killed worker, so it cannot tell the two kinds apart |
| **Retry forever with no classification** | A genuinely bad message would block or loop indefinitely and never reach the dead-letter stream |
| **Dead-letter everything after an outage and replay it by hand** | Healthy events need manual intervention after every outage; ordering and reconciliation are harder to prove |
| **Stop the workers whenever PostgreSQL is down** | Hides the outage from the consumer group and from the "oldest pending age" metric (P4-6); a stopped worker also cannot detect recovery |

## Consequences

- The worker needs a failure classifier and a persisted attempt counter, both new Phase 2 work.
- A message-specific failure that surfaces as a connection-type error would be misclassified as infrastructure and retried without limit. The classifier must be tested against the real driver errors; a safeguard for this case is **TBD (Phase 2)**, and no value is invented here.
- Backlog and oldest-pending-age alerts (P4-6) are the signal that an outage is happening, since nothing is dead-lettered.
- Reconciliation counts (accepted, persisted, dead-lettered, pending) must still balance after an outage (ARCHITECTURE section 4).

## Tests that prove it

| Test | Expected result | Gate |
|---|---|---|
| PostgreSQL stopped while the worker holds pending events, for longer than the retry budget would have allowed; then restarted | All events persisted exactly once; **zero** dead-lettered; attempt counters unchanged | P2-4 (a) |
| Same outage with the API still receiving | API keeps returning "accepted" and readiness reports degraded (P2-7); after recovery the backlog drains to zero pending and reconciliation (accepted, persisted, dead-lettered, pending) balances (P2-4 (b)) | P2-7 and P2-4 (b) |
| A message that is invalid for a non-transient reason, sent before and during an outage | It is dead-lettered after the outage with a recorded stable error code and is not counted as an outage casualty | P2-4 (c) |
| Unit tests over the classification table using the real driver exceptions (connection refused, timeout, constraint violation, schema failure) | Each error maps to the documented class | P2-4 (d) |
| Redis unavailable (separate from this ADR) | API returns a retryable error and never "accepted" | P2-7 |

These tests do not exist yet; Phase 2 writes them. Nothing here is a result.

## Migration path

None (no existing code).
