"""The detectors as pure functions: configuration, states, limits, sampling (gates 6A-1 to 6A-6)."""

import itertools
import json
import math
import os
import random
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from importlib.resources import files
from pathlib import Path
from typing import Any, get_args

import detector_sweep
import pytest
from driftwatch_detection import config as config_module
from driftwatch_detection.config import (
    MAX_CONFIG_BYTES,
    ConfigurationRefused,
    DetectorConfig,
    load,
    load_current,
    parse,
)
from driftwatch_detection.detectors import (
    MAX_EXTREMES,
    STATE_OF,
    Baseline,
    Evaluation,
    Measured,
    Point,
    Reason,
    State,
    evaluate,
    usable_number,
    windows,
)
from driftwatch_detection.replay import scaled, spread, ungrounded
from driftwatch_detection.sampling import rank, sampled, threshold
from driftwatch_detection.statistics import mean, median, percentile, rank_test, upper_bound

START = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
BASELINE = Baseline("b", START - timedelta(hours=2), START - timedelta(hours=1))
CONFIGS = {config.detector_id: config for config in load_current()}
RATIO = [name for name in CONFIGS if name != "quality"]


def never(*_: object) -> Measured:
    raise AssertionError("this data must not be read")


def noise(count: int, seed: int = 1, centre: float = 100.0) -> list[float]:
    chance = random.Random(seed)  # noqa: S311 - test data
    return [centre * math.exp(chance.gauss(0, 0.3)) for _ in range(count)]


def scores(count: int, share: float = 0.7) -> list[float]:
    good = round(count * share)
    return [1.0] * good + [0.0] * (count - good)


def run(
    config: DetectorConfig, now: Sequence[float], before: Sequence[float], **changes: Any
) -> Evaluation:
    seen = spread(now, START, config.length) if now else Measured()
    normal = spread(before, BASELINE.start, timedelta(hours=1)) if before else Measured()
    given: dict[str, Any] = {"baseline": BASELINE, "capture": True} | changes
    return evaluate(
        config,
        START,
        lambda: given.get("window", seen),
        given["baseline"],
        lambda _: normal,
        capture=given["capture"],
    )


# ----- configuration (6A-1)


def test_the_configurations_have_the_pre_registered_values() -> None:
    """PREREGISTRATION section 1, written out here a second time."""
    for name in RATIO:
        config = CONFIGS[name]
        assert (config.window.length_s, config.window.step_s) == (300, 300)
        assert (config.minimum_sample.window, config.minimum_sample.baseline) == (40, 120)
        assert (config.method.least_change, config.method.critical_change) == (1.25, 2.0)
        assert (config.sample.rate, config.sample.window_cap) == (1.0, 5000)
        assert config.sample.baseline_cap == 5000
    quality = CONFIGS["quality"]
    assert (quality.window.length_s, quality.window.step_s) == (600, 600)
    assert (quality.minimum_sample.window, quality.minimum_sample.baseline) == (60, 180)
    assert (quality.method.least_change, quality.method.critical_change) == (0.2, 0.4)
    assert (quality.sample.rate, quality.sample.window_cap) == (0.75, 200)
    assert quality.sample.baseline_cap == 400
    for config in CONFIGS.values():
        assert config.method.alpha == 0.001
        assert config.sample.seed == "driftwatch-6a-1"
        window = config.window
        assert (window.settle_s, window.look_back_s, window.max_revisions) == (60, 3600, 10)
        assert (window.parts, window.least_parts) == (5, 4)
        assert (config.baseline.min_length_s, config.baseline.max_length_s) == (300, 604_800)
        assert config.detector_version == "1"
    assert list(CONFIGS) == ["latency", "tokens-input", "tokens-output", "quality"]


def _raw(name: str = "latency-1.json") -> dict[str, Any]:
    text = (files("driftwatch_detection") / "configs" / name).read_text(encoding="utf-8")
    found: dict[str, Any] = json.loads(text)
    return found


