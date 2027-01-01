"""Does the result of the detector sweep depend on its seed? (audit check B7, A6-D29)

    uv run --locked python scripts/detector_seed_sweep.py [--part 1/4]

Runs the deciding part of ``poe detector-sweep`` again with the builder's seed and with eleven new
ones, which were fixed here before the first run. Same recorded answers, same detectors, same
criterion; only the seed differs. Kind ``fixture``; no model, no service. Prints JSON.
"""

import argparse
import json
import sys
from typing import Any, Final

import detector_sweep
from driftwatch_detection.config import load_current

BUILDER: Final = detector_sweep.SEED
SEEDS: Final = (BUILDER, *(f"driftwatch-6a-seed-check-{n}" for n in range(1, 12)))


def one_seed(seed: str) -> dict[str, Any]:
    found = {}
    detector_sweep.SEED = seed  # type: ignore[misc]
    try:
        for config in load_current():
            usual = detector_sweep.noise(detector_sweep.BASELINE_RUN, config)
            now = detector_sweep.noise(detector_sweep.WINDOW_RUN, config)
            sizes = (config.minimum_sample.window, config.minimum_sample.baseline)
            result = detector_sweep.sweep(
                config, now, usual, sizes, detector_sweep.RUNS, "two sessions"
            )
            names = ("false_alerts", "false_alert_rate_upper_95", "target", "target_detected")
            found[config.detector_id] = {name: result[name] for name in (*names, "meets_criterion")}
    finally:
        detector_sweep.SEED = BUILDER  # type: ignore[misc]
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description="The detector sweep with other seeds")
    parser.add_argument("--part", default="1/1", help="2/4: the second quarter of the seeds")
    part, parts = map(int, parser.parse_args().part.split("/"))
    found = {
        "header": "evidence kind: fixture; recorded answers drawn again, no model was called",
        "commit": detector_sweep._commit(),
        "runs_per_level": detector_sweep.RUNS,
        "seeds": {seed: one_seed(seed) for seed in SEEDS[part - 1 :: parts]},
    }
    print(json.dumps(found, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
