# Phase 7 freeze: what the held-out split is run with

**DELEGATED criterion, owner review pending.** Written on 2027-01-01, after the calibration and before any held-out run. Nothing here is edited afterwards. The machine-readable form is [benchmarks/freeze.json](../../benchmarks/freeze.json), and the command refuses the held-out split if anything in it has changed.

## The rule and what it gave

The [pre-registration](PREREGISTRATION.md), section 7: a level is left out only if more than half of its positive windows could not be judged. A level is never left out because it was found or missed.

| Set | Runs | Invalid | Positive windows without a judgement | Levels left out |
|---|---|---|---|---|
| fixture | 130 | 0 | 0 | none |
| synthetic | 55 | 0 | 0 | none |

**Nothing was tuned.** No level, repeat, seed, detector value or line of the harness changed because of the calibration. [Every calibration result](../evidence/phase-7/results.md) is published.

## What is frozen

| What | SHA-256 |
|---|---|
| pre-registration | `9404ef8b1184df9cf86673216a48d3579d40603882d6e811ae86254ceff3b654` |
| runner, traffic, labels, metrics, intervals | `333d52cd743c4bb7ff5f3cc8efd627328894e4183426b440eb68329b741966a6` |
| splits | `6af4c6480102a120d3835e48a3a2f7af18dafc3c59946ac47f4d4c6414bc5548` |
| detector `latency` | `fc08501910dca25c918501f5029fbccbce90612feb483c2d13a59c99c435b61e` |
| detector `quality` | `b599dd56629a7fdf809a3bfd06b9b86947449413b81d2007db0106b1eb6eddbb` |
| detector `tokens-input` | `8efd8ad171e528229396990bfedd943107296ed8fe40daf73cc3b98533923da2` |
| detector `tokens-output` | `974400972d8acdfbd53f1c77a90fb9054cbb94b96fbfa12affa9fd31d1d134f4` |
| scenario `prompt-regression@1` | `dad7c31bdbec2e7a49ac5fa9f7b48777aa68568348a82013988c703914c33671` |
| scenario `groundedness-regression@1` | `886c19f9b90ce89fe333395a5571d79debb99948a754264fa8676bc206b86f25` |
| scenario `token-increase-input@1` | `ae4872bd07c273a13431f7632e8b8a92f48c330af6865b37a58db93b3a9fb9d5` |
| scenario `token-increase-output@1` | `e6de01ab11f7abd0cb79cc15fba6365c580231d1da2167901718bf4929a6f033` |
| scenario `latency-increase@1` | `d5622d321c049ea82c5aa3a298ebc27f708014245821515d3feec28ad08e2e41` |
| scenario `no-fault@1` | `fb271dfbf81b7d95c4a6389edd2922ec0427e71456c19b06424552ce3826d698` |
| scenario `benign-question-mix@1` | `693c708d4c0c8597e156684348e570673f83d55cced792d2672fac0966cc40ac` |
| scenario `retrieval-degradation@1` | `f51df9fc5649f835294c2baeece1b560c167d59ae835821326f52dd10ffeee80` |
| scenario `weaker-model-stub@1` | `72699dd6786c0c6f5ac3af7a686502da2d225275ed81ad9ad4b625fc971b9171` |
| scenario `no-fault-synthetic@1` | `c8eb43f797bb3571a439aeb766905d7e79e09e8c40a4579217cfec40045c22db` |
| the file `freeze.json` | `d93be4df63a2474748ed335401aaf003b60241fa29f8ddf94ccb7c6aeb525910` |

## What happens next

Each set is run once on the held-out split, with 20 repeats for each level and 80 for the scenarios without a fault. A line goes into the ledger before the first run. The live part has a freeze of its own.
