"""The facts of Phase 6A and the comparison of its documents with them (AR-8, AR-16, AR-24).

    uv run --locked python scripts/phase6a_facts.py --write    # every generated table again

Tables between ``<!-- 6a:name -->`` and ``<!-- /6a -->`` are made here, from the code, the
configurations and the raw results; the check makes them again and compares. What no file can give
again (test runs, CI runs, states of gates) is in docs/evidence/phase-6a/facts.json, kept apart
from the record of Phase 6. ``must_say`` there holds sentences that must stay word for word.

Part of ``poe check-docs``. A new false sentence in words of its own is not noticed: there is no
source to compare a free sentence with.
"""

import hashlib
import json
import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Final

import phase6_statements
from driftwatch_api import alert_routes
from driftwatch_core.settings import Settings
from driftwatch_detection.config import RATIO, DetectorConfig, load_current
from driftwatch_detection.detectors import STATE_OF, Reason
from driftwatch_detector.metrics import RunnerMetrics
from p6a_verdict import profile_verdict

ROOT: Final = Path(__file__).resolve().parents[1]
EVIDENCE: Final = "docs/evidence/phase-6a"
FACTS: Final = f"{EVIDENCE}/facts.json"
MANIFEST: Final = f"{EVIDENCE}/MANIFEST.md"
GUIDE: Final = "docs/phase-6a/live-detection.md"
PLAN: Final = "docs/phase-6a/PLAN.md"
PREREGISTRATION: Final = "docs/phase-6a/PREREGISTRATION.md"
RESULTS: Final = f"{EVIDENCE}/results.md"
REPORT: Final = f"{EVIDENCE}/completion-report.md"
STATUS: Final = "docs/PROJECT_STATUS.md"
DOCUMENTS: Final = (
    "README.md",
    "CONTRIBUTING.md",
    STATUS,
    "docs/ADR/0023-phase-6a-decisions.md",
    PLAN,
    "docs/phase-6a/PROGRESS.md",
    "docs/phase-6a/RTM.md",
    GUIDE,
    RESULTS,
    REPORT,
    f"{EVIDENCE}/self-review.md",
)
SEEDS: Final = "docs/evidence/fix-close-audit-2027-01/seed-sweep.json"
RECORD: Final = "docs/evidence/fix-close-audit-2027-01/seed-sweep.md"
NOT_MEASURED: Final = "Not measured yet.\n"
Read = Callable[[str], str]
_BLOCK: Final = re.compile(r"<!-- 6a:([\w-]+) -->\n(.*?)<!-- /6a -->", re.S)


def _raw(name: str) -> Any:
    return json.loads((ROOT / EVIDENCE / "outputs" / name).read_text("utf-8"))


def _table(head: list[str], rows: list[list[object]]) -> str:
    lines: list[list[object]] = [[*head], ["---"] * len(head), *rows]
    return "".join("| " + " | ".join(str(cell) for cell in line) + " |\n" for line in lines)


# ----- the generated tables


def _condition(config: DetectorConfig) -> tuple[str, str]:
    method = config.method
    if method.name == RATIO:
        return f"median at least {method.least_change:g} times", f"{method.critical_change:g} times"
    return f"mean at least {method.least_change:.2f} lower", f"{method.critical_change:.2f} lower"


def detectors() -> str:
    rows: list[list[object]] = []
    for config in load_current():
        condition, critical = _condition(config)
        least, sample = config.minimum_sample, config.sample
        rows.append(
            [
                f"`{config.detector_id}`",
                f"`{config.signal.column}` of `{config.signal.event_type}`",
                f"{config.window.length_s // 60} minutes",
                f"{least.window} and {least.baseline}",
                f"{sample.rate:.0%}, at most {sample.window_cap:,} and {sample.baseline_cap:,}",
                f"{condition}, and p < {config.method.alpha:g}",
                critical,
            ]
        )
    head = ["Detector", "Signal", "Window", "Least values, window and baseline", "Sample"]
    return _table([*head, "`detected` when", "`critical` from"], rows)


