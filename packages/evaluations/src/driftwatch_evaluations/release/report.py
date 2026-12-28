"""The decision as files: JSON for machines, Markdown for people (gate P6-11).

Both come from the artifact alone. Text from a saved run is reduced to plain characters before it
enters the Markdown, because a saved run can come from elsewhere.
"""

import json
import re
from collections.abc import Sequence
from typing import Any, Final

KINDS: Final = {
    "live-model": "live-model: answers of a real model",
    "stub": "stub: a fixed program answered, no model",
    "fixture": "fixture: made-up answers for a test",
}
_UNSAFE: Final = re.compile(r"[^\w .,:;@/#%()+=-]")


def json_text(artifact: dict[str, Any]) -> str:
    return json.dumps(artifact, indent=1, ensure_ascii=False, allow_nan=False) + "\n"


def markdown_text(artifact: dict[str, Any]) -> str:
    a = artifact
    run, data, policy, judge = a["run"], a["dataset"], a["policy"], a["judge"]
    lines = [
        f"<!-- {a['format']} -->",
        f"# Release decision: {a['outcome']}",
        "",
        f"Evidence kind: **{KINDS[a['evidence_kind']]}**. Exit code {a['exit_code']}.",
        "",
        *_origin(a),
        *_table(
            ("Item", "Value"),
            [
                ("Decision", a["decision_id"]),
                ("Project", a["project_id"]),
                ("Baseline", a["asked"].get("baseline")),
                ("Candidate", a["asked"].get("candidate")),
                ("Policy", f"{policy['policy_id']} {policy['version']} ({policy['sha256'][:12]})"),
                ("Saved run", f"{run['run_id']} ({run['sha256'][:12]}), {run['state']}"),
                ("Started, finished", f"{run['started_at']}, {run['finished_at']}"),
                ("Dataset", f"{data['id']} {data['version']} ({data['sha256'][:12]})"),
                (
                    "Cases",
                    f"{data['cases']}, of these {data['unreviewed_draft_cases']} are drafts that "
                    "no person has reviewed",
                ),
                ("Repeats per arm", run["repeats"]),
                ("A/A status", a["aa"]["status"]),
            ],
        ),
        "",
        "## Reasons",
        "",
        *[
            f"- `{_safe(r['code'])}`" + (f" at {_safe(r['where'])}" if r["where"] else "")
            for r in a["reasons"]
        ],
        "",
        *_always(a),
        "## Rules",
        "",
        "The interval is a percentile bootstrap over the cases at level "
        f"{policy['interval_level']}, {policy['resamples']} resamples, seed {policy['seed']}. A "
        "change is candidate minus baseline.",
        "",
        *_rules(a["rules"]),
        "",
        "## The baseline against itself (A/A)",
        "",
        *_rules(a["aa"]["rules"]),
        "",
        "## Shown, not judged",
        "",
        *_table(
            ("Metric", "Baseline", "Candidate", "Change", "Interval", "Cases", "Advisory"),
            [
                (
                    m["metric"],
                    m["baseline"],
                    m["candidate"],
                    m["value"],
                    _interval(m["interval"]),
                    m["cases"],
                    "yes" if m["advisory"] else "no",
                )
                for m in a["shown_only"]
            ],
        ),
        "",
        f"Judge: {'used' if judge['used'] else 'not used'}, status {judge['status']}. "
        "Results of a judge without a passing validation by a person never decide.",
        "",
        "## Releases",
        "",
        *_table(
            ("Part", *a["releases"]),
            [
                (part, *(_part(used, part) for used in a["releases"].values()))
                for part in ("release", "prompt", "model", "model digest", "runtime", "retrieval")
            ],
        ),
        "",
        "## Arms",
        "",
        *_table(
            ("Arm", "Answers", "Failed", "P95 ms", "Input tokens", "Output tokens", "Cost"),
            [
                (
                    name,
                    arm["answers"],
                    arm["failed"],
                    arm["p95_ms"],
                    arm["input_tokens"],
                    arm["output_tokens"],
                    _cost(arm["cost"]),
                )
                for name, arm in a["arms"].items()
            ],
        ),
        "",
        "## Cases that failed or lost most",
        "",
        *_cases(a),
    ]
    return "\n".join(lines) + "\n"


