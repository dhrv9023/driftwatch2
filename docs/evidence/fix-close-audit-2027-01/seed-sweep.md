# The sweep of the detectors with twelve seeds

Kind `fixture`: the recorded answers of Phase 6, drawn again. No model ran. Dated 2027-01-01. It corrects [results.md](../phase-6a/results.md) section 1 of Phase 6A, which shows one seed.

**Why.** The audit ran a sweep of its own and got up to 2 false alerts in 1,000 windows without a change, where the builder's seed gave none. So the figure of one seed is not a property of the detector.

**How.** `scripts/detector_seed_sweep.py` at commit `1ff9e87`, which fixed the seeds before the first run: the builder's seed `driftwatch-6a-sweep-1` and eleven new ones, `driftwatch-6a-seed-check-1` to `-11`. Same answers, same sizes, same criterion. Each seed has 1,000 windows without a change and 1,000 at the target. Run once. Every figure: [seed-sweep.json](seed-sweep.json). The builder's sweep was also run again with its own seed: same as stored.

<!-- 6a:seeds -->
| Detector | False alerts of 1,000, seed by seed | Range | Highest upper bound of the rate | Target detected | Seeds that meet the criterion |
| --- | --- | --- | --- | --- | --- |
| `latency` | 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0 | 0 to 1 | 0.0047 | 97.6% to 98.8% | 12 of 12 |
| `tokens-input` | 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 | 0 to 0 | 0.0030 | 99.9% to 100.0% | 12 of 12 |
| `tokens-output` | 0, 1, 0, 0, 1, 0, 0, 1, 0, 2, 0, 0 | 0 to 2 | 0.0063 | 95.9% to 98.0% | 12 of 12 |
| `quality` | 0, 2, 0, 1, 1, 0, 2, 0, 5, 0, 0, 1 | 0 to 5 | 0.0105 | 97.1% to 99.1% | 11 of 12 |
<!-- /6a -->

**Finding: with one of the twelve seeds the `quality` detector does not meet the pre-registered criterion.** The criterion allows at most 4 false alerts of 1,000, which keeps the upper bound of the rate at 0.01. The seed `driftwatch-6a-seed-check-8` gave 5, with an upper bound of 0.0105. The pre-registration names one seed, and with that one the criterion was met. **No detector and no threshold was changed.** What follows is the owner's decision (register row `6A-R1`).

**What this does not show.** All seeds draw from the same 240 recorded answers of two sessions of one evening. They show how much the draw matters, and nothing about other answers, other days or a real application.
