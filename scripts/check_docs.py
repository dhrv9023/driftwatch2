"""Compare what the documents say with what the code does: uv run --locked poe check-docs

Part of ``poe check`` and of CI (docs/phase-4/PLAN.md section 8). It covers the numbers, names and
links that the documents of Phases 4 to 7 and the two entry documents state. One line per mistake;
exit status 0 only if there is none. It reads files and code, and needs no service.
"""

import json
import re
import statistics
import sys
import tomllib
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Final

import phase5_facts
import phase6_facts
import phase6a_facts
import phase7_facts
import statements
from driftwatch_api import parameters
from driftwatch_core.settings import Settings
from driftwatch_ingest import metrics, pricing, queries
from prometheus_client import CollectorRegistry

ROOT: Final = Path(__file__).resolve().parents[1]
PHASE4: Final = ROOT / "docs" / "phase-4"
PHASE5: Final = ROOT / "docs" / "phase-5"
PHASE6: Final = ROOT / "docs" / "phase-6"
PHASE6A: Final = ROOT / "docs" / "phase-6a"
PHASE7: Final = ROOT / "docs" / "phase-7"
# Each matrix, with the least number of rows that a correct reading finds.
MATRICES: Final = {
    "docs/phase-4/RTM.md": 60,
    "docs/phase-5/RTM.md": 116,
    "docs/phase-6/RTM.md": 86,
    "docs/phase-6a/RTM.md": 75,
    "docs/phase-7/RTM.md": 114,
}
STATUSES: Final = frozenset({"planned", "built", "verified", "open", "accepted", "watched"})
DEFERRED: Final = re.compile(r"deferred: Phase \d+[AB]?")  # A deferred row names its target.
# The rows of the register that each plan assigns: the letter of their ids and their number.
REGISTERS: Final = {
    "docs/phase-4/PLAN.md": ("B", 17),
    "docs/phase-5/PLAN.md": ("E", 24),
    "docs/phase-6/PLAN.md": ("H", 10),
    "docs/phase-6a/PLAN.md": ("J", 4),
    "docs/phase-7/PLAN.md": ("K", 7),
}
NEW_TEST_FILES: Final = (  # the test files that Phases 4 to 7 added
    "contract/test_chunking_freeze.py",
    "contract/test_contract_1_1.py",
    "contract/test_docs_check.py",
    "contract/test_phase5_facts.py",
    "contract/test_phase6_facts.py",
    "contract/test_phase6_statements.py",
    "contract/test_phase6a_statements.py",
    "contract/test_phase7_statements.py",
    "contract/test_secret_scan.py",
    "integration/test_benchmark_stack.py",
    "contract/test_statements.py",
    "integration/test_dead_letter_retention.py",
    "integration/test_database_roles.py",
    "integration/test_decision_store.py",
    "integration/test_detection_store.py",
    "integration/test_evaluation_store.py",
    "integration/test_observability_stack.py",
    "integration/test_privacy_matrix.py",
    "integration/test_query_stack.py",
    "integration/test_registry.py",
    "integration/test_release_stack.py",
    "unit/test_benchmark_check.py",
    "unit/test_benchmark_guards.py",
    "unit/test_benchmark_live.py",
    "unit/test_benchmark_metrics.py",
    "unit/test_benchmark_records.py",
    "unit/test_benchmark_schema.py",
    "unit/test_benchmark_traffic.py",
    "unit/test_code_pins.py",
    "unit/test_fault_sizes.py",
    "unit/test_judge_output_limit.py",
    "unit/test_alert_api.py",
    "unit/test_check_decisions.py",
    "unit/test_claims.py",
    "unit/test_cli.py",
    "unit/test_comparison_api.py",
    "unit/test_dataset.py",
    "unit/test_detection.py",
    "unit/test_detection_quality.py",
    "unit/test_detector_runner.py",
    "unit/test_evaluation_api.py",
    "unit/test_evaluators.py",
    "unit/test_held_out_records.py",
    "unit/test_heldout_guard.py",
    "unit/test_judge.py",
    "unit/test_judge_validation.py",
    "unit/test_labelling_kit.py",
    "unit/test_labels.py",
    "unit/test_measurement_samples.py",
    "unit/test_monitor.py",
    "unit/test_observability_files.py",
    "unit/test_output_guard.py",
    "unit/test_p4_11_verdict.py",
    "unit/test_p6a_verdict.py",
    "unit/test_phase5_documents.py",
    "unit/test_phase6_documents.py",
    "unit/test_pricing.py",
    "unit/test_query_api.py",
    "unit/test_questions.py",
    "unit/test_redaction_shapes.py",
    "unit/test_release_check.py",
    "unit/test_release_decision.py",
    "unit/test_release_errors.py",
    "unit/test_release_policy.py",
    "unit/test_release_policy_v2.py",
    "unit/test_release_verification.py",
    "unit/test_release_versions.py",
    "unit/test_runner.py",
    "unit/test_statistics.py",
)
_LINK: Final = re.compile(r"\]\((?!https?:|#|mailto:)([^)#\s]+)(?:#[^)]*)?\)")


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _rows(text: str) -> Iterator[list[str]]:
    for line in text.splitlines():
        if line.startswith("|") and not line.startswith("|---"):
            yield [cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]


