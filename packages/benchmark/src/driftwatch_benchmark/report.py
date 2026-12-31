"""The exports of one result: JSON, CSV and Markdown (gates P7-6, P7-9 and P7-10).

All of them are made from the stored result alone and are the same in every process. One result has
one kind, so no table can mix kinds; each table names its unit. The words that judge a detector
come from ``metrics.verdict``. Nothing here compares DriftWatch with anything else.
"""

import csv
import io
import json
from collections.abc import Iterable, Sequence
from typing import Any, Final

from driftwatch_benchmark import registries
from driftwatch_benchmark.intervals import LEVEL, RESAMPLES, SEED, Interval
from driftwatch_benchmark.metrics import (
    ABSURD,
    CONTROLLED,
    LEAST_DETECTED,
    MOST_FALSE,
    SIMPLE_CONTROLS,
    Rate,
    RunFigures,
    WindowFigures,
    run_figures,
    run_name,
    valid_runs,
    verdict,
    window_figures,
    with_controls,
)
from driftwatch_benchmark.records import Result, RunRecord
from driftwatch_benchmark.schema import Scenario

FORMAT: Final = "driftwatch-benchmark-report/1"
FILES: Final = ("report.json", "report.md", "windows.csv", "runs.csv")
WINDOW, RUN = "detector window", "scenario run"
UNDEFINED: Final = "undefined"
KINDS: Final = {
    "synthetic": "synthetic: made-up requests; no model answered",
    "fixture": "fixture: numbers recorded in Phase 6, drawn again; no model answered in this run",
    "live-model": "live-model: a real local model answered",
}
LIMITS: Final = (
    "The result holds for these injected faults, these detector configurations, this data and one "
    "laptop. It says nothing about faults that nobody injected.",
    "It is not a comparison with another product, and no claim of being better than anything "
    "follows from it.",
    "Held-out means held out from the calibration of this phase. The recorded answers were known "
    "to Phases 6 and 6A.",
    "The judge took no part. Its status is ADVISORY, and no human-validated label is used here.",
)


def _rate(rate: Rate) -> dict[str, Any]:
    return {
        "numerator": rate.n,
        "denominator": rate.d,
        "value": _round(rate.value),
        "interval": _interval(rate.interval),
        "method": rate.method,
    }


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 6)


def _interval(value: Interval | None) -> list[float] | None:
    return None if value is None else [round(value[0], 6), round(value[1], 6)]


def _windows(found: WindowFigures) -> dict[str, Any]:
    return {
        "unit": WINDOW,
        "runs": found.runs,
        "true_positive": found.tp,
        "false_positive": found.fp,
        "false_negative": found.fn,
        "true_negative": found.tn,
        "straddling_not_scored": found.straddling,
        "not_judged": found.not_judged,
        **{
            name: _rate(getattr(found, name))
            for name in ("precision", "recall", "f1", "specificity", "false_share")
        },
    }


def _runs(found: RunFigures) -> dict[str, Any]:
    return {
        "unit": RUN,
        "runs": found.runs,
        "evaluable": found.evaluable,
        "detected": found.detected,
        "missed": found.missed,
        "missed_share": _round(found.missed_share),
        "missed_interval": _interval(found.missed_interval),
        "detected_interval": _interval(found.detected_interval),
        "time_to_detect_s": {
            "values": list(found.times_s),
            "median": found.median_s,
            "median_interval": _interval(found.median_interval_s),
            "censored": found.missed,
        },
        "alerts": found.alerts,
        "false_alerts": found.false_alerts,
        "missed_runs": list(found.missed_runs),
        "false_alert_runs": list(found.false_alert_runs),
    }


def _level(value: float | str | None) -> str:
    return "none" if value is None else f"{value:g}" if isinstance(value, float) else value


def _groups(
    scenario: Scenario, runs: Sequence[RunRecord]
) -> list[tuple[str, bool, list[RunRecord]]]:
    """One group for each level, in the order of the scenario."""
    if scenario.fault is None:
        return [("none", False, list(runs))]
    return [
        (_level(_float(level.level)), level.expected, [r for r in runs if r.level == level.level])
        for level in scenario.fault.levels
    ]


def _float(value: float | str) -> float | str:
    return float(value) if isinstance(value, int | float) else value


