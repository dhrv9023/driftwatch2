# ADR-0020: Phase 4 decisions (operational observability)

- **Status:** **Accepted by the owner** (2026-12-26; see the addendum of that date). Written the same day under standing delegation.
- **Date:** 2026-12-26
- **Deciders:** the builder, under the owner's delegation for Phase 4
- **Affected gates:** P4-1 to P4-11, P3-6 (its condition)

## Context

Phase 4 makes the stack observable: metrics, dashboards, alert rules, cost, and the query APIs F-17 and F-45. The roadmap and the gates leave open the exporters, the histogram buckets, the alert thresholds and their delivery, the pricing entries, the form of the query API, and 17 rows of the TBD register.

## Decision

The decisions D1 to D24, each with the rejected alternative, the reason, the consequence and the cost of reversal, are in [docs/phase-4/PLAN.md](../phase-4/PLAN.md) section 3. The ones that later phases build on:

1. **No exporter containers.** The API samples Redis and PostgreSQL itself, so the backlog stays visible while the worker is down or waits out an outage (ADR-0015).
2. **Figures by model and by project come from PostgreSQL through the query API, never from Prometheus labels.**
3. **Cost is computed when it is read**, from a versioned catalog file shipped with the code. The answer names the catalog version. Nothing about cost is stored with an event.
4. **`measured` means that the event carried the number. `estimated` means that DriftWatch calculated it. `unknown` means that it is missing**, and the value is then null, never zero.
5. **The query API lives under `/v1/`, uses the ingestion tokens, and only ever reads the token's project.**
6. **Failures without a registry code** (PostgreSQL unavailable, not found) use a separate `error` field. The released registry is not edited; new codes are proposed to the owner.

## Alternatives rejected

- `postgres_exporter` and `redis_exporter`: two more images and memory on a small machine, for a handful of numbers the API can read.
- Alertmanager: a delivery target is not named by the roadmap or a gate. Rules are visible in Prometheus and Grafana.
- Storing cost at ingestion: a corrected price would need a rewrite of history, and the result could not be reproduced from the catalog alone.

## Consequences

- With the API down, the queue gauges are missing; the alert for the API itself covers that case.
- Contract 1.0 cannot say that a producer estimated a token count, nor carry a cost billed by a provider. Both are recorded as gaps for the next contract version.
- Reversal: every decision is cheap to reverse except the response format of the query API once the UI of Phase 10A reads it.

## Addendum, 2026-12-26: D25, no partial figure is shown as a total (closing audit F2)

Decided by the builder under delegation, in the closeout that the owner ordered.

- **What was wrong.** The documents promise that a figure with a missing part is unknown, never a part shown as the whole. Three figures broke this. `local_compute_ms` of the summary and of the time series, and `local_compute_ms` of the request detail, added up the durations that existed. With more than 100 events of one request, `local_compute_ms` covered only the events shown, and `duration_ms` could come from one of several `request` events.
- **Decision.** Such a figure is `null` when a contributing event has no value or is not shown. Token totals and costs already worked this way. The summary's existing `duration_ms.events_without_value` says how many are missing. No field, unit, path, limit, default or error changes, and a figure whose parts all exist stays the same.
- **This changes what an existing endpoint answers:** a client can now get `null` where it got a number that was too small.
- **Rejected alternative:** changing the document to describe partial sums. The documented guarantee is the one that later phases rely on, and a sum that is too small looks like a fast system.
- **Reversal:** cheap before Phase 10A, costly afterwards, because the UI will read these fields.
- **Evidence:** [figures before and after](../evidence/phase-4/outputs/closeout-f2-figures.txt).

## Addendum, 2026-12-26: accepted by the owner

The owner accepted this ADR and the delegated decisions D1 to D24 and B1 to B17 on 2026-12-26. D25 carries out the owner's order to fix F2. Named in particular:

- **D10:** the three query endpoints.
- **D16:** ingestion tokens may also read their own project. **To be reconsidered before any shared or non-loopback deployment.**
- **D21:** anonymous, read-only Grafana, on loopback only. **To be changed before any shared or non-loopback deployment.**
- **D24:** ratified. The six older digests were not refreshed because Phase 4 could add only two images; the refresh is a Phase 5 task.
- **B17:** the criterion of P4-11, as registered in OBSERVABILITY-MEASUREMENT.md section 5.
- **D18 and contract 1.1:** a new error-registry version with `not_found`, `database_unavailable`, `query_timeout` and `query_busy`, and contract 1.1 with estimated token counts and a billed cost, are approved as the **first task of Phase 5**. Nothing is edited now, and the released 1.0 files are never edited.
- **Hard rule of P3-6 (ADR-0019 addendum):** lifted. Caveat: unusual forms of secrets can still be stored (closing audit F5), so capture should be limited to text that the owner could afford to expose.

Statements above that the review is pending describe the state before this addendum.