def _changed(path: str, value: object, name: str = "latency-1.json") -> str:
    raw = _raw(name)
    *parents, last = path.split(".")
    place = raw
    for parent in parents:
        place = place[parent]
    place[last] = value
    return json.dumps(raw)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("surprise", 1),
        ("window.surprise", 1),
        ("format", "driftwatch-detector/2"),
        ("detector_id", "Latency"),
        ("detector_id", "latency\n"),
        ("detector_version", "0"),
        ("signal.kind", "cost"),
        ("signal.column", "input_tokens"),
        ("signal.statuses", ["success"]),
        ("signal.event_type", "retrieval"),
        ("window.length_s", 59),
        ("window.length_s", "300"),
        ("window.length_s", 300.5),
        ("window.length_s", True),
        ("window.length_s", 420),
        ("window.step_s", 600),
        ("window.look_back_s", 299),
        ("window.look_back_s", 30_300),
        ("window.least_parts", 6),
        ("window.max_revisions", 11),
        ("baseline.source", "rolling"),
        ("baseline.min_length_s", 604_801),
        ("minimum_sample.window", 4),
        ("minimum_sample.window", 5001),
        ("sample.rate", 0),
        ("sample.rate", 1.01),
        ("sample.window_cap", 39),
        ("sample.baseline_cap", 119),
        ("method.name", "mean_drop_and_rank_test"),
        ("method.least_change", 1.0),
        ("method.alpha", 0.5),
        ("method.alpha", 0),
        ("method.critical_change", 1.24),
        ("evaluators", {"basis": "groundedness_lexical"}),
    ],
)
def test_a_configuration_that_is_unclear_is_refused(path: str, value: object) -> None:
    with pytest.raises(ConfigurationRefused) as caught:
        parse(_changed(path, value), "x.json")
    assert caught.value.__cause__ is None and caught.value.__context__ is None


def test_the_judge_cannot_be_the_basis() -> None:
    text = _changed("evaluators.basis", "groundedness_judge", "quality-1.json")
    with pytest.raises(ConfigurationRefused):
        parse(text, "x.json")
    with pytest.raises(ConfigurationRefused):
        parse(_changed("evaluators", None, "quality-1.json"), "x.json")


def test_text_that_is_no_configuration_is_refused_without_its_content() -> None:
    twice = json.dumps(_raw()).replace('"format"', '"detector_id": "secret-text", "format"', 1)
    for text in ("", "[]", "null", "{", twice, '{"a": NaN}', "[" * 50_000, "x" * 20_000):
        with pytest.raises(ConfigurationRefused) as caught:
            parse(text, "x.json")
        assert "secret-text" not in str(caught.value)


def test_the_size_limit_of_a_configuration() -> None:
    text = json.dumps(_raw())
    assert parse(text + " " * (MAX_CONFIG_BYTES - len(text)), "x").detector_id == "latency"
    with pytest.raises(ConfigurationRefused):
        parse(text + " " * (MAX_CONFIG_BYTES - len(text) + 1), "x")


def test_the_hash_is_of_the_meaning_and_not_of_the_layout() -> None:
    raw = _raw()
    again = parse(json.dumps(dict(reversed(raw.items())), indent=7).replace("\n", "\r\n"), "x")
    assert again.sha256 == CONFIGS["latency"].sha256
    assert parse(_changed("method.least_change", 1.26), "x").sha256 != again.sha256


def test_two_configurations_of_one_detector_stop_the_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(config_module, "CURRENT", ("latency-1.json", "latency-1.json"))
    with pytest.raises(ConfigurationRefused):
        load_current()
    with pytest.raises(FileNotFoundError):
        load("nothing.json")


# ----- states (6A-5)