def _test_names(paths: Iterable[Path]) -> set[str]:
    names: set[str] = set()
    for path in paths:
        text = path.read_text(encoding="utf-8")
        names |= set(re.findall(r"^\s*(?:async )?def (test_\w+)", text, re.M))
    return names


# ----- the checks; each yields its mistakes


def matrix() -> Iterator[str]:
    """Every row of the RTM has known tests and an allowed status."""
    tests = _test_names((ROOT / "tests").rglob("test_*.py"))
    for path, least in MATRICES.items():
        yield from _matrix(path, least, tests)


def _matrix(path: str, least: int, tests: set[str]) -> Iterator[str]:
    found = 0
    for row in _rows(_read(path)):
        if len(row) != 10 or row[0] == "Id":
            continue
        found += 1
        planned = row[8] == "planned" and row[5].startswith("planned: ")
        for name in re.findall(r"`(test_\w+)`", row[5]):
            if name not in tests and not planned:
                yield f"RTM {row[0]}: no test is called {name}"
        if row[8] not in STATUSES and not DEFERRED.fullmatch(row[8]):
            yield f"RTM {row[0]}: unknown status {row[8]!r}"
        if row[8] == "verified" and "`test_" not in row[5] and not row[5].startswith("none: "):
            yield f"RTM {row[0]}: verified, but no test and no reason for that"
    if found < least:
        yield f"RTM: {path}: only {found} rows were understood"


def tests_have_rows() -> Iterator[str]:
    """No new test is without a row of the RTM."""
    text = "".join(map(_read, MATRICES))
    for name in sorted(_test_names(ROOT / "tests" / path for path in NEW_TEST_FILES)):
        if f"`{name}`" not in text:
            yield f"RTM: {name} belongs to no row"


def register() -> Iterator[str]:
    """All rows of the register for a phase are assigned in its plan."""
    for path, (letter, count) in REGISTERS.items():
        text = _read(path)
        section = re.split(r"\n##+ ", text[text.index("\n## 6. ") + 1 :])[0]
        ids = [row[0] for row in _rows(section) if re.fullmatch(rf"{letter}\d+", row[0])]
        if ids != [f"{letter}{n}" for n in range(1, count + 1)]:
            yield f"{path}: section 6 does not list {letter}1 to {letter}{count} once each"


