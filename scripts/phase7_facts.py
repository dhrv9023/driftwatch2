"""The facts of Phase 7 and the comparison of its documents with them (AR-8, AR-16, AR-24).

    uv run --locked python scripts/phase7_facts.py --write    # every generated table again

Tables between ``<!-- 7:name -->`` and ``<!-- /7 -->`` are made here from the scenario files, the
code and the stored results; the check makes them again and compares. What no file can give again
(test runs, CI runs, states of gates) is in docs/evidence/phase-7/facts.json. ``must_say`` there
holds sentences that must stay word for word.

Part of ``poe check-docs``. A new false sentence in words of its own is not noticed: there is no
source to compare a free sentence with.
"""

import hashlib
import json
import re
import sys
from collections.abc import Callable, Iterator, Sequence
from functools import cache
from pathlib import Path
from typing import Any, Final

import phase6_statements
from driftwatch_benchmark.intervals import exact
from driftwatch_benchmark.labels import attributable
from driftwatch_benchmark.metrics import LEAST_DETECTED, MOST_FALSE
from driftwatch_benchmark.records import RunRecord, read_result
from driftwatch_benchmark.report import exports as made_from
from driftwatch_benchmark.schema import Source, load_set
from driftwatch_cli.benchmark import split_questions
from driftwatch_cli.benchmark_command import BenchmarkExit
from driftwatch_cli.benchmark_traffic import load_pool
from driftwatch_evaluations.files import file_hash
from driftwatch_evaluations.release.decision import EXIT_CODES

ROOT: Final = Path(__file__).resolve().parents[1]
EVIDENCE: Final = "docs/evidence/phase-7"
OUTPUTS: Final = f"{EVIDENCE}/outputs"
FACTS: Final = f"{EVIDENCE}/facts.json"
MANIFEST: Final = f"{EVIDENCE}/MANIFEST.md"
RESULTS: Final = f"{EVIDENCE}/results.md"
REPORT: Final = f"{EVIDENCE}/completion-report.md"
GUIDE: Final = "docs/phase-7/benchmark.md"
MOVED: Final = "docs/evidence/fix-close-audit-2027-01/prompts.json"
ADDENDUM: Final = "docs/phase-7/ADDENDUM-2027-01-01.md"
PLAN: Final = "docs/phase-7/PLAN.md"
STATUS: Final = "docs/PROJECT_STATUS.md"
DOCUMENTS: Final = (
    "README.md",
    "CONTRIBUTING.md",
    STATUS,
    "docs/ADR/0024-phase-7-decisions.md",
    "docs/benchmark-methodology.md",
    PLAN,
    "docs/phase-7/PROGRESS.md",
    "docs/phase-7/RTM.md",
    "docs/phase-7/schema-review.md",
    GUIDE,
    ADDENDUM,
    RESULTS,
    REPORT,
    f"{EVIDENCE}/self-review.md",
)
NOT_MEASURED: Final = "Not measured yet.\n"
Read = Callable[[str], str]
_BLOCK: Final = re.compile(r"<!-- 7:([\w-]+) -->\n(.*?)<!-- /7 -->", re.S)


