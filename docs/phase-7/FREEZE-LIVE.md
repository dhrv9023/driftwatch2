# Phase 7: the freeze of the live runs

**DELEGATED criterion, owner review pending.** Written on 2027-01-01, after the live calibration and before the live held-out session. Nothing here is edited afterwards. The machine-readable form is [benchmarks/freeze-live.json](../../benchmarks/freeze-live.json); the live script refuses the held-out split if anything in it has changed.

## The rule and what it gave

The [pre-registration](PREREGISTRATION.md), section 9: the calibration may only remove a fault whose positive windows cannot be evaluated, and it changes no value. **Every window of all five blocks was judged, so all faults stay**, the two that were missed included. Nothing was tuned. What the calibration found: [results.md](../evidence/phase-7/results.md), section 5.

## What is frozen

| What | SHA-256 |
|---|---|
| pre-registration | `9404ef8b1184df9cf86673216a48d3579d40603882d6e811ae86254ceff3b654` |
| live script, faults, course, scoring | `978a95d0bcd307dc3918270e979f3b8fffa93ddc8a730982033144a81ffa63c1` |
| splits | `6af4c6480102a120d3835e48a3a2f7af18dafc3c59946ac47f4d4c6414bc5548` |
| the four detector configurations | as in [FREEZE.md](FREEZE.md) |
| scenario `live-no-fault@1` | `e9eb89af922517a38c3f646de1f5e104b95d297eccbe64a625c6bb9d934088d5` |
| scenario `live-latency-increase@1` | `8eca6235a825b32bd66cacdf90afa989fe9e3922968c520f9b839491658e5de5` |
| scenario `live-token-increase@1` | `f1f307825981a5989f4d5e6c61d740324da3a21f01bec0b6e5539b41cdc19719` |
| scenario `live-retrieval-degradation@1` | `2865d55d2acf953851fa0bb9146081b74bb1a56ebb096176cbbb8c8ead26c413` |
| scenario `live-prompt-regression@1` | `9a4a467201b5b045e05623e6a59e4b0e97d70ce05e7d97096e411514abfa1f35` |
| the file `freeze-live.json` | `f1c9fa7eae8d27821cd8923b78e0c17561e78c1b9fa1c73b9201767686afdeca` |

## What happens next

One session on the held-out split, about 3.5 hours, one run of each fault and one without a fault. **One run is one event, so no share and no verdict follows from it.** Then the five candidates of the release gate, as the table in section 8 of the pre-registration names them.