MEANING: Final[dict[Reason, str]] = {
    "capture_off": "quality only: the project may not be captured",
    "no_events": "no event in the window",
    "nothing_measured": "events, but none with a value that counts",
    "no_baseline": "no period was declared",
    "baseline_overlaps_window": "every declared period ends after the window starts",
    "window_too_small": "fewer values than the minimum",
    "uneven_window": "values in too few parts of the window: traffic began or stopped in it",
    "baseline_too_small": "the period has fewer values than the minimum",
    "baseline_too_low": "nothing can fall below, or be a multiple of, a baseline this low",
    "shift": "both conditions of the detector hold",
    "no_shift": "compared, and at least one condition does not hold",
}


def states() -> str:
    order = ["insufficient_data", "not_evaluable", "detected", "ok"]
    found = sorted(STATE_OF, key=lambda reason: order.index(STATE_OF[reason]))
    return _table(
        ["State", "Reason", "Meaning"], [[f"`{STATE_OF[r]}`", f"`{r}`", MEANING[r]] for r in found]
    )


def metrics() -> str:
    rows: list[list[object]] = []
    for family in RunnerMetrics(load_current()).registry.collect():
        name = family.name + ("_total" if family.type == "counter" else "")
        labels = sorted({label for sample in family.samples for label in sample.labels})
        shown = ", ".join(f"`{label}`" for label in labels) or "none"
        rows.append([f"`{name}`", shown, family.documentation])
    return _table(["Metric", "Labels", "Meaning"], rows)


def sweep() -> str:
    rows: list[list[object]] = []
    for name, found in _raw("sweep.json")["detectors"].items():
        one = found["deciding"]
        rows.append(
            [
                f"`{name}`",
                f"{one['window']} and {one['baseline']}",
                f"{one['target']:g}",
                f"{one['target_detected']:.1%}",
                f"{one['smallest_level_detected_in_80_percent']:g}",
                one["false_alerts"],
                f"{one['false_alert_rate_upper_95']:.4f}",
                "met" if one["meets_criterion"] else "**not met**",
            ]
        )
    head = ["Detector", "Values, window and baseline", "Target", "Target detected"]
    head += ["Smallest level detected in 80 %", "False alerts of 1,000", "Upper bound of the rate"]
    return _table([*head, "Criterion"], rows)


def levels() -> str:
    """Every level of the sweep, as the share of 1,000 runs that was detected."""
    rows: list[list[object]] = []
    for name, found in _raw("sweep.json")["detectors"].items():
        for level in found["deciding"]["levels"]:
            shares = [level[s] for s in ("detected", "ok", "insufficient_data", "not_evaluable")]
            rows.append([f"`{name}`", f"{level['level']:g}", *shares])
    head = ["Detector", "Level", "`detected`", "`ok`", "`insufficient_data`", "`not_evaluable`"]
    return _table(head, rows)


def seeds() -> str:
    """The sweep with twelve seeds (A6-D29). The first one is the one of the tables above."""
    found = json.loads((ROOT / SEEDS).read_text("utf-8"))["seeds"]
    rows: list[list[object]] = []
    for config in load_current():
        each = [one[config.detector_id] for one in found.values()]
        false, power = [e["false_alerts"] for e in each], [e["target_detected"] for e in each]
        most = max(e["false_alert_rate_upper_95"] for e in each)
        met = sum(e["meets_criterion"] for e in each)
        told = [", ".join(map(str, false)), f"{min(false)} to {max(false)}", f"{most:.4f}"]
        cells = [*told, f"{min(power):.1%} to {max(power):.1%}", f"{met} of {len(each)}"]
        rows.append([f"`{config.detector_id}`", *cells])
    head = ["Detector", "False alerts of 1,000, seed by seed", "Range"]
    head += ["Highest upper bound of the rate", "Target detected", "Seeds that meet the criterion"]
    return _table(head, rows)