def figures() -> Iterator[str]:
    """Numbers in sentences. Each pattern must be found, and its number must be the code's."""
    settings = Settings()
    api = "docs/phase-4/query-api.md"
    told, readme = "docs/phase-4/metrics.md", "README.md"
    prometheus, compose = "infra/prometheus.yaml", "docker-compose.yml"
    expected: list[tuple[str, str, object]] = [
        (api, r"longest window is (\d+) days", parameters.MAX_WINDOW.days),
        (api, r"at most (\d+) points", parameters.MAX_POINTS),
        (api, r"query string over ([\d,]+) characters", parameters.MAX_QUERY_CHARS),
        (api, r"summary has at most (\d+) groups", queries.MAX_GROUPS),
        (api, r"At most (\d+) events, oldest first", queries.MAX_EVENTS),
        (api, r"more than (\d+) queries in one second", settings.query_rate_limit_per_second),
        (api, r"DRIFTWATCH_QUERY_TIMEOUT_MS` \(([\d,]+)\)", settings.query_timeout_ms),
        ("docs/phase-4/metrics.md", r"At most (\d+) from the API", _series(metrics.ApiMetrics)),
        ("docs/phase-4/metrics.md", r"and (\d+) from the worker", _series(metrics.WorkerMetrics)),
        ("docs/phase-3/sample-rag.md", r"`(\d+)` \| Captured", settings.content_retention_days),
        (told, r"which it does every (\d+) s", _found(r"scrape_interval: (\d+)s", prometheus)),
        (told, r"(\d+) s for requests and batches", int(metrics.DURATION_BUCKETS[-1])),
        (told, r"(\d+) s for the workload", int(metrics.WORKLOAD_BUCKETS[-1])),
        (told, r"(\d+) s for the delay", int(metrics.DELAY_BUCKETS[-1])),
        (told, r"Prometheus keeps (\d+) days", _found(r"retention.time=(\d+)d", compose)),
        (told, r"days or (\d+) MB", _found(r"retention.size=(\d+)MB", compose)),
        (told, r"default limit of ([\d,]+) entries", settings.stream_max_entries),
        (told, r"Paths become one of (\d+) names", len(metrics.ENDPOINTS)),
        (readme, r"stored content after (\d+) days", settings.content_retention_days),
        (readme, r"uv \*\*0\.13\.(\d+)\*\*", _found(r'"==0\.13\.(\d+)"', "pyproject.toml")),
        *(
            (readme, rf"127\.0\.0\.1:({port})\b", _found(rf"{name}_PORT:-(\d+)", compose))
            for name, port in (
                ("GRAFANA", r"3\d{3}"),
                ("PROMETHEUS", r"9\d{3}"),
                ("JAEGER", r"1\d{4}"),
                ("API", r"80\d\d"),
                ("SAMPLE", r"81\d\d"),
            )
        ),
    ]
    for path, pattern, value in expected:
        match = re.search(pattern, _read(path))
        if match is None:
            yield f"{path}: no text like {pattern!r}"
        elif int(match[1].replace(",", "")) != value:
            yield f"{path}: says {match[1]}, the code says {value}"
    if queries.MAX_CONTENT_BYTES != 1024 * 1024 or "over 1 MiB" not in _read(api):
        yield f"{api}: the content limit is not 1 MiB in both places"


def _found(pattern: str, path: str) -> int:
    """A number that a configuration file states."""
    match = re.search(pattern, _read(path))
    return -1 if match is None else int(match[1])


def _registry(kind: Callable[[], object]) -> CollectorRegistry:
    registry = getattr(kind(), "registry", None)
    assert isinstance(registry, CollectorRegistry)  # noqa: S101 - a mistake in this script
    return registry


def _series(kind: Callable[[], object]) -> int:
    """All fixed series exist from the start, so they can be counted without a workload."""
    if kind is metrics.ApiMetrics:
        return _largest("API_MAX")
    return _largest("WORKER_MAX")


def _largest(name: str) -> int:
    """The maximum that tests/unit/test_metrics.py proves, from its table."""
    text = _read("tests/unit/test_metrics.py")
    table = text[text.index(f"{name} = {{") :]
    total = 0
    for value in re.findall(r'": ([\d* ]+),', table[: table.index("}")]):
        product = 1
        for part in value.split("*"):
            product *= int(part)
        total += product
    return total


def metric_names() -> Iterator[str]:
    """metrics.md describes every metric that exists, and no other."""
    known = {
        name
        for kind in (metrics.ApiMetrics, metrics.WorkerMetrics)
        for family in _registry(kind).collect()
        for name in [family.name + ("_total" if family.type == "counter" else "")]
    }
    rows = _rows(_read("docs/phase-4/metrics.md"))
    told = {row[0].strip("`") for row in rows if row[0].startswith("`driftwatch_")}
    for name in sorted(known ^ told):
        yield f"metrics.md: {name} is {'not described' if name in known else 'not a metric'}"
    planned = set(re.findall(r"`(driftwatch_\w+)`", _read("docs/phase-4/PLAN.md")))
    for name in sorted(planned - known):
        yield f"PLAN.md: {name} is not a metric"


def alerts() -> Iterator[str]:
    rules = set(re.findall(r"- alert: (\w+)", _read("infra/prometheus-rules.yaml")))
    plan = _read("docs/phase-4/PLAN.md")
    section = plan[plan.index("### 3.3") : plan.index("### 3.4")]
    named = {name for row in _rows(section) for name in re.findall(r"`(\w+)`", row[0])}
    for name in sorted(rules ^ named):
        yield f"PLAN 3.3: alert {name} is {'not listed' if name in rules else 'not a rule'}"
    if len(rules) != 10 or "Ten rules" not in _read("docs/phase-4/metrics.md"):
        yield f"metrics.md: there are {len(rules)} alert rules"