def test_there_are_four_states_and_each_reason_has_one() -> None:
    assert set(STATE_OF) == set(get_args(Reason))
    assert set(STATE_OF.values()) == set(get_args(State))
    assert [r for r, state in STATE_OF.items() if state == "ok"] == ["no_shift"]
    assert [r for r, state in STATE_OF.items() if state == "detected"] == ["shift"]


@pytest.mark.parametrize("name", CONFIGS)
def test_missing_data_is_never_ok(name: str) -> None:
    config = CONFIGS[name]
    least = config.minimum_sample
    good = scores if name == "quality" else noise
    enough, usual = good(least.window), good(least.baseline)
    nothing_measured = Measured(events=50, usable=0, excluded={"unknown": 50})
    cases: list[tuple[Reason, Evaluation]] = [
        ("no_events", run(config, [], usual)),
        ("nothing_measured", run(config, enough, usual, window=nothing_measured)),
        ("no_baseline", run(config, enough, usual, baseline=None)),
        ("window_too_small", run(config, good(1), usual)),
        ("baseline_too_small", run(config, enough, [])),
        ("baseline_too_small", run(config, enough, good(1))),
        ("baseline_too_low", run(config, enough, [0.0] * least.baseline)),
    ]
    for reason, found in cases:
        assert found.reason == reason
        assert found.state in ("insufficient_data", "not_evaluable")
        assert found.severity is None and found.extremes == ()
    assert run(config, enough, usual).state == "ok"


@pytest.mark.parametrize("name", CONFIGS)
def test_the_minimum_samples_at_their_limits(name: str) -> None:
    config = CONFIGS[name]
    good = scores if name == "quality" else noise
    w, b = config.minimum_sample.window, config.minimum_sample.baseline
    assert run(config, good(w - 1), good(b)).reason == "window_too_small"
    assert run(config, good(w), good(b)).reason == "no_shift"
    assert run(config, good(w + 1), good(b)).reason == "no_shift"
    assert run(config, good(w), good(b - 1)).reason == "baseline_too_small"
    assert run(config, good(w), good(b + 1)).reason == "no_shift"


def test_a_baseline_must_end_before_the_window() -> None:
    config = CONFIGS["latency"]
    for end, reason in (
        (START - timedelta(microseconds=1), "no_shift"),
        (START, "no_shift"),
        (START + timedelta(microseconds=1), "baseline_overlaps_window"),
    ):
        baseline = Baseline("b", START - timedelta(hours=1), end)
        assert run(config, noise(40), noise(120), baseline=baseline).reason == reason


@pytest.mark.parametrize(("parts", "reason"), [(3, "uneven_window"), (4, "no_shift")])
def test_a_window_that_stopped_in_the_middle_is_not_ok(parts: int, reason: str) -> None:
    config = CONFIGS["latency"]
    part = config.length / 5
    points = tuple(
        Point(value, START + part * (n % parts), f"e{n}", "r") for n, value in enumerate(noise(60))
    )
    found = run(config, [], noise(120), window=Measured(60, 60, points))
    assert found.reason == reason


def test_without_capture_nothing_is_read() -> None:
    found = evaluate(CONFIGS["quality"], START, never, BASELINE, never, capture=False)
    assert (found.state, found.reason) == ("not_evaluable", "capture_off")
    with pytest.raises(AssertionError):
        evaluate(CONFIGS["quality"], START, never, BASELINE, never, capture=True)
    # The other detectors need no content.
    config = CONFIGS["latency"]
    assert run(config, noise(40), noise(120), capture=False).state == "ok"


def test_the_baseline_is_not_read_without_a_use_for_it() -> None:
    config = CONFIGS["latency"]
    small = spread(noise(39), START, config.length)
    found = evaluate(config, START, lambda: small, BASELINE, never, capture=False)
    assert found.reason == "window_too_small"


# ----- the comparison (6A-2, 6A-3, 6A-4)