def origin_text(verified: dict[str, Any]) -> str:
    """Said by the report and by the command."""
    text = (
        "made by the runner of this gate"
        if verified["origin"] == "runner"
        else "imported from a file, so it counts as a fixture whatever it says"
    )
    if verified["hash_covers"] != "whole run":
        text += "; format 1: hash covers answers only"
    return text


def _origin(artifact: dict[str, Any]) -> list[str]:
    if "verified" not in artifact:
        return []
    return [f"Saved run: {origin_text(artifact['verified'])}.", ""]


def _always(artifact: dict[str, Any]) -> list[str]:
    """The questions that the candidate failed in every repeat."""
    found = artifact.get("always_failing")
    if found is None:
        return []
    if not found["applies"]:
        text = ["Not applicable: one repeat cannot show that a question always fails."]
    else:
        text = [
            f"- {_safe(case_id)}: {what}"
            for name, what in (
                ("blocking", "new, never failed in the baseline"),
                ("pre_existing", "pre-existing always-failing, does not block"),
                ("sometimes_in_baseline", "also fails sometimes in the baseline, does not block"),
            )
            for case_id in found[name]
        ] or ["None."]
        if not found["blocks"]:
            text.append("The policy lists these questions only; none of them blocks.")
    return ["## Questions that always fail", "", *text, ""]


def _rules(rules: Sequence[dict[str, Any]]) -> list[str]:
    return _table(
        (
            "Rule",
            "Verdict",
            "Threshold",
            "Baseline",
            "Candidate",
            "Value",
            "Interval",
            "Cases",
            "Left out",
        ),
        [
            (
                r["rule"],
                r["verdict"],
                r["threshold"],
                r["baseline"],
                r["candidate"],
                r["value"],
                _interval(r["interval"]),
                r["cases"],
                r["excluded_cases"],
            )
            for r in rules
        ],
    )


def _cases(artifact: dict[str, Any]) -> list[str]:
    lines = [
        f"- {_safe(name)}: {_safe(f['case_id'])}, repeat {f['repeat']}, {_safe(f['error'])}"
        for name, arm in artifact["arms"].items()
        for f in arm["failed_answers"]
    ]
    lines += [
        f"- {_safe(rule['metric'])}: {_safe(w['case_id'])}, "
        f"{_shown(w['baseline'])} to {_shown(w['candidate'])}"
        for rule in artifact["rules"]
        for w in rule["worst_cases"]
    ]
    return lines or ["None."]


def _part(used: dict[str, Any], part: str) -> Any:
    if part == "model digest":
        return used["model_content"]["digest"] or "unknown"
    if part == "runtime":
        return used["model_content"]["runtime"] or "unknown"
    return f"{used[part]['name']}@{used[part]['version']} ({used[part]['content_sha256'][:12]})"


def _cost(cost: dict[str, Any]) -> str:
    known = "unknown" if cost["known_total"] is None else f"{cost['known_total']} USD"
    more = f", {cost['unknown_answers']} unknown" if cost["unknown_answers"] else ""
    return f"{known}{more} ({', '.join(cost['states'])}; {', '.join(cost['bases'])})"


def _interval(interval: Sequence[float] | None) -> str:
    return "none" if interval is None else f"{_shown(interval[0])} to {_shown(interval[1])}"


def _table(head: Sequence[str], rows: Sequence[Sequence[Any]]) -> list[str]:
    if not rows:
        return ["None."]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return lines + ["| " + " | ".join(_safe(_shown(cell)) for cell in row) + " |" for row in rows]


def _shown(value: Any) -> str:
    if value is None:
        return "none"
    return f"{value:.6g}" if isinstance(value, float) else str(value)


def _safe(text: str) -> str:
    return _UNSAFE.sub("?", text)