def settings_table() -> Iterator[str]:
    fields = Settings.model_fields
    text = _read("docs/phase-4/PLAN.md")
    section = text[text.index("### 3.2") : text.index("### 3.3")]
    seen = 0
    for name, default, *_ in _rows(section):
        if not name.startswith("`DRIFTWATCH_"):
            continue
        seen += 1
        field = fields.get(name.strip("`").removeprefix("DRIFTWATCH_").lower())
        if field is None or str(field.default) != default.strip("`"):
            yield f"PLAN 3.2: {name} or its default {default} is not in the settings"
        if name.strip("`") not in _read(".env.example"):
            yield f".env.example does not name {name}"
    if seen != 3:
        yield f"PLAN 3.2: {seen} settings were understood"


def pins() -> Iterator[str]:
    """The images of the plan are the ones that Compose starts."""
    compose = _read("docker-compose.yml")
    for row in _rows(_read("docs/phase-4/PLAN.md")):
        if row[0] in ("`prom/prometheus`", "`grafana/grafana`"):
            digest = row[2].strip("`")
            if not re.search(re.escape(row[0].strip("`")) + r"\S*@" + digest, compose):
                yield f"PLAN section 5: {row[0]} has another digest in docker-compose.yml"
    if f"`{pricing.CURRENT_CATALOG}`" not in _read("docs/phase-4/PLAN.md"):
        yield "PLAN D7 names another pricing catalog than the code"


def commands() -> Iterator[str]:
    """Every ``poe`` task that a document names exists."""
    tasks = set(tomllib.loads(_read("pyproject.toml"))["tool"]["poe"]["tasks"])
    paths = [
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        *PHASE4.glob("*.md"),
        *PHASE5.glob("*.md"),
        *PHASE6.glob("*.md"),
        *PHASE6A.glob("*.md"),
        *PHASE7.glob("*.md"),
        ROOT / "docs" / "benchmark-methodology.md",
    ]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for task in re.findall(r"(?:`|run |--locked )poe ([a-z][a-z-]+)", text):
            if task not in tasks:
                yield f"{path.name}: there is no task {task}"


def links() -> Iterator[str]:
    paths = [
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        *PHASE4.glob("*.md"),
        *PHASE5.glob("*.md"),
        *PHASE6.glob("*.md"),
        *PHASE6A.glob("*.md"),
        *PHASE7.glob("*.md"),
        ROOT / "docs" / "benchmark-methodology.md",
    ]
    paths += (ROOT / "docs" / "evidence" / "phase-4").glob("*.md")
    paths += (ROOT / "docs" / "evidence" / "phase-5").glob("*.md")
    paths += (ROOT / "docs" / "evidence" / "phase-6").glob("*.md")
    paths += (ROOT / "docs" / "evidence" / "phase-6a").glob("*.md")
    paths += (ROOT / "docs" / "evidence" / "phase-7").glob("*.md")
    paths += (ROOT / statements.RECORD).glob("*.md")
    for path in paths:
        for target in _LINK.findall(path.read_text(encoding="utf-8")):
            if not (path.parent / target).exists():
                yield f"{path.name}: broken link {target}"


def stale_reviews() -> Iterator[str]:
    """The owner approved the reference answers on 2026-12-26 (condition C3)."""
    folder = "apps/sample-rag/src/driftwatch_sample_rag/data/questions.json"
    if "pending" in json.loads(_read(folder))["note"].lower():
        yield "questions.json still calls the review pending"
    if "review is pending" in _read("docs/phase-3/sample-rag.md"):
        yield "sample-rag.md still calls the review pending"


def _alert_numbers(rule: str) -> set[float]:
    """The numbers of one rule as the plan writes them: percent, minutes, entries."""
    found = {float(n) for n in re.findall(r"(?:\[|for: )(\d+)m", rule)}
    for text in re.findall(r"[<>]=? ([\d.]+)", rule):
        number = float(text)
        if "age_seconds" in rule:
            number /= 60
        found.add(round(number * 100, 6) if 0 < number < 1 else number)
    return found - {0.0}


