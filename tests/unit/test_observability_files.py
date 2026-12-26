"""Dashboards and alert rules against the code (gates P4-1, P4-2, P4-5, P4-6).

The rules themselves are run by ``promtool`` in ``tests/integration/test_observability_stack.py``.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from driftwatch_ingest.metrics import ApiMetrics, WorkerMetrics

INFRA = Path(__file__).parents[2] / "infra"
DASHBOARDS = sorted((INFRA / "grafana" / "dashboards").glob("*.json"))
RULES = (INFRA / "prometheus-rules.yaml").read_text(encoding="utf-8")
RULE_TESTS = (INFRA / "prometheus-rules.test.yaml").read_text(encoding="utf-8")
# Labels that Prometheus itself sets.
SCRAPE_LABELS = {"job", "instance"}


def _known() -> dict[str, dict[str, set[str]]]:
    """Every sample name of the code with its label names and values, all label sets in use."""
    known: dict[str, dict[str, set[str]]] = {"up": {"job": {"api", "worker"}}}
    api, worker = ApiMetrics(), WorkerMetrics()
    for dependency in ("redis", "postgres"):
        api.dependency_up.labels(dependency=dependency).set(1)
    for outcome in ("queued", "rejected"):
        api.events.labels(outcome=outcome)
    for endpoint in ("/v1/events",):
        api.duration.labels(endpoint=endpoint)
    for registry in (api.registry, worker.registry):
        for family in registry.collect():
            for sample in family.samples:
                labels = known.setdefault(sample.name, {})
                for name, value in sample.labels.items():
                    labels.setdefault(name, set()).add(value)
    return known


KNOWN = _known()


def _targets(dashboard: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    return [(p, target["expr"]) for p in dashboard["panels"] for target in p["targets"]]


ALL = [
    pytest.param(panel, expr, id=f"{path.stem}: {panel['title']}")
    for path in DASHBOARDS
    for panel, expr in _targets(json.loads(path.read_text(encoding="utf-8")))
]


def _check_names(expr: str) -> None:
    names = re.findall(r"\b(driftwatch_\w+|up)\b(?:\{([^}]*)\})?", expr)
    assert names, expr
    for name, selector in names:
        assert name in KNOWN, name
        for label, operator, value in re.findall(r'(\w+)(=~|=)"([^"]*)"', selector):
            assert label in KNOWN[name], (name, label)
            if operator == "=" and label != "endpoint":
                assert value in KNOWN[name][label], (name, label, value)
    for grouped in re.findall(r"\bby \(([^)]*)\)", expr):
        for label in grouped.split(","):
            assert any(label.strip() in KNOWN[name] for name, _ in names), (expr, label)


def test_there_is_a_dashboard_for_each_area() -> None:
    assert [path.stem for path in DASHBOARDS] == [
        "driftwatch-api",
        "driftwatch-database",
        "driftwatch-queue",
        "driftwatch-workload",
    ]


@pytest.mark.parametrize(("panel", "expr"), ALL)
def test_a_panel_asks_for_figures_that_exist(panel: dict[str, Any], expr: str) -> None:
    _check_names(expr)
    assert panel["description"], "every panel says what it shows"
    assert panel["datasource"]["uid"] == "prometheus"


@pytest.mark.parametrize(("panel", "expr"), ALL)
def test_percentiles_come_from_histograms(panel: dict[str, Any], expr: str) -> None:
    """P4-2: no average, and no percentile of anything but buckets."""
    legends = {t["expr"]: t["legendFormat"] for t in panel["targets"]}
    quantile = re.fullmatch(
        r"histogram_quantile\((0\.\d+), sum by \(le\) \(rate\(\w+_bucket(\{.*\})?\[5m\]\)\)\)", expr
    )
    if re.search(r"\bP\d\d\b", legends[expr] + panel["title"]) or "_bucket" in expr:
        assert quantile is not None, expr
        assert legends[expr] == {"0.5": "P50", "0.95": "P95", "0.99": "P99"}[quantile[1]]
    assert "avg" not in expr and "quantile_over_time" not in expr


@pytest.mark.parametrize("path", DASHBOARDS, ids=lambda path: path.stem)
def test_a_dashboard_is_read_only_and_draws_gaps(path: Path) -> None:
    dashboard = json.loads(path.read_text(encoding="utf-8"))
    assert dashboard["editable"] is False
    assert dashboard["uid"] == path.stem
    for panel in dashboard["panels"]:
        if panel["type"] == "timeseries":  # A gap means "not known". A line would hide it.
            assert panel["fieldConfig"]["defaults"]["custom"]["spanNulls"] is False


def _alerts() -> dict[str, str]:
    blocks = re.split(r"\n\s+- alert: ", RULES)[1:]
    return {
        block.split("\n", 1)[0]: re.sub(
            r"\s+", " ", re.findall(r"expr:(?: >-)?(.*?)\n\s+(?:for|labels):", block, re.S)[0]
        )
        for block in blocks
    }


def test_every_alert_uses_figures_that_exist_and_has_a_test() -> None:
    alerts = _alerts()
    assert list(alerts) == [
        "ApiDown",
        "WorkerDown",
        "DependencyDown",
        "QueueGrowing",
        "QueueNearLimit",
        "QueueStalled",
        "WorkerFailuresRepeated",
        "DeadLetters",
        "ApiErrorSpike",
        "WorkloadErrorSpike",
    ]
    for name, expr in alerts.items():
        _check_names(expr)
        assert f"alertname: {name}\n        exp_alerts: []" in RULE_TESTS, name
        assert f"alertname: {name}\n        exp_alerts:\n          - exp_labels" in RULE_TESTS, name
    assert set(re.findall(r"by \((\w+)\)", RULES)) <= SCRAPE_LABELS
