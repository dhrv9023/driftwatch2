# ADR-0021: Phase 5 decisions (evaluation engine, judge validation, contract 1.1, registry v2)

- **Status:** **Accepted by the owner** (2026-12-27; see the addendum of that date). Written the same day under standing delegation.
- **Date:** 2026-12-27
- **Deciders:** the builder, under the owner's delegation for Phase 5
- **Affected gates:** P5-1 to P5-13

## Context

Phase 5 evaluates answers offline and checks a local judge against labels. The roadmap asks for labels from a person; they were made by an AI in the end (item 8, D24). The owner approved registry v2 and contract 1.1 as its first task (ADR-0020, addendum) and requires that chunking is frozen before a label exists (ADR-0019, addendum). ADR-0006 fixes the rule for the judge and leaves its metrics, values, sample size and interval to this phase.

## Decision

The decisions D1 to D24, each with the rejected alternative, the reason, the consequence and the cost of reversal, are in [docs/phase-5/PLAN.md](../phase-5/PLAN.md) section 3. The ones that later phases build on:

1. **Contract 1.1 adds five optional fields and nothing else** (D3, D4). A producer's estimate has fields of its own, so a measured count keeps its meaning. A billed cost is decimal text with a currency.
2. **Registry v2 keeps all 17 codes of v1 and adds four** (D1). Released files are never edited; their hashes are pinned in tests (D6).
3. **Chunking is frozen** under a versioned id that every item, label file and run record carries (D7): `ck1-502a9c2e3d73a75c`, algorithm 1, at most 1,200 characters, 150 characters of overlap, 137 chunks. The SHA-256 of every chunk is committed, and a test fails if a text, an id or a setting changes. Frozen on 2026-12-27, before any item or label existed.
4. **A result always shows numerator, denominator, state and the `advisory` flag** (D13). Failures stay in the denominator. There is no combined score.
5. **The judge is optional and advisory until it passes** the minimum in [JUDGE-VALIDATION.md](../phase-5/JUDGE-VALIDATION.md), which was committed before any item, label or run existed.
6. **The held-out set is evaluated once,** by a command that writes to a ledger before its first call (D19).
7. **Attributes are redacted on intake** (D21).

8. **The labels are made by an AI, at the owner's request** (D24, 2026-12-27, before any label existed). The judge can therefore not be TRUSTED: ADR-0006 asks for human labels, and that stays open.

## Alternatives rejected

- A flag instead of separate fields for estimated counts: a reader that ignores the flag takes an estimate for a measurement.
- Accuracy as the only binding metric: a judge that always says `supported` could pass on an unbalanced set.
- Letting a model split answers into claims: a second source of errors that no label covers.
- A web page for labelling: no source asks for one.

## Consequences

- A person still has to label, about four hours, before any judge can be TRUSTED.
- A weak judge is a possible and accepted outcome. Phases 6 and 6A then use deterministic metrics.
- Contract 1.1 and registry v2 stay unreleased, and can still change, until the owner tags the phase.
- A change of the corpus, the chunking or the category definitions makes the labels void.

## Migration path

Migrations 0004 (columns for contract 1.1) and 0005 (evaluation tables) add; they change no existing column. Reversal costs are in the plan.

## Addendum, 2026-12-27: accepted by the owner

The status changes from Proposed to Accepted: **accepted by the owner** on 2026-12-27, with all delegated decisions D1 to D24, the labels made by an AI (D24) among them. The text above is otherwise unchanged. Named in particular:

- **Minimums of the judge and pass marks of the evaluators:** accepted as set.
- **D11:** the 20 questions q21 to q40 stay AI-drafted drafts.
- **D21:** the redaction of text attributes before storage is accepted. The gap that the audit found (F7: names such as `authorization` or `cookie`) is registered for Phase 6.
- **D24, the owner's own words,** 2026-12-27, 20:48 IST (UTC+05:30): "i will label anything later , currently everything has to be ai made i will make chages once the whoe project is made". Until a person has labelled the claims, the judge stays ADVISORY, and the gates P5-7 and P5-10 and the requirements RD4, RD5, RG2 and G7 stay open.
- **Not included:** P5-D25 (guard of the held-out records), decided after the independent audit. Its review is pending.