def proof() -> str:
    found = _raw("proof-detection.json")
    rows: list[list[object]] = [
        [name, "pass" if good else "**fail**"] for name, good in found["checks"].items()
    ]
    return _table(["Check of the proof", "Result"], rows)


def channels() -> str:
    found = _raw("proof-detection.json")["scenarios"]["isolation of content"]["hits"]
    return _table(["Channel", "Texts of requests found"], [[k, v] for k, v in found.items()])


def gates() -> str:
    found = json.loads((ROOT / FACTS).read_text("utf-8"))["gates"]
    rows = [[name, one["state"], one["evidence"]] for name, one in found.items()]
    return _table(["Gate", "State", "Evidence"], rows)


def tests() -> str:
    found = json.loads((ROOT / FACTS).read_text("utf-8"))["tests"]
    return _table(["Group", "Result", "Tree"], [[k, *v] for k, v in found.items()])


def decisions() -> str:
    """Section 3 of the plan, so that the report cannot tell another story."""
    text = (ROOT / PLAN).read_text("utf-8")
    section = text[text.index("\n## 3. ") : text.index("\n## 4. ")]
    return "".join(f"{line}\n" for line in section.splitlines() if line.startswith("|"))


# The tables of the measurements. A verdict is made again from the kept runs, not copied.


def profile_runs() -> str:
    if not (ROOT / EVIDENCE / "outputs/i1/sequence.json").exists():
        return NOT_MEASURED
    rows: list[list[object]] = []
    for run in _raw("i1/sequence.json")["runs"]:
        note = "warm-up, not judged" if run["run"] == 0 else ""
        rows.append(
            [
                run["run"],
                run["condition"],
                "yes" if run["valid"] else "no: " + "; ".join(run["invalid_reasons"]),
                (run.get("vm") or {}).get("available_min_mib", ""),
                run.get("host_available_min_mb", ""),
                run.get("events_per_s", ""),
                run.get("batch_p95_ms", ""),
                run.get("detections_after_load_start", ""),
                run.get("heartbeat_age_s", ""),
                note,
            ]
        )
    head = ["Run", "Condition", "Valid", "Lowest free memory of the VM, MiB"]
    head += ["Lowest free memory of Windows, MB", "Events per s", "Batch P95, ms"]
    return _table(
        [*head, "Detections during the load", "Heartbeat age at the end, s", "Note"], rows
    )


def profile_result() -> str:
    if not (ROOT / EVIDENCE / "outputs/i1/sequence.json").exists():
        return NOT_MEASURED
    found = profile_verdict(_raw("i1/sequence.json")["runs"][1:])
    items = {name: None for one in found["items"].values() for name in one}
    rows: list[list[object]] = [
        [name, *(found["items"][k].get(name, "") for k in "ADM")] for name in items
    ]
    ratios, noise = found["ratios_to_a"], found["noise_a"]
    for name in ("throughput", "latency_p95"):
        told = f"noise {noise[name]}"
        rows.append([f"{name}, ratio to A", told, ratios["D"][name], ratios["M"][name]])
    rows.append(["**Verdict**", f"**{found['overall']}**", f"profile `{found['profile']}`", ""])
    return _table(["Item", "A", "D", "M"], rows)


def _quiet_runs() -> list[Any]:
    names = (f"i2/run-{n}.json" for n in (1, 2))
    return [_raw(name) for name in names if (ROOT / EVIDENCE / "outputs" / name).exists()]


def quiet() -> str:
    rows: list[list[object]] = []
    for run in _quiet_runs():
        valid = "yes" if run["valid"] else "no: " + "; ".join(run["invalid_reasons"])
        for name, one in run.get("verdict_i2", {}).items():
            states = ", ".join(f"{k} {v}" for k, v in sorted(one["states"].items()))
            upper = f"{one['share_detected_upper_95']:.1%}"
            cells = [run["attempt"], valid, f"`{name}`", one["windows"], states]
            rows.append([*cells, one["missing"], one["alerts"], upper, one["result"]])
    head = ["Run", "Valid", "Detector", "Windows", "States", "Missing", "Alerts"]
    head += ["Upper bound of the share detected", "Criterion"]
    return _table(head, rows) if rows else NOT_MEASURED