def analysis(result: Result, result_sha256: str) -> dict[str, Any]:
    """Every figure of the report. The other formats take theirs from here."""
    header, runs = result.header, valid_runs(result)
    if header.controls:
        runs = [with_controls(run) for run in runs]
    by_name = {s.name: [r for r in runs if r.name == s.name] for s in result.scenarios}
    healthy = [run for s in result.scenarios if s.fault is None for run in by_name[s.name]]
    rows, verdicts, others = [], [], []
    for scenario in result.scenarios:
        own = by_name[scenario.name]
        detectors = list(scenario.detectors)
        control = header.controls and CONTROLLED in detectors
        if control:
            detectors += [*SIMPLE_CONTROLS, *([ABSURD] if _has(own, ABSURD) else [])]
        for detector in detectors:
            for level, expected, some in _groups(scenario, own):
                rows.append(
                    {
                        "scenario": scenario.name,
                        "fault": None if scenario.fault is None else scenario.fault.type,
                        "harmful": scenario.fault is not None and scenario.fault.harmful,
                        "level": level,
                        "expected": expected,
                        "detector": detector,
                        "windows": _windows(window_figures(some, detector)),
                        "runs": _runs(run_figures(some, detector)),
                    }
                )
            if scenario.fault is not None and scenario.fault.harmful:
                meant = [run for run in own if run.expected]
                if meant:
                    found = run_figures(meant, detector)
                    quiet = window_figures(healthy, detector) if healthy else None
                    share = None if quiet is None else quiet.false_share
                    verdicts.append(
                        {
                            "scenario": scenario.name,
                            "detector": detector,
                            "control": detector.startswith("control-"),
                            "evaluable_runs": found.evaluable,
                            "detected_runs": found.detected,
                            "detected_interval": _interval(found.detected_interval),
                            "false_share": None if share is None else _rate(share),
                            "verdict": "not formed"
                            if header.kind == "live-model"
                            else verdict(found, quiet),
                        }
                    )
        other = sorted(set(registries.DETECTORS) - set(scenario.detectors))
        for detector in other:
            alerts = sum(a.detector == detector for run in own for a in run.alerts)
            if _has(own, detector):
                others.append(
                    {
                        "scenario": scenario.name,
                        "detector": detector,
                        "unit": RUN,
                        "runs": len(own),
                        "runs_with_an_alert": sum(
                            any(a.detector == detector for a in run.alerts) for run in own
                        ),
                        "alerts": alerts,
                    }
                )
    missing = result.missing()
    return {
        "format": FORMAT,
        "kind": header.kind,
        "kind_meaning": KINDS[header.kind],
        "split": header.split,
        "header": header.model_dump(mode="json"),
        "result_sha256": result_sha256,
        "complete": not missing,
        "missing_runs": [list(one) for one in missing],
        "invalid_runs": [
            {"run": run_name(r), "attempt": r.attempt, "reasons": list(r.invalid)}
            for r in result.runs
            if not r.valid
        ],
        "uncertainty": {"level": LEVEL, "resamples": RESAMPLES, "seed": SEED},
        "rule": {"least_detected": LEAST_DETECTED, "most_false": MOST_FALSE},
        "scenarios": [
            {
                "scenario": s.name,
                "title": s.title,
                "sha256": s.sha256,
                "detectors": list(s.detectors),
                "injection_point": s.injection.point,
                "repeats": getattr(s.repeats, header.split),
                "runs": len(by_name[s.name]),
                "failed_requests": sum(r.failed_requests for r in by_name[s.name]),
                "requests": sum(r.requests for r in by_name[s.name]),
            }
            for s in result.scenarios
        ],
        "configurations": dict(sorted(runs[0].configurations.items())) if runs else {},
        "verdicts": verdicts,
        "rows": rows,
        "other_detectors": others,
        "limits": list(LIMITS),
    }


def _has(runs: Iterable[RunRecord], detector: str) -> bool:
    return any(detector in run.series for run in runs)


# ----- the formats


def json_text(found: dict[str, Any]) -> str:
    return json.dumps(found, indent=1, ensure_ascii=False, allow_nan=False) + "\n"


def _number(value: float | None, digits: int = 3) -> str:
    return UNDEFINED if value is None else f"{value:.{digits}f}"


def _shown(value: float | None, interval: Sequence[float] | None, digits: int = 3) -> str:
    if value is None:
        return UNDEFINED
    if interval is None:
        return f"{value:.{digits}f} (no interval)"
    return f"{value:.{digits}f} [{interval[0]:.{digits}f}, {interval[1]:.{digits}f}]"