@pytest.mark.parametrize("name", RATIO)
def test_an_increase_is_detected_and_a_replay_is_quiet(name: str) -> None:
    config, before = CONFIGS[name], noise(200, 1)
    again = noise(60, 2)
    quiet, detected = run(config, again, before), run(config, scaled(again, 1.5), before)
    assert (quiet.state, detected.state) == ("ok", "detected")
    assert detected.severity == "warning"
    assert run(config, scaled(again, 2.5), before).severity == "critical"
    assert run(config, scaled(again, 0.4), before).state == "ok"  # Only increases (A6-D11).
    assert detected.window.events == 60 and detected.baseline is not None
    assert detected.baseline.events == 200


def test_the_ratio_at_its_limits() -> None:
    """All values equal in each group, so the median is exact and the rank test always agrees."""
    config = CONFIGS["latency"]
    for value, state, severity in (
        (124.99999, "ok", None),
        (125.0, "detected", "warning"),
        (125.00001, "detected", "warning"),
        (199.99999, "detected", "warning"),
        (200.0, "detected", "critical"),
        (200.00001, "detected", "critical"),
    ):
        found = run(config, [value] * 40, [100.0] * 120)
        assert (found.state, found.severity) == (state, severity), value


def test_the_drop_at_its_limits() -> None:
    config = CONFIGS["quality"]
    for value, state, severity in (
        (0.7001, "ok", None),
        (0.7, "detected", "warning"),  # 0.9 - 0.7 is a little more than 0.2 in binary,
        (0.5001, "detected", "warning"),
        (0.5, "detected", "critical"),
    ):
        found = run(config, [value] * 60, [0.9] * 180)
        assert (found.state, found.severity) == (state, severity), value
    # and 0.8 - 0.6 a little less.
    assert 0.8 - 0.6 < 0.2 + 1e-12
    assert run(config, [0.6] * 60, [0.8] * 180).state == "detected"
    assert run(config, [0.9] * 60, [0.5] * 180).state == "ok"  # Better is no fault.


def test_a_mean_that_cannot_fall_far_enough_is_not_ok() -> None:
    config = CONFIGS["quality"]
    assert run(config, [0.0] * 60, [0.19] * 180).reason == "baseline_too_low"
    assert run(config, [0.0] * 60, [0.2] * 180).state == "detected"


def test_both_conditions_are_needed() -> None:
    config = CONFIGS["latency"]
    # The median jumps between two groups; the ranks hardly move.
    before = [100.0] * 61 + [200.0] * 59
    now = [100.0] * 19 + [200.0] * 21
    found = run(config, now, before)
    assert found.figures["ratio"] == 2.0 and found.figures["p_value"] > 0.001
    assert found.state == "ok"
    # A clear shift that is too small to matter.
    found = run(config, [110.0] * 40, [100.0] * 120)
    assert found.figures["p_value"] < 0.001 and found.state == "ok"


def test_the_level_is_a_strict_limit() -> None:
    config = CONFIGS["latency"]
    now, before = scaled(noise(40, 5), 1.3), noise(120, 6)
    p = run(config, now, before).figures["p_value"]
    assert 0 < p < 0.001

    def at(alpha: float) -> str:
        method = config.method.model_copy(update={"alpha": alpha, "least_change": 1.0001})
        return run(config.model_copy(update={"method": method}), now, before).state

    assert at(math.nextafter(p, 1)) == "detected"
    assert at(p) == "ok"
    assert at(math.nextafter(p, 0)) == "ok"


def test_extreme_values_do_not_break_a_detector() -> None:
    config = CONFIGS["latency"]
    huge = run(config, [1.7e308] * 40, [1e-300] * 120)
    assert huge.state == "detected" and math.isfinite(huge.figures["ratio"])
    json.dumps(dict(huge.figures), allow_nan=False)
    assert run(config, [0.0] * 40, [5.0] * 120).state == "ok"
    assert run(config, [5.0] * 40, [5.0] * 120).figures["p_value"] == 1.0
    assert not any(map(usable_number, (None, -1, math.nan, math.inf, "5")))
    assert usable_number(0) and usable_number(3.5)


