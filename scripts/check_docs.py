"""Compare what the documents say with what the code does: uv run --locked poe check-docs

Part of ``poe check`` and of CI (docs/phase-4/PLAN.md section 8). It covers the numbers, names and
links that the documents of Phases 4 and 5 and the two entry documents state. One line per mistake;
exit status 0 only if there is none. It reads files and code, and needs no service.
"""

import json
import re
import sys
import tomllib
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Final

from driftwatch_api import parameters
from driftwatch_core.settings import Settings
from driftwatch_ingest import metrics, pricing, queries
from prometheus_client import CollectorRegistry

ROOT: Final = Path(__file__).resolve().parents[1]
PHASE4: Final = ROOT / "docs" / "phase-4"
PHASE5: Final = ROOT / "docs" / "phase-5"
# Each matrix, with the least number of rows that a correct reading finds.
MATRICES: Final = {"docs/phase-4/RTM.md": 60, "docs/phase-5/RTM.md": 114}
STATUSES: Final = frozenset({"planned", "built", "verified", "open"})
# The rows of the register that each plan assigns: the letter of their ids and their number.
REGISTERS: Final = {"docs/phase-4/PLAN.md": ("B", 17), "docs/phase-5/PLAN.md": ("E", 24)}
NEW_TEST_FILES: Final = (  # the test files that Phases 4 and 5 added
    "contract/test_contract_1_1.py",
    "contract/test_docs_check.py",
    "integration/test_dead_letter_retention.py",
    "integration/test_observability_stack.py",
    "integration/test_privacy_matrix.py",
    "integration/test_query_stack.py",
    "unit/test_monitor.py",
    "unit/test_observability_files.py",
    "unit/test_p4_11_verdict.py",
    "unit/test_pricing.py",
    "unit/test_query_api.py",
    "unit/test_redaction_shapes.py",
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
        if row[8] not in STATUSES:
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
        ids = [row[0] for row in _rows(_read(path)) if re.fullmatch(rf"{letter}\d+", row[0])]
        if ids != [f"{letter}{n}" for n in range(1, count + 1)]:
            yield f"{path}: section 6 does not list {letter}1 to {letter}{count} once each"


def figures() -> Iterator[str]:
    """Numbers in sentences. Each pattern must be found, and its number must be the code's."""
    settings = Settings()
    api = "docs/phase-4/query-api.md"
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
    ]
    for path, pattern, value in expected:
        match = re.search(pattern, _read(path))
        if match is None:
            yield f"{path}: no text like {pattern!r}"
        elif int(match[1].replace(",", "")) != value:
            yield f"{path}: says {match[1]}, the code says {value}"
    if queries.MAX_CONTENT_BYTES != 1024 * 1024 or "over 1 MiB" not in _read(api):
        yield f"{api}: the content limit is not 1 MiB in both places"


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
    ]
    paths += (ROOT / "docs" / "evidence" / "phase-4").glob("*.md")
    paths += (ROOT / "docs" / "evidence" / "phase-5").glob("*.md")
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


CHECKS: Final = (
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