def staleness() -> str:
    rows: list[list[object]] = []
    for run in _quiet_runs():
        if one := run.get("i3"):
            doubled = one["windows_with_two_detections"]
            cells = [run["attempt"], one["stale_after_s"], one["metric_then"], one["fresh_after_s"]]
            rows.append([*cells, doubled, one["second_alerts"], one["result"]])
    head = ["Run", "Stale after, s", "Metric then, s", "Fresh again after, s"]
    head += ["Windows with two detections", "Second alerts", "Criterion"]
    return _table(head, rows) if rows else NOT_MEASURED


BLOCKS: Final[dict[str, Callable[[], str]]] = {
    function.__name__: function
    for function in (
        *(
            detectors,
            states,
            metrics,
            sweep,
            levels,
            seeds,
            proof,
            channels,
            gates,
            tests,
            decisions,
        ),
        *(profile_runs, profile_result, quiet, staleness),
    )
}
# Which document must have which tables. One that is not written yet is not asked.
WHERE: Final = {
    GUIDE: ("detectors", "states", "metrics"),
    RECORD: ("seeds",),
    RESULTS: ("sweep", "seeds", "levels", "profile_runs", "profile_result", "quiet", "staleness"),
    REPORT: ("gates", "tests", "detectors", "sweep", "seeds", "proof", "channels", "decisions"),
}


def blocks(read: Read) -> Iterator[str]:
    for path, names in WHERE.items():
        if not (ROOT / path).exists():
            continue
        found = dict(_BLOCK.findall(read(path).replace("\r\n", "\n")))
        for name in names:
            if name not in found:
                yield f"{path}: the table {name} is missing"
        for name, text in found.items():
            if name not in BLOCKS:
                yield f"{path}: nobody makes a table called {name}"
            elif text != BLOCKS[name]():
                yield f"{path}: the table {name} is not what the sources give"


# ----- numbers and sentences


def sentences() -> Iterator[tuple[str, str]]:
    """Sentences made from the code. Each must be in its document word for word."""
    settings, window = Settings(), load_current()[0].window
    yield GUIDE, f"| `DRIFTWATCH_DETECTOR_INTERVAL_S` | {settings.detector_interval_s} |"
    yield GUIDE, f"| `DRIFTWATCH_DETECTOR_METRICS_PORT` | {settings.detector_metrics_port} |"
    yield GUIDE, f"A window is judged once, {window.settle_s} s after its end"
    yield GUIDE, f"at most {window.max_revisions} times and for one hour"
    yield GUIDE, f"Above {alert_routes.HEARTBEAT_STALE_S} the runner is stale"
    yield PREREGISTRATION, f"The heartbeat is stale after {alert_routes.HEARTBEAT_STALE_S} s"
    latency, *_, quality = load_current()
    for name, one in (("window", latency.minimum_sample.window),):
        yield PREREGISTRATION, f"| Minimum sample, {name} | {one} | {one} |"
    ratio, drop = latency.method, quality.method
    yield PREREGISTRATION, f"median at least {ratio.least_change:g} times the baseline's"
    yield PREREGISTRATION, f"mean at least {drop.least_change:.2f} below the baseline's"
    yield (
        PREREGISTRATION,
        f"| ratio {ratio.critical_change:.1f} | ratio {ratio.critical_change:.1f} | drop"
        f" {drop.critical_change:.2f} |",
    )
    yield PREREGISTRATION, f"rate {quality.sample.rate:g}, seed `{quality.sample.seed}`"


_CLOSED: Final = re.compile(r"(?i)\b6A-\d+\b[^|.\n]{0,40}\b(?:is|are|was|were) closed\b")


