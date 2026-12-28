"""The sensitivity sweep of the detectors (AR-23; docs/phase-6a/PREREGISTRATION.md section 4).

    uv run --locked poe detector-sweep

Pure code, no service. The noise is recorded: the baseline and repeat answers of the second live
measurement of Phase 6. The figures come out as they are; nothing here changes a parameter.
"""

import argparse
import hashlib
import json
import random
import subprocess
import sys
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

from driftwatch_detection.config import DetectorConfig, load_current
from driftwatch_detection.detectors import Baseline, evaluate
from driftwatch_detection.replay import scaled, spread, ungrounded
from driftwatch_detection.statistics import upper_bound

ROOT: Final = Path(__file__).parents[1]
SOURCE: Final = ROOT / "docs" / "evidence" / "phase-6" / "release-v2"
OUTPUT: Final = ROOT / "docs" / "evidence" / "phase-6a" / "outputs" / "sweep.json"
BASELINE_RUN, WINDOW_RUN = "m2-degraded-2", "m3-reworded"
SEED: Final = "driftwatch-6a-sweep-1"
RUNS: Final = 1000
FACTORS: Final = (1.0, 1.1, 1.25, 1.35, 1.5, 1.75, 2.0)
SHARES: Final = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6)
TARGET: Final = {"ratio": 1.5, "quality": 0.5}
LEAST_POWER, MOST_FALSE = 0.8, 0.01
START: Final = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)

FIELDS: Final = {
    "latency": "latency_ms",
    "tokens-input": "input_tokens",
    "tokens-output": "output_tokens",
}


def noise(run: str, config: DetectorConfig, source: Path = SOURCE) -> list[float]:
    """The recorded values of the baseline and of its repeat. The candidate is not used."""
    saved = json.loads((source / run / "saved-run.json").read_text(encoding="utf-8"))
    found = []
    for answer in (a for arm in ("baseline", "repeat") for a in saved["arms"][arm]["answers"]):
        if config.evaluators is not None:
            result = answer["results"][config.evaluators.basis]
            if result["state"] != "not_applicable":
                good = result["state"] == "ok" and result["d"]
                found.append(result["n"] / result["d"] if good else 0.0)
        elif answer[FIELDS[config.detector_id]] is not None:
            found.append(float(answer[FIELDS[config.detector_id]]))
    return found


def one(
    config: DetectorConfig, now: Sequence[float], usual: Sequence[float], sizes: tuple[int, int],
    level: float, name: str,
) -> str:  # fmt: skip
    seed = hashlib.sha256(name.encode()).hexdigest()
    chance = random.Random(seed)  # noqa: S311 - a simulation
    drawn = chance.choices(now, k=sizes[0])
    changed = (
        ungrounded(drawn, level, seed) if config.detector_id == "quality" else scaled(drawn, level)
    )
    window = spread(changed, START, config.length)
    before = spread(chance.choices(usual, k=sizes[1]), START - timedelta(hours=2), config.length)
    baseline = Baseline("sweep", START - timedelta(hours=2), START - timedelta(hours=1))
    return evaluate(config, START, lambda: window, baseline, lambda _: before, capture=True).state


def sweep(
    config: DetectorConfig, now: Sequence[float], usual: Sequence[float], sizes: tuple[int, int],
    runs: int, noise_name: str,
) -> dict[str, Any]:  # fmt: skip
    quality = config.detector_id == "quality"
    levels = SHARES if quality else FACTORS
    rows = []
    for level in levels:
        name = f"{SEED}:{noise_name}:{config.detector_id}:{sizes[0]}/{sizes[1]}:{level}"
        states = Counter(one(config, now, usual, sizes, level, f"{name}:{n}") for n in range(runs))
        rows.append({"level": level, "detected": states["detected"], "ok": states["ok"]})
        rows[-1]["insufficient_data"] = states["insufficient_data"]
        rows[-1]["not_evaluable"] = states["not_evaluable"]
    enough = [row["level"] for row in rows[1:] if row["detected"] >= LEAST_POWER * runs]
    target = TARGET["quality" if quality else "ratio"]
    power = next(row["detected"] for row in rows if row["level"] == target) / runs
    false = round(rows[0]["detected"])
    bound = upper_bound(false, runs)
    return {
        "window": sizes[0],
        "baseline": sizes[1],
        "levels": rows,
        "smallest_level_detected_in_80_percent": min(enough, default=None),
        "target": target,
        "target_detected": power,
        "false_alerts": false,
        "false_alert_rate_upper_95": round(bound, 6),
        "meets_criterion": power >= LEAST_POWER and bound <= MOST_FALSE,
    }


def _commit() -> str:
    def git(*arguments: str) -> str:
        done = subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, text=True)
        return done.stdout.strip()

    return git("rev-parse", "--short", "HEAD") + ("+changes" if git("status", "-s") else "")


def report(runs: int = RUNS) -> dict[str, Any]:
    found: dict[str, Any] = {
        "header": "evidence kind: fixture; recorded answers drawn again, no model was called",
        "commit": _commit(),
        "seed": SEED,
        "runs_per_level": runs,
        "noise": {
            "baseline": f"docs/evidence/phase-6/release-v2/{BASELINE_RUN}/saved-run.json",
            "window": f"docs/evidence/phase-6/release-v2/{WINDOW_RUN}/saved-run.json",
            "questions": "40, of which q21 to q40 are AI drafts that nobody reviewed",
        },
        "detectors": {},
    }
    for config in load_current():
        usual, now = noise(BASELINE_RUN, config), noise(WINDOW_RUN, config)
        least = config.minimum_sample
        deciding = (least.window, least.baseline)
        typical = (90, 270) if config.detector_id == "quality" else (60, 360)
        found["detectors"][config.detector_id] = {
            "configuration_sha256": config.sha256,
            "recorded_values": {"baseline": len(usual), "window": len(now)},
            "deciding": sweep(config, now, usual, deciding, runs, "two sessions"),
            "shown_only": {
                "larger_samples": sweep(config, now, usual, typical, runs, "two sessions"),
                "same_session": sweep(config, usual, usual, deciding, runs, "same session"),
            },
        }
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description="Sensitivity sweep of the detectors")
    parser.add_argument("--check", action="store_true", help="compare with the stored result")
    options = parser.parse_args()
    if not options.check and OUTPUT.exists():
        print("the sweep was run already; its result is never replaced", file=sys.stderr)
        return 2
    found = report()
    if options.check:
        stored = json.loads(OUTPUT.read_text(encoding="utf-8"))
        same = stored | {"commit": ""} == json.loads(json.dumps(found)) | {"commit": ""}
        print("same as stored" if same else "NOT the same as stored")
        return 0 if same else 1
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(found, indent=1) + "\n"
    OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    for name, result in found["detectors"].items():
        d = result["deciding"]
        print(
            f"{name}: target {d['target']} detected {d['target_detected']:.1%}, smallest level"
            f" {d['smallest_level_detected_in_80_percent']}, false alerts {d['false_alerts']}"
            f" (upper bound {d['false_alert_rate_upper_95']}), criterion"
            f" {'met' if d['meets_criterion'] else 'NOT met'}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