def _table(head: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    lines: list[Sequence[object]] = [head, ["---"] * len(head), *rows]
    return "".join("| " + " | ".join(str(cell) for cell in line) + " |\n" for line in lines)


def _json(name: str) -> Any:
    return json.loads((ROOT / OUTPUTS / name).read_text("utf-8"))


# ----- the generated tables


def scenarios() -> str:
    rows: list[list[object]] = []
    for name in ("fixture-1.json", "synthetic-1.json", "live-1.json"):
        for s in load_set(ROOT / "benchmarks" / name)[1]:
            levels = s.fault.levels if s.fault else []
            shown = [_level(x.level) + (" *" if x.expected else "") for x in levels]
            rows.append(
                [
                    f"`{s.name}`",
                    s.kind,
                    s.title,
                    f"`{s.injection.point}`",
                    ", ".join(f"`{d}`" for d in s.detectors),
                    ", ".join(shown) or "none",
                    f"{s.repeats.calibration} and {s.repeats.held_out}",
                ]
            )
    head = ["Scenario", "Kind", "What it does", "Injection point", "Detectors"]
    return _table(
        [*head, "Levels (* meant to be found)", "Repeats, calibration and held-out"], rows
    )


def _level(value: float | str | None) -> str:
    return "none" if value is None else value if isinstance(value, str) else f"{value:g}"


def exit_codes() -> str:
    meaning = {
        "WRITTEN": "report written, whatever it says of a detector",
        "NOT_READY": "PostgreSQL cannot be reached, or the throwaway database cannot be made",
        "SCENARIO_REFUSED": "a scenario, a set, a setting or a stored result was refused",
        "RUNS_MISSING": "report written, but runs are missing or invalid",
        "HELD_OUT_REFUSED": "the held-out split must not be used now",
        "OUTPUT_REFUSED": "the place of the output is not acceptable",
    }
    return _table(
        ["Code", "Name", "Meaning"],
        [[code.value, f"`{code.name}`", meaning[code.name]] for code in BenchmarkExit],
    )


@cache
def _made(path: Path, _: str) -> tuple[dict[str, Any], dict[str, str]]:
    """(figures, exports), made again from the stored runs and not copied from the stored report.
    Kept for one content of the file, because the intervals take seconds."""
    result, sha256 = read_result(path)
    texts = made_from(result, sha256)
    return json.loads(texts["report.json"]), texts


def _found(folder: str) -> dict[str, Any] | None:
    path = ROOT / OUTPUTS / folder / "results.json"
    return _made(path, file_hash(path))[0] if path.exists() else None


def _share(n: int, d: int, interval: Sequence[float] | None) -> str:
    if not d or interval is None:
        return "undefined"
    return f"{n / d:.3f} [{interval[0]:.3f}, {interval[1]:.3f}]"


def _verdicts(folder: str) -> str:
    found = _found(folder)
    if found is None:
        return NOT_MEASURED
    rows = []
    for v in found["verdicts"]:
        false = v["false_share"]
        shown = "none measured"
        if false is not None:
            shown = _share(false["numerator"], false["denominator"], false["interval"])
        rows.append(
            [
                f"`{v['scenario']}`",
                f"`{v['detector']}`",
                f"{v['detected_runs']} of {v['evaluable_runs']}",
                _share(v["detected_runs"], v["evaluable_runs"], v["detected_interval"]),
                shown,
                f"**{v['verdict']}**",
            ]
        )
    head = ["Scenario", "Detector", "Runs detected at levels meant to be found", "Share"]
    return _table([*head, "Share of false windows without a fault", "Verdict"], rows)


def _levels(folder: str) -> str:
    """Every level of every detector under test, controls apart. Unit: scenario run, but for the
    two columns that say window."""
    found = _found(folder)
    if found is None:
        return NOT_MEASURED
    rows = []
    for row in found["rows"]:
        if row["detector"].startswith("control-"):
            continue
        w, r = row["windows"], row["runs"]
        time = r["time_to_detect_s"]
        middle = "none" if time["median"] is None else f"{time['median']:.0f} s"
        if time["median_interval"] is not None:
            middle += " [{:.0f}, {:.0f}]".format(*time["median_interval"])
        meant = ("yes" if row["expected"] else "no") if row["harmful"] else "no fault"
        rows.append(
            [
                f"`{row['scenario']}`",
                row["level"],
                meant,
                f"`{row['detector']}`",
                f"{r['detected']} of {r['evaluable']}" if row["harmful"] else "no fault",
                middle,
                r["alerts"],
                r["false_alerts"],
                " / ".join(
                    str(w[n])
                    for n in ("true_positive", "false_positive", "false_negative", "true_negative")
                ),
                sum(w["not_judged"].values()),
            ]
        )
    head = ["Scenario", "Level", "Meant to be found", "Detector", "Runs detected"]
    head += ["Median time-to-detect", "Alerts", "False alerts", "Windows TP / FP / FN / TN"]
    return _table([*head, "Windows not judged"], rows)


def _controls(folder: str) -> str:
    found = _found(folder)
    if found is None:
        return NOT_MEASURED
    rows = [
        [
            f"`{v['detector']}`",
            f"{v['detected_runs']} of {v['evaluable_runs']}",
            _share(
                v["false_share"]["numerator"],
                v["false_share"]["denominator"],
                v["false_share"]["interval"],
            ),
            f"**{v['verdict']}**",
        ]
        for v in found["verdicts"]
        if v["control"]
    ]
    head = ["Control", "Runs detected", "Share of false windows without a fault", "Verdict"]
    return _table(head, rows)


def _runs() -> list[Path]:
    return sorted((ROOT / OUTPUTS).glob("*/results.json"))


def runs() -> str:
    """Every stored result of the phase, calibration included: nothing that ran is left out."""
    rows = []
    for path in _runs():
        result, sha256 = read_result(path)
        bad = [r for r in result.runs if not r.valid]
        rows.append(
            [
                f"`{path.parent.name}`",
                result.header.kind,
                result.header.split.replace("_", "-"),
                f"`{result.header.commit}`",
                result.header.planned_runs,
                len(result.runs) - len(bad),
                len(bad),
                len(result.missing()),
                f"`{sha256[:12]}`",
            ]
        )
    head = ["Result", "Kind", "Split", "Commit", "Planned runs", "Valid", "Invalid", "Missing"]
    return _table([*head, "Hash"], rows) if rows else NOT_MEASURED


HELD_OUT: Final = ("held-out-fixture-2", "held-out-synthetic-1", "held-out-live-1")


def _false_alerts(run: RunRecord, tested: Sequence[str]) -> tuple[int, int]:
    """(of a tested detector and not of the fault, of another detector)."""
    own = [a for a in run.alerts if a.detector in tested]
    return sum(not attributable(a, run, tested) for a in own), len(run.alerts) - len(own)


def by_kind() -> str:
    """Held-out runs and false alerts of each kind. There is no line for a sum (audit B-2)."""
    rows = []
    for folder in HELD_OUT:
        result, _ = read_result(ROOT / OUTPUTS / folder / "results.json")
        tested = {s.name: s.detectors for s in result.scenarios}
        sides: dict[str, list[RunRecord]] = {"calm": [], "harmless": [], "fault": []}
        for run in result.runs:
            side = "fault" if run.harmful else "harmless" if run.fault_start else "calm"
            sides[side].append(run)
        false = {
            side: [_false_alerts(r, tested[r.name]) for r in runs] for side, runs in sides.items()
        }
        own, other = (sum(pair[n] for pair in false["fault"]) for n in (0, 1))
        calm = sum(map(sum, [*false["calm"], *false["harmless"]]))
        rows.append([result.header.kind, *(len(runs) for runs in sides.values()), calm, own, other])
    head = ["Kind", "Runs without a fault", "Runs with a harmless change", "Runs with a fault"]
    head += ["False alerts in the runs without a fault or with a harmless change"]
    head += ["False alerts of a tested detector in runs with a fault"]
    return _table([*head, "Alerts of another detector in runs with a fault"], rows)


def _groundedness(sources: Sequence[Source], questions: Sequence[str]) -> float:
    """The mean over the questions of the mean of the recorded answers, as the detector counts:
    a failed call is left out, an answer that states nothing counts as 0."""
    pool = load_pool(ROOT, sources, questions)
    means = []
    for answers in pool.values():
        found = [a.supported / max(1, a.statements) for a in answers if a.error is None]
        means.append(sum(found) / len(found))
    return sum(means) / len(means)


def moved() -> dict[str, dict[str, float]]:
    """What each degraded prompt does to groundedness in the recorded answers, by split."""
    chosen = {s.scenario_id: s for s in load_set(ROOT / "benchmarks" / "fixture-1.json")[1]}
    given, found = chosen["prompt-regression"].injection, {}
    for split, questions in split_questions(ROOT).items():
        before = _groundedness(given.sources, questions)
        found[split.replace("_", "-")] = {
            str(level): round(_groundedness([source], questions) - before, 6)
            for level, source in given.changed.items()
        }
    return found


def prompts() -> str:
    """POST-HOC (audit finding B-1): the two degraded prompts apart, from the stored runs."""
    changes = moved()
    rows = []
    for folder in ("calibration-fixture-2", "held-out-fixture-2", "calibration-live-1",
                   "held-out-live-1"):  # fmt: skip
        found = _found(folder)
        assert found is not None  # noqa: S101 - the files are committed
        split = found["split"].replace("_", "-")
        for row in found["rows"]:
            if row["fault"] != "prompt_regression":
                continue
            runs, level = row["runs"], row["level"]
            interval = exact(runs["detected"], runs["evaluable"])
            shown = "none: one run"
            if runs["evaluable"] > 1 and interval is not None:
                shown = f"{interval[0]:.3f} to {interval[1]:.3f}"
            change = changes[split][level]
            moved_by = f"{change:+.3f}" if found["kind"] == "fixture" else "not stored"
            counted = f"{runs['detected']} of {runs['evaluable']}"
            rows.append([found["kind"], split, f"`{level}`", counted, shown, moved_by])
    head = ["Kind", "Split", "Prompt", "Runs found", "Exact 95 % interval of the share"]
    return _table([*head, "Change of groundedness in the recorded answers"], rows)


def gate_fixture() -> str:
    found = _json("gate-fixture.json")
    rows = []
    for row in found["rows"]:
        cells: list[object] = [row["change"], f"{row['share_of_questions']:.0%}"]
        for one in row["metrics"].values():
            mean = "undefined" if one["mean"] is None else f"{one['mean']:.3f}"
            over = " **over**" if one["over_tolerance"] else ""
            few = "" if one["enough_questions"] else " **too few**"
            cells.append(f"{mean} of {one['questions_counted']}{over}{few}")
        rows.append(cells)
    names = [f"`{name}`" for name in found["rows"][0]["metrics"]]
    return _table(["Change", "Share of the questions", *names], rows)


def release() -> str:
    folder = ROOT / OUTPUTS / "release"
    if not (folder / "candidates.json").exists():
        return NOT_MEASURED
    rows = []
    for name, reference in _json("release/candidates.json")["candidates"].items():
        for path in sorted(folder.glob(f"{name}*/conditions.json")):
            told = json.loads(path.read_text("utf-8"))
            decision = json.loads((path.parent / "decision.json").read_text("utf-8"))
            if EXIT_CODES[decision["outcome"]] != told["exit_code"]:
                raise ValueError(f"{name}: exit code and outcome differ")
            where = [f"`{r['code']}`" + (f" ({r['where']})" if r["where"] else "")
                     for r in decision["reasons"]]  # fmt: skip
            rows.append(
                [
                    f"`{name}`",
                    f"`{reference}`",
                    "no: " + ", ".join(told["invalid"]) if told["invalid"] else "yes",
                    decision["outcome"],
                    told["exit_code"],
                    ", ".join(where),
                ]
            )
    head = ["Candidate", "Release", "Run valid", "Outcome", "Exit code", "Reasons"]
    return _table(head, rows)


def release_rules() -> str:
    folder = ROOT / OUTPUTS / "release"
    if not (folder / "candidates.json").exists():
        return NOT_MEASURED
    rows = []
    for path in sorted(folder.glob("*/decision.json")):
        for rule in json.loads(path.read_text("utf-8"))["rules"]:
            low_high = rule["interval"]
            rows.append(
                [
                    f"`{path.parent.name}`",
                    f"`{rule['rule']}`",
                    rule["verdict"],
                    *(_plain(rule[n]) for n in ("baseline", "candidate", "value")),
                    "none" if low_high is None else " to ".join(map(_plain, low_high)),
                    _plain(rule["threshold"]),
                    rule["cases"],
                ]
            )
    head = ["Candidate", "Rule", "Verdict", "Baseline", "Candidate's figure", "Judged value"]
    return _table([*head, "Interval", "Limit", "Questions counted"], rows)


def _plain(value: object) -> str:
    return "none" if value is None else f"{value:.3f}" if isinstance(value, float) else str(value)


def rule() -> str:
    return _table(
        ["Bar", "Value"],
        [
            ["Lower bound of the share of runs detected, at least", f"{LEAST_DETECTED:.2f}"],
            ["Upper bound of the share of false windows, at most", f"{MOST_FALSE:.2f}"],
        ],
    )


def gates() -> str:
    """The state is the owner's and the evidence is the builder's."""
    recorded = json.loads((ROOT / FACTS).read_text("utf-8"))
    states = phase6_statements.gate_map(recorded)
    who = f"(owner, {recorded['owner_gate_decisions']['date']})"
    rows = [[g, f"{states[g]} {who}", one["evidence"]] for g, one in recorded["gates"].items()]
    return _table(["Gate", "State", "Evidence"], rows)


def tests() -> str:
    found = json.loads((ROOT / FACTS).read_text("utf-8"))["tests"]
    return _table(["Group", "Result", "Tree"], [[k, *v] for k, v in found.items()])


def decisions() -> str:
    """Section 3 of the plan, so that the report cannot tell another story."""
    text = (ROOT / PLAN).read_text("utf-8")
    section = text[text.index("\n## 3. ") : text.index("\n## 4. ")]
    found = "".join(f"{line}\n" for line in section.splitlines() if line.startswith("|"))
    return re.sub(r"\]\((?![./]|https?:|#)", "](../../phase-7/", found)  # Links from the report.


# The stored results by the name of their tables. A repeated calibration adds an entry.
STORED: Final = {
    "calibration-fixture": "calibration-fixture-1",
    "calibration-synthetic": "calibration-synthetic-1",
    "held-out-fixture": "held-out-fixture-2",
    "held-out-synthetic": "held-out-synthetic-1",
    "calibration-live": "calibration-live-1",
    "held-out-live": "held-out-live-1",
}
BLOCKS: Final[dict[str, Callable[[], str]]] = {
    function.__name__.replace("_", "-"): function
    for function in (scenarios, exit_codes, runs, by_kind, prompts, gate_fixture,
                     release, release_rules, rule,
                     gates, tests, decisions)
}  # fmt: skip
BLOCKS.update({f"levels-{k}": (lambda f=v: _levels(f)) for k, v in STORED.items()})
BLOCKS.update({f"verdicts-{k}": (lambda f=v: _verdicts(f)) for k, v in STORED.items()})
BLOCKS["controls-held-out"] = lambda: _controls(STORED["held-out-fixture"])
# Which document must have which tables. One that is not written yet is not asked.
WHERE: Final[dict[str, tuple[str, ...]]] = {
    GUIDE: ("scenarios", "exit-codes", "rule"),
    ADDENDUM: ("prompts", "by-kind"),
    RESULTS: (
        "runs",
        "by-kind",
        "prompts",
        "gate-fixture",
        *(f"levels-{name}" for name in STORED),
        *(f"verdicts-held-out-{name}" for name in ("fixture", "synthetic")),
        "controls-held-out",
        "release",
        "release-rules",
    ),
    REPORT: ("gates", "tests", "runs", "by-kind", "prompts",
             "decisions", "verdicts-held-out-fixture",
             "verdicts-held-out-synthetic", "release"),
}  # fmt: skip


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


# ----- stored exports


def exports() -> Iterator[str]:
    """A committed export must be what its result gives, so that no figure can be polished."""
    for path in _runs():
        for name, text in _made(path, file_hash(path))[1].items():
            kept = path.parent / name
            if not kept.exists() or kept.read_text("utf-8") != text:
                yield f"{OUTPUTS}/{path.parent.name}/{name}: not what the stored runs give"


# ----- sentences


_BEST: Final = re.compile(
    r"(?i)\b(?:better than|superior to|outperforms?|state[- ]of[- ]the[- ]art"
    r"|best[- ]in[- ]class)\b"
)


def _patterns(path: str, text: str, recorded: dict[str, Any]) -> Iterator[str]:
    """The judge is ADVISORY, a gate has the owner's state, and no product is worse than this."""
    for line in text.splitlines():
        yield from phase6_statements.told_states(path, line, phase6_statements.gate_map(recorded))
        for match in _BEST.finditer(line) if "phase-7" in path or path == GUIDE else ():
            just_before = line[max(0, match.start() - 25) : match.start()]
            if not re.search(r"(?i)\b(?:no|not|never|nothing)\b", just_before):
                yield f"{path}: {match[0]!r}: the benchmark compares nothing"
        if "phase-7" in path:
            for told in re.findall(r"(?<![\d,.])(\d+ of \d+) (?:mutations|statements)", line):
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


def _told(value: dict[str, Any]) -> tuple[str, str]:
    """(kind, commit) as the file itself names them."""
    header = value["header"]
    if isinstance(header, dict):
        return header["kind"], header["commit"]
    return header.removeprefix("evidence kind: ").split(";")[0], value["commit"]


def manifest(read: Read) -> Iterator[str]:
    """Every raw file: its hash, and the kind and the commit that the file itself names."""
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
        if path.suffix != ".json" or path.name in ("saved-run.json", "decision.json"):
            continue
        told = _told(json.loads(path.read_text("utf-8")))
        if (cells[1], cells[4].strip("`")) != told:
            yield f"{MANIFEST}: {match[2]} says {told[0]} and {told[1]}"
    for path in sorted((folder / "outputs").rglob("*")):
        name = path.relative_to(folder).as_posix()
        if path.is_file() and name not in named:
            yield f"{MANIFEST}: {name} is not listed"


def write_manifest() -> None:
    """Rows for files that are not listed yet. The command of a new row is filled in by hand."""
    path = ROOT / MANIFEST
    text = path.read_text("utf-8")
    folder, added = ROOT / EVIDENCE, []
    for one in sorted((folder / "outputs").rglob("*")):
        name = one.relative_to(folder).as_posix()
        if not one.is_file() or f"]({name})" in text:
            continue
        digest = hashlib.sha256(one.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        beside = [one, *(one.parent / n for n in ("results.json", "conditions.json"))]
        source = next(
            p for p in beside
            if p.exists() and p.suffix == ".json" and p.name not in ("saved-run.json",
                                                                     "decision.json")
        )  # fmt: skip
        kind, commit = _told(json.loads(source.read_text("utf-8")))
        link = f"[{name.removeprefix('outputs/')}]({name})"
        added.append(f"| {link} | {kind} | `{digest}` | COMMAND | `{commit}` |\n")
    if added:
        path.write_text(text.rstrip("\n") + "\n" + "".join(added), encoding="utf-8", newline="\n")


# ----- all of it


def mistakes(read: Read) -> Iterator[str]:
    if not (ROOT / FACTS).exists():
        yield f"{FACTS} is missing"
        return
    recorded = json.loads(read(FACTS))
    yield from blocks(read)
    if json.loads(read(MOVED)) != moved():
        yield f"{MOVED}: not what the recorded answers give"
    for path, wanted in map(tuple, recorded["must_say"]):
        if wanted not in read(path).replace("**", ""):
            yield f"{path}: must say: {wanted}"
    for path, sha256 in recorded["locked"].items():
        if phase6_statements.text_hash_of(read, path) != sha256:
            yield f"{path}: must never change, and did"
    for path in DOCUMENTS:
        if (ROOT / path).exists():
            yield from _patterns(path, read(path).replace("**", ""), recorded)
    yield from manifest(read)
    yield from exports()


def write() -> None:
    for path in WHERE:
        file = ROOT / path
        if not file.exists():
            continue
        text = file.read_text("utf-8")
        new = _BLOCK.sub(lambda m: f"<!-- 7:{m[1]} -->\n{BLOCKS[m[1]]()}<!-- /7 -->", text)
        if new != text:
            file.write_text(new, encoding="utf-8", newline="\n")
    write_manifest()


def main() -> int:
    if "--write" in sys.argv[1:]:
        write()
    found = list(mistakes(lambda path: (ROOT / path).read_text("utf-8")))
    print("\n".join([*found, f"{len(found)} mistakes"]))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