def test_the_most_extreme_requests_are_the_evidence() -> None:
    latency = run(CONFIGS["latency"], scaled(noise(60, 3), 3), noise(200))
    values = [point.value for point in latency.extremes]
    assert len(values) == MAX_EXTREMES and values == sorted(values, reverse=True)
    assert values[0] == max(scaled(noise(60, 3), 3))
    quality = run(CONFIGS["quality"], [0.5] * 40 + [0.1] * 25, [1.0] * 180)
    assert {point.value for point in quality.extremes} == {0.1}


def test_the_largest_input_takes_bounded_time() -> None:
    config = CONFIGS["latency"]
    now, before = scaled(noise(5000, 1), 2), noise(5000, 2)
    began = time.perf_counter()
    assert run(config, now, before).state == "detected"
    assert time.perf_counter() - began < 5


_ELSEWHERE = """
import json, sys
sys.path[:0] = json.loads(sys.argv[1])
import test_detection as t
for name, config in t.CONFIGS.items():
    good = t.scores(200) if name == "quality" else t.noise(200)
    bad = t.ungrounded(good, 0.7, "s") if name == "quality" else t.scaled(good, 1.6)
    found = t.run(config, bad, good)
    print(name, found.state, found.severity, sorted(found.figures.items()),
          [p.event_id for p in found.extremes])
"""


def test_the_same_input_gives_the_same_detection_in_every_process() -> None:
    outputs = set()
    paths = [str(Path(__file__).parent), str(detector_sweep.ROOT / "scripts")]
    for seed in ("0", "1", "4711"):
        done = subprocess.run(  # noqa: S603 - this interpreter and a constant
            [sys.executable, "-c", _ELSEWHERE, json.dumps(paths)],
            capture_output=True,
            text=True,
            env={"PYTHONHASHSEED": seed, "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")},
            check=True,
        )
        outputs.add(done.stdout)
    assert len(outputs) == 1 and outputs.pop().count("detected") == 4


# ----- windows


def test_the_windows_are_aligned_settled_and_bounded() -> None:
    config = CONFIGS["latency"]
    now = datetime(2026, 12, 28, 12, 6, tzinfo=UTC)
    assert windows(config, now)[-1] == START
    assert windows(config, now - timedelta(microseconds=1))[-1] == START - config.length
    found = windows(config, now)
    assert len(found) == 12 and found == sorted(found)
    assert {b - a for a, b in itertools.pairwise(found)} == {config.length}
    assert len(windows(CONFIGS["quality"], now)) == 6
    # Around the change to summer time in Europe: UTC knows nothing of it.
    spring = windows(config, datetime(2026, 3, 29, 1, 31, tzinfo=UTC))
    assert spring[-1] == datetime(2026, 3, 29, 1, 25, tzinfo=UTC)
    assert len(set(spring)) == 12


# ----- sampling and replay


def test_a_sample_can_be_repeated_and_has_its_rate() -> None:
    ids = [f"event-{n}-\u00e9" for n in range(4000)]
    chosen = [e for e in ids if sampled("s", e, 0.75)]
    assert chosen == [e for e in ids if sampled("s", e, 0.75)]
    assert 0.72 < len(chosen) / len(ids) < 0.78
    assert chosen != [e for e in ids if sampled("t", e, 0.75)]
    assert all(sampled("s", e, 1.0) for e in ids)
    assert threshold(0.5) == "80000000" and threshold(0.75) == "c0000000"
    assert rank("s", "x") == rank("s", "x") and len(rank("s", "x")) == 64


