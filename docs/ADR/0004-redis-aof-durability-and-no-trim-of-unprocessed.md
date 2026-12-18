# ADR-0004: Redis AOF persistence, documented loss window, no trimming of unprocessed entries

- **Status:** Accepted (amendment A4, approved by the project owner 2026-12-14)
- **Date:** 2026-12-14
- **Overrides:** docs/ROADMAP.md Phase 2 §C ("Define bounded retention/trim behavior", line 343)
- **Affected phases:** 2 (primary), 4, 11A

## Context (reason for the amendment)

The audit found that nothing in the roadmap requires Redis persistence or forbids trimming entries that no worker has processed. A search of the roadmap finds no mention of AOF, RDB or any `MAXLEN`/`MINID` constraint. Phase 2's failure tests cover "Redis unavailable" (line 364) but not a Redis restart with data in the stream. Consequently an event could be accepted by the API and then lost on restart or by trimming, while the API response said "accepted".

## Decision

1. Redis runs with **AOF persistence enabled**, on a **named volume**, in every Compose profile that runs the stream (A8).
2. The **fsync policy is chosen in Phase 2 by measurement**, and the resulting **loss window is documented** in docs/ARCHITECTURE.md and the API docs. The numeric value is **TBD (Phase 2)** and follows from the chosen policy.
3. The documentation must distinguish: (a) clean restart (no loss expected), (b) crash or power loss (loss up to the documented window), and (c) the meaning of API "accepted" (appended to the stream; durable to the degree of the fsync policy).
4. **No trimming of unprocessed entries.** "Unprocessed" means not acknowledged by the consumer group, including entries delivered but pending and entries not yet delivered. Trimming is permitted only for entries already acknowledged. Time- or length-based trimming that ignores the consumer group is prohibited.
5. If the stream reaches its configured size guard (value TBD, Phase 2), the API applies **back-pressure** (rejects new events with a retryable error) rather than trimming. Silently dropping is never allowed.
6. Stream length, oldest pending age and consumer lag are exported as metrics (Phase 4) with alert thresholds TBD (Phase 4).
7. **Required test (Phase 2):** restart Redis under sustained load, in both clean-restart and kill variants. Afterwards, reconciliation must show that every event accepted before the documented loss window is present exactly once in PostgreSQL. The load level is TBD (Phase 2). The test is repeated at larger scale in Phase 11A.
8. Candidate for evaluation in Phase 2 (not decided here): making "accepted" wait for the AOF fsync (for example Redis `WAITAOF`, **UNVERIFIED** against the Redis version that will be pinned).

## Alternatives rejected

- **RDB snapshots only.** Rejected: the loss window is the snapshot interval, which is too coarse for an "accepted" response.
- **No persistence.** Rejected: loses the whole backlog on any restart.
- **Approximate length-based trimming (`MAXLEN ~`).** Rejected: it deletes the oldest entries regardless of consumer state.
- **PostgreSQL as the queue.** Viable, but rejected for v1 because the roadmap's stated goal is to demonstrate Redis Streams consumer-group semantics (ADR-0009).
- **Kafka or Redpanda.** Rejected: operational weight on a 16 GB home machine that also runs a local model.

## Consequences

- Higher write latency and disk use than a non-persistent setup; measured in Phase 2 and reported honestly.
- The API gains a back-pressure response; the SDK must treat it as retryable and surface it (no silent drops, Phase 2 §E).
- Back-pressure can reject events during sustained overload. That is a deliberate trade of availability for no loss.

## Migration path

None (no existing code). The decision is encoded in the Phase 2 Compose definition and tests.

## Affected phase gates

Phase 2 (new criteria P2-9 to P2-11), Phase 4 (backlog metrics and alerts), Phase 11A (large-scale restart test, reconciliation).