def _patterns(path: str, text: str, recorded: dict[str, Any]) -> Iterator[str]:
    """The judge is ADVISORY, nobody closed a gate, and a gate has its recorded state."""
    for line in text.splitlines():
        for match in _CLOSED.finditer(line):
            if not re.search(r"(?i)\b(?:no|not|none|never|nobody)\b", match[0]):
                yield f"{path}: {match[0]!r}: no gate of Phase 6A is closed"
        for told in re.findall(r"(?<![\d,.])(\d+ of (?:\d+)) (?:mutations|statements)", line):
            if told not in recorded["counts"]:
                yield f"{path}: {told}: no such count is recorded"
        for run, state in re.findall(r"\b(\d{11})\b[^|\n]{0,12}\b(green|red|cancelled)\b", line):
            known = recorded["ci_runs"].get(run)
            if known is not None and known != state:
                yield f"{path}: CI run {run} was {known}, not {state}"
    for pattern in phase6_statements._JUDGE:
        for match in re.finditer(pattern, text):
            begin = max(text.rfind(mark, 0, match.start()) for mark in (". ", "\n", "| ", ": "))
            if not phase6_statements._NOT.search(text[begin + 1 : match.end()]):
                yield f"{path}: {match[0]!r}: the judge is ADVISORY, its labels are an AI's"


# ----- the manifest


def manifest(read: Read) -> Iterator[str]:
    """Every raw file: its hash, and the kind and the commit that the file itself names."""
    if not (ROOT / MANIFEST).exists():
        return
    folder, named = ROOT / EVIDENCE, set()
    for line in read(MANIFEST).splitlines():
        cells = phase6_statements._cells(line) if line.startswith("| [") else []
        match = re.match(r"\[([^\]]+)\]\(([^)]+)\)", cells[0]) if len(cells) == 5 else None
        if match is None:
            continue
        path = folder / match[2]
        named.add(match[2])
        if not path.is_file():
            yield f"{MANIFEST}: {match[2]} is not there"
            continue
        digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if cells[2].strip("`") != digest:
            yield f"{MANIFEST}: {match[2]} has another SHA-256"
        if path.suffix != ".json":
            continue
        value = json.loads(path.read_text("utf-8"))
        kind = value["header"].removeprefix("evidence kind: ").split(";")[0]
        if (cells[1], cells[4].strip("`")) != (kind, value["commit"]):
            yield f"{MANIFEST}: {match[2]} says {kind} and {value['commit']}"
    for path in sorted((folder / "outputs").rglob("*")):
        name = path.relative_to(folder).as_posix()
        if path.is_file() and name not in named:
            yield f"{MANIFEST}: {name} is not listed"


# ----- all of it


def mistakes(read: Read) -> Iterator[str]:
    if not (ROOT / FACTS).exists():
        yield f"{FACTS} is missing"
        return
    recorded = json.loads(read(FACTS))
    yield from blocks(read)
    for path, wanted in (*sentences(), *map(tuple, recorded["must_say"])):
        if wanted not in read(path).replace("**", ""):
            yield f"{path}: must say: {wanted}"
    for path, sha256 in recorded["locked"].items():
        if phase6_statements.text_hash_of(read, path) != sha256:
            yield f"{path}: must never change, and did"
    for path in DOCUMENTS:
        if (ROOT / path).exists():
            yield from _patterns(path, read(path).replace("**", ""), recorded)
    yield from manifest(read)


def write() -> None:
    for path in WHERE:
        file = ROOT / path
        if not file.exists():
            continue
        text = file.read_text("utf-8")
        new = _BLOCK.sub(lambda m: f"<!-- 6a:{m[1]} -->\n{BLOCKS[m[1]]()}<!-- /6a -->", text)
        if new != text:
            file.write_text(new, encoding="utf-8", newline="\n")


def main() -> int:
    if "--write" in sys.argv[1:]:
        write()
    found = list(mistakes(lambda path: (ROOT / path).read_text("utf-8")))
    print("\n".join([*found, f"{len(found)} mistakes"]))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