def alert_thresholds() -> Iterator[str]:
    """The numbers in the plan's table of alerts are those of the rules."""
    text = _read("infra/prometheus-rules.yaml")
    rules = {part.split("\n", 1)[0]: part for part in text.split("- alert: ")[1:]}
    plan = _read("docs/phase-4/PLAN.md")
    for row in _rows(plan[plan.index("### 3.3") : plan.index("### 3.4")]):
        for name in re.findall(r"`(\w+)`", row[0]):
            told = {float(n.replace(",", "")) for n in re.findall(r"\b(\d[\d,]*)\b", row[1])}
            if name in rules and told != _alert_numbers(rules[name].split("labels:")[0]):
                yield f"PLAN 3.3: {name} has other numbers than the rule"


def measured() -> Iterator[str]:
    """The tables of the P4-11 results and of the baseline report, from the record of the runs."""
    record = json.loads(_read("docs/evidence/phase-4/p4-11/sequence.json"))
    text = _read("docs/evidence/phase-4/results.md")
    rows = {row[0]: row for row in _rows(text) if row[0].isdigit() and len(row) == 9}
    if len(rows) != len(record["runs"]):
        yield "results.md: the table does not have one row for each run"
    for run in record["runs"]:
        row = rows.get(str(run["run"]))
        numbers = (
            f"{run['vm']['available_min_mib']:,.0f}",
            f"{run['host_available_min_mb']:,.0f}",
            f"{run['events_per_s']:,.0f}",
            f"{run['batch_p95_ms']:.1f}",
            f"{run['drain_s']:.1f}",
        )
        if row is not None and tuple(row[4:]) != numbers:
            yield f"results.md: run {run['run']} says {row[4:]}, the record {list(numbers)}"
    ratios = record["verdict"]["ratios_to_a"]
    baseline = _read("docs/BASELINE_REPORT.md")
    baseline = baseline[baseline.index("### 8.5") :]
    for row in _rows(baseline):
        runs = [r for r in record["runs"][1:] if r["valid"] and r["condition"] == row[0][:1]]
        if len(row) != 6 or not runs:
            continue
        name = row[0][:1]
        rate = f"{statistics.median(r['events_per_s'] for r in runs):,.0f}"
        slow = f"{statistics.median(r['batch_p95_ms'] for r in runs):.1f} ms"
        if name in ratios:
            rate += f" ({ratios[name]['throughput']:.3f} of A)"
            slow += f" ({ratios[name]['latency_p95']:.3f})"
        numbers = (
            str(len(runs)),
            f"{min(r['vm']['available_min_mib'] for r in runs):,.0f} MiB",
            f"{min(r['host_available_min_mb'] for r in runs):,.0f} MB",
            rate,
            slow,
        )
        if tuple(row[1:]) != numbers:
            yield f"BASELINE_REPORT 8.5: {name} says {row[1:]}, the record {list(numbers)}"


def facts() -> Iterator[str]:
    """The figures, gates, CI runs and status of Phase 5 in every document (audit F2)."""
    yield from phase5_facts.mistakes(_read)


def facts_of_phase_6() -> Iterator[str]:
    """The figures and gate states of Phase 6 and what its documents say of the judge."""
    yield from phase6_facts.mistakes(_read)


def facts_of_phase_6a() -> Iterator[str]:
    """The generated tables, figures and records of Phase 6A."""
    yield from phase6a_facts.mistakes(_read)


def facts_of_phase_7() -> Iterator[str]:
    """The generated tables, stored exports, figures and records of Phase 7."""
    yield from phase7_facts.mistakes(_read)


def statements_of_all_phases() -> Iterator[str]:
    """Gates, forbidden phrases, headline figures, kinds and references of Phases 6 and later."""
    yield from statements.mistakes(_read)


CHECKS: Final = (
    facts,
    facts_of_phase_6,
    facts_of_phase_6a,
    facts_of_phase_7,
    statements_of_all_phases,
    alert_thresholds,
    measured,
    matrix,
    tests_have_rows,
    register,
    figures,
    metric_names,
    alerts,
    settings_table,
    pins,
    commands,
    links,
    stale_reviews,
)


def mistakes() -> list[str]:
    return [mistake for check in CHECKS for mistake in check()]


def main() -> int:
    found = mistakes()
    for mistake in found:
        print(mistake)
    print(f"{len(CHECKS)} checks, {len(found)} mistakes")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