def _table(head: Sequence[str], rows: Iterable[Sequence[object]]) -> list[str]:
    lines = [list(head), ["---"] * len(head), *rows]
    return [*("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines), ""]


def _seconds(value: float | None) -> str:
    return "none" if value is None else f"{value:.0f} s"


def markdown_text(found: dict[str, Any]) -> str:
    header, rows = found["header"], found["rows"]
    state = "complete" if found["complete"] else "**INCOMPLETE: runs are missing**"
    lines = [
        f"<!-- {FORMAT} -->",
        f"# Benchmark report: {header['set_id']}, {found['split'].replace('_', '-')} split",
        "",
        f"Evidence kind: **{found['kind_meaning']}**. {state[0].upper()}{state[1:]}.",
        "",
        *_table(
            ("Item", "Value"),
            [
                ("Run", header["run_id"]),
                ("Set", f"{header['set_id']} {header['set_version']}"),
                ("Hash of the set", header["set_sha256"][:12]),
                ("Result file", found["result_sha256"][:12]),
                ("Commit", header["commit"]),
                ("Freeze", (header["freeze_sha256"] or "none")[:12]),
                ("Planned runs", header["planned_runs"]),
                ("Data", header["drafts_note"]),
            ],
        ),
        "What it shows, and what not:",
        "",
        *[f"- {limit}" for limit in found["limits"]],
        "",
        "## Verdicts",
        "",
        f"Made from the figures by a fixed rule. **Meets the bar here:** lower bound of the share "
        f"of runs detected at least {LEAST_DETECTED:.2f}, and upper bound of the share of false "
        f"windows without a fault at most {MOST_FALSE:.2f}. **Weak:** one of the two is missed "
        "even at the favourable end of its interval. Only levels that the detector is meant to "
        "find count. Controls are weak by construction.",
        "",
        *_table(
            ("Scenario", "Detector", "Runs detected", "Share detected",
             "False windows without a fault", "Verdict"),
            [
                (
                    v["scenario"],
                    v["detector"] + (" (control)" if v["control"] else ""),
                    f"{v['detected_runs']} of {v['evaluable_runs']}",
                    _shown(
                        v["detected_runs"] / v["evaluable_runs"] if v["evaluable_runs"] else None,
                        v["detected_interval"],
                    ),
                    "none measured" if v["false_share"] is None
                    else _shown(v["false_share"]["value"], v["false_share"]["interval"]),
                    f"**{v['verdict']}**",
                )
                for v in found["verdicts"]
            ],
        ),
        f"## Windows (unit: {WINDOW})",
        "",
        "TP, FP, FN, TN are counts of windows. Straddling windows and windows that the detector "
        "did not judge are in no rate.",
        "",
        *_table(
            ("Scenario", "Level", "Meant to be found", "Detector", "TP", "FP", "FN", "TN",
             "Straddling", "Not judged", "Precision", "Recall", "F1", "Specificity"),
            [_window_row(row) for row in rows],
        ),
        f"## Runs (unit: {RUN})",
        "",
        "Time-to-detect runs from the declared start of the fault to the first attributable alert. "
        "A run without one is censored: it is in the column Missed and in no time.",
        "",
        *_table(
            ("Scenario", "Level", "Meant to be found", "Detector", "Runs", "Evaluable", "Missed",
             "Missed share", "Median time-to-detect", "Shortest, longest", "Alerts",
             "False alerts"),
            [_run_row(row) for row in rows],
        ),
        f"## Alerts of other detectors (unit: {RUN})",
        "",
        "They may be a side effect of the same fault or a mistake; the benchmark does not guess.",
        "",
        *_table(
            ("Scenario", "Detector", "Runs", "Runs with an alert", "Alerts"),
            [(o["scenario"], o["detector"], o["runs"], o["runs_with_an_alert"], o["alerts"])
             for o in found["other_detectors"]],
        ),
        "## Every miss and every false alert",
        "",
        "Repeats of the runs; their seeds are in the result file. Controls are left out.",
        "",
        *_table(
            ("Scenario", "Level", "Detector", "Missed repeats", "Repeats with a false alert"),
            [
                (row["scenario"], row["level"], row["detector"], _repeats(row, "missed_runs"),
                 _repeats(row, "false_alert_runs"))
                for row in rows
                if not row["detector"].startswith("control-")
                and (row["runs"]["missed_runs"] or row["runs"]["false_alert_runs"])
            ] or [("none", "", "", "", "")],
        ),
        "## Runs that are missing or invalid",
        "",
        *_table(
            ("Run", "What"),
            [
                *((" ".join(map(str, one)), "missing") for one in found["missing_runs"]),
                *((f"{i['run']}, attempt {i['attempt']}", "invalid: " + ", ".join(i["reasons"]))
                  for i in found["invalid_runs"]),
            ] or [("none", "")],
        ),
        "## Set-up",
        "",
        *_table(
            ("Scenario", "What it does", "Injection point", "Repeats", "Requests",
             "Failed requests"),
            [(s["scenario"], s["title"], s["injection_point"], s["repeats"], s["requests"],
              s["failed_requests"]) for s in found["scenarios"]],
        ),
        f"Intervals are two-sided at {LEVEL:.0%}. Rates over windows draw whole runs again, "
        f"{RESAMPLES:,} times with seed {SEED}; if all runs agree, the exact interval over runs is "
        "given. Shares of runs have the exact interval.",
    ]  # fmt: skip
    return "\n".join(lines) + "\n"


def _repeats(row: dict[str, Any], name: str) -> str:
    return ", ".join(text.rsplit(" ", 1)[1] for text in row["runs"][name]) or "none"


def _yes(row: dict[str, Any]) -> str:
    if not row["harmful"]:
        return "no fault"
    return "yes" if row["expected"] else "no"


def _window_row(row: dict[str, Any]) -> list[object]:
    w = row["windows"]
    counts = [w[n] for n in ("true_positive", "false_positive", "false_negative", "true_negative")]
    rates = [
        _shown(w[n]["value"], w[n]["interval"])
        for n in ("precision", "recall", "f1", "specificity")
    ]
    left = ", ".join(f"{name} {count}" for name, count in w["not_judged"].items()) or "0"
    place = [row["scenario"], row["level"], _yes(row), row["detector"]]
    return [*place, *counts, w["straddling_not_scored"], left, *rates]


def _run_row(row: dict[str, Any]) -> list[object]:
    r = row["runs"]
    time = r["time_to_detect_s"]
    middle = _seconds(time["median"])
    if time["median_interval"] is not None:
        low, high = time["median_interval"]
        middle += f" [{low:.0f}, {high:.0f}]"
    ends = f"{time['values'][0]:.0f} s, {time['values'][-1]:.0f} s" if time["values"] else "none"
    missed = "no fault" if not row["harmful"] else _shown(r["missed_share"], r["missed_interval"])
    place = [row["scenario"], row["level"], _yes(row), row["detector"]]
    return [*place, r["runs"], r["evaluable"], r["missed"], missed, middle, ends, r["alerts"],
            r["false_alerts"]]  # fmt: skip


_PLACE: Final = ("unit", "kind", "split", "scenario", "level", "expected", "detector")


def _csv(head: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(head)
    writer.writerows([UNDEFINED if cell is None else cell for cell in row] for row in rows)
    return out.getvalue()


def _placed(found: dict[str, Any], row: dict[str, Any], unit: str) -> list[object]:
    place = (row["scenario"], row["level"], row["expected"], row["detector"])
    return [unit, found["kind"], found["split"], *place]


def windows_csv(found: dict[str, Any]) -> str:
    counts = ("true_positive", "false_positive", "false_negative", "true_negative",
              "straddling_not_scored")  # fmt: skip
    rates = ("precision", "recall", "f1", "specificity")
    head = [*_PLACE, *counts, "not_judged"]
    head += [f"{name}{end}" for name in rates for end in ("", "_low", "_high")]
    rows = []
    for row in found["rows"]:
        w = row["windows"]
        cells: list[object] = [*(w[name] for name in counts), sum(w["not_judged"].values())]
        for name in rates:
            cells += [w[name]["value"], *(w[name]["interval"] or [None, None])]
        rows.append([*_placed(found, row, WINDOW), *cells])
    return _csv(head, rows)


def runs_csv(found: dict[str, Any]) -> str:
    plain = ("runs", "evaluable", "detected", "missed", "alerts", "false_alerts")
    head = [*_PLACE, *plain, "missed_share", "missed_low", "missed_high", "ttd_median_s",
            "ttd_low_s", "ttd_high_s", "ttd_shortest_s", "ttd_longest_s",
            "ttd_censored"]  # fmt: skip
    rows = []
    for row in found["rows"]:
        r = row["runs"]
        time = r["time_to_detect_s"]
        values = time["values"]
        ends = [values[0], values[-1]] if values else [None, None]
        cells = [*(r[name] for name in plain), r["missed_share"]]
        cells += [*(r["missed_interval"] or [None, None]), time["median"]]
        cells += [*(time["median_interval"] or [None, None]), *ends, time["censored"]]
        rows.append([*_placed(found, row, RUN), *cells])
    return _csv(head, rows)


def exports(result: Result, result_sha256: str) -> dict[str, str]:
    """The name and the content of every export."""
    found = analysis(result, result_sha256)
    texts = (json_text(found), markdown_text(found), windows_csv(found), runs_csv(found))
    return dict(zip(FILES, texts, strict=True))
