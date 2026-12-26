# Phase 3 Stage D: the backlog rows, and what they showed

Rows are those of [PLAN.md](../../phase-3/PLAN.md) section 4. Home laptop, 2026-12-25, evidence kind `fixture`. "Old code fails" means: the test was run with the worker of commit `ad0cdb9`, failed, and passed again after the new worker was restored.

| # | Row | Outcome | Test |
|---|---|---|---|
| 3 | `verify-wheel` checks only core | Every wheel is installed alone in its own environment and all its modules are imported; the sample application's documents and checksums are read from the wheel | `poe verify-wheel`: 7 wheels |
| 4 | Clients that send during a Redis outage | 1,000 events, 4 clients, Redis stopped for more than 4 s. Nothing confirmed during the outage; every confirmed event stored once; counts balanced | `test_faults.py::test_clients_keep_sending_through_a_redis_outage` |
| 5 | Usage example against the real stack | Works; a wrong token gives a clear message and exit code 1 | `test_the_usage_example_works_against_the_stack` |
| 6 | F5 limits at the boundary | Single event, line in a batch, declared body, streamed body, batch count, rate, queue depth: accepted at the limit, refused one above | `tests/unit/test_limits.py` |
| 7 | F6 untested paths | Scheme, token form and length cap, SQLSTATE alone (57P01 to 57P03), pending list empty after a dead-letter move | `test_limits.py`, `test_classify.py`, `test_faults.py` |
| 9 | F9 stop request during a PostgreSQL outage | **Fixed.** The worker leaves in seconds with exit code 0; the entries stay pending and are stored later. Old code fails | `test_a_stop_request_ends_the_wait_for_postgres` |
| 10 | F10 retry behaviour | A connection closed by the server is replaced without an error. A refusal still takes up to 2 s (one retry, 1 s connection time-out each): accepted, because a shorter time-out would fail a slow but healthy Redis | `test_a_stale_redis_connection_is_replaced_without_an_error` |
| 11 | F11 image digests | Policy in [CONTRIBUTING.md](../../../CONTRIBUTING.md) | document |
| 12 | Dead-letter write that fails | **Two defects found and fixed**, see below. Old code fails | `test_a_refused_dead_letter_write_stops_nothing`, `test_a_full_redis_is_drained_without_more_memory` |
| 12 | Stop request between commit and acknowledgement | The batch is finished: 50 stored, 0 pending, 0 duplicates | `test_a_stop_request_between_commit_and_acknowledgement` |
| 12 | Quote characters in names | Six hostile names stored exactly as sent | `test_quote_characters_are_stored_as_they_are` |
| 14 | VM memory sampler | **Replaced.** The cause of the old failure was not found: the old command ran for 45 s without a gap while containers started and stopped. The new one numbers its lines and refuses an incomplete record; killing it makes the run invalid | `test_vm_sampler.py`, `test_vm_sampler_live.py` |
| 15 | Unmapped Redis errors | A refusal for memory while counting the rate is `backpressure` (it was 500 `internal`). Permission and programming errors stay `internal` | `test_queue_errors.py` |

## Defect 1: a Redis above its memory limit could not be drained (S3, Phase 2 code, fixed)

While its memory use is above `maxmemory`, Redis refuses every command that may need memory, and with it the whole transaction it is in. The worker's acknowledgement also counts (`HINCRBY`), so it was refused; the worker stored the events, crashed with `OutOfMemoryError`, was restarted by Compose and started over. It could not even start again, because `XGROUP CREATE` is refused too. **No event was lost, but ingestion stayed blocked until somebody raised the limit.** The Phase 2 test raised the limit again before it drained the stream, so it did not see this.

It does not happen every time. A refused batch leaves the memory just below the limit, and then the counters are accepted: the closing audit filled the real 768 MB with large events and the worker did drain it. The blockade needs the use to be above the limit when the worker acknowledges, for example through client buffers. It was shown here with a lowered limit, not observed at 768 MB. With ordinary events the limit of 100,000 entries is reached first.

Now the worker acknowledges and deletes without counting, keeps the counts in memory and adds them as soon as Redis accepts them. The test holds Redis at a limit of 1 byte: 400 events are stored and settled under it. **Limit:** if the worker is killed before Redis accepts the counts, `poe reconcile` reports an imbalance. Rows are not affected.

## Defect 2: a dead-letter entry could vanish (S3, Phase 2 code, fixed)

A Redis transaction does not roll back. If the dead-letter key held another type, the write to it failed but the same transaction still acknowledged and deleted the entry. DriftWatch never creates such a key, so this needs a foreign write to its Redis. The worker now checks the key's type first, keeps the entry pending and goes on with the others.
