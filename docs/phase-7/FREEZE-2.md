# Phase 7: the second freeze

**DELEGATED criterion, owner review pending.** Written on 2027-01-01, before the fixture set is run on the held-out split for the second time. Nothing here is edited afterwards. The first freeze, [FREEZE.md](FREEZE.md), stays as it was; its `freeze.json` is in the Git history at `8339f6e`.

## Why there is a second one

The first held-out run of the fixture set ended after 156 s with a `TypeError` of the harness. One recorded answer to the prompt `degraded-2` is a failed call, and Phase 6 stored no duration for it. The question belongs to the held-out split, so the calibration could not meet it. **Nothing had been written or shown: no result of the fixture set was known when this was decided** (P7-D24).

By the [pre-registration](PREREGISTRATION.md), section 7, a run whose process ended early is invalid, is listed, and is repeated once. This is that repeat; there is no third.

## What changed, and what did not

| Part | Before | Now |
|---|---|---|
| runner, traffic, labels, metrics, intervals | `333d52cd743c4bb7ff5f3cc8efd627328894e4183426b440eb68329b741966a6` | `a12895a28085e57b023daf46ff504e1b5a44128f85980a7a214807eaa70b167b` |
| pre-registration, splits, detector configurations, all ten scenarios | as in the first freeze | **the same, every hash** |
| the file `freeze.json` | `d93be4df63a2474748ed335401aaf003b60241fa29f8ddf94ccb7c6aeb525910` | `c989fa654645fd6658fecc165587d800b7f8f9b7f1e7d2717c7a2918e51edd80` |

The repair, `bd6f1f1`: an unknown duration stays unknown, so the request is counted as failed and gives no time. Besides, an error in one run now makes that run invalid and no longer ends the set.

**The whole calibration was run again: 185 of 185 runs are equal to those of the first one.** So the repair changes nothing but the case that had failed.

The synthetic set is not run again. Its held-out result was complete before the failure, it uses no recorded answer, and it keeps the first freeze.