def test_the_replay_changes_what_it_says() -> None:
    assert scaled([1.0, 2.0], 1.5) == [1.5, 3.0]
    good = [1.0] * 100
    assert ungrounded(good, 0.3, "a").count(0.0) == 30
    assert ungrounded(good, 0.3, "a") == ungrounded(good, 0.3, "a")
    assert ungrounded(good, 0.3, "a") != ungrounded(good, 0.3, "b")
    assert ungrounded(good, 0, "a") == good
    found = spread([1.0, 2.0], START, timedelta(minutes=5))
    assert [p.at - START for p in found.points] == [timedelta(0), timedelta(seconds=150)]


# ----- statistics


def test_the_statistics_against_known_values() -> None:
    assert (median([3, 1, 2]), median([4, 1, 2, 3])) == (2, 2.5)
    assert percentile([*range(1, 101)], 0.95) == 95 and percentile([7], 0.95) == 7
    assert mean([0.1] * 10) == pytest.approx(0.1)
    # U = 0 of 25: z = (12.5 - 0.5) / sqrt(25 * 11 / 12).
    assert rank_test([1, 2, 3, 4, 5], [6, 7, 8, 9, 10], "lower") == pytest.approx(
        0.0060929, rel=1e-4
    )
    # With ties, by hand: U = 8, its mean 4.5, its variance 9/12 * (7 - 30/30).
    assert rank_test([2, 2, 3], [1, 2, 1], "higher") == pytest.approx(
        math.erfc((8 - 4.5 - 0.5) / math.sqrt(2 * 9 / 12 * (7 - 30 / 30))) / 2
    )
    assert rank_test([1, 1], [1, 1], "higher") == 1.0


def test_the_exact_bounds_of_a_rate() -> None:
    assert upper_bound(0, 24) == pytest.approx(1 - 0.05 ** (1 / 24))
    assert upper_bound(4, 1000) < 0.01 < upper_bound(5, 1000)
    assert upper_bound(3, 3) == 1.0
    for hits, trials in ((-1, 5), (6, 5), (0, 0)):
        with pytest.raises(ValueError):
            upper_bound(hits, trials)


def test_a_wrong_sample_is_not_silently_taken() -> None:
    config = CONFIGS["latency"]
    broken = replace(spread(noise(40), START, config.length), usable=0)
    assert run(config, [], noise(120), window=broken).reason == "nothing_measured"


# ----- the sweep


def test_the_noise_of_the_sweep_is_read_from_a_saved_run() -> None:
    """From the first measurement, whose figures the pre-registration names."""
    folder = detector_sweep.ROOT / "docs" / "evidence" / "phase-6" / "release"
    found = {
        name: detector_sweep.noise("i2-degraded", config, folder)
        for name, config in CONFIGS.items()
    }
    assert {len(values) for values in found.values()} == {240}
    assert set(found["quality"]) >= {0.0, 1.0} and max(found["quality"]) == 1.0


def test_a_small_sweep_finds_a_large_change_and_can_be_repeated() -> None:
    config, values = CONFIGS["latency"], noise(200)
    first, second = (
        detector_sweep.sweep(config, values, values, (40, 120), 20, "test") for _ in range(2)
    )
    assert first == second
    rows = {row["level"]: row for row in first["levels"]}
    assert rows[2.0]["detected"] == 20 and rows[1.0]["detected"] <= 1
    assert first["target"] == 1.5
    few = detector_sweep.sweep(config, values, values, (39, 120), 5, "test")
    assert all(row["insufficient_data"] == 5 for row in few["levels"])
    assert few["meets_criterion"] is False
    assert few["smallest_level_detected_in_80_percent"] is None


def test_the_sweep_never_replaces_its_result(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    before = detector_sweep.OUTPUT.read_bytes()
    monkeypatch.setattr("sys.argv", ["detector_sweep.py"])
    monkeypatch.setattr(detector_sweep, "report", lambda: pytest.fail("it must not even start"))
    assert detector_sweep.main() == 2
    assert detector_sweep.OUTPUT.read_bytes() == before
    assert "never replaced" in capsys.readouterr().err
