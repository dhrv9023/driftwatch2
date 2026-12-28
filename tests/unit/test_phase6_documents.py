"""The document of the release gate against the code (AR-8, AR-13)."""

import re
from pathlib import Path

from driftwatch_cli.main import Exit
from driftwatch_evaluations.release import policy
from driftwatch_evaluations.release.decision import EXIT_CODES

ROOT = Path(__file__).parents[2]
TEXT = (ROOT / "docs" / "phase-6" / "release-gate.md").read_text(encoding="utf-8")


def _limits(field: str) -> dict[str, float]:
    found = policy.PolicyContent.model_json_schema()["properties"][field]
    return {name: found[name] for name in ("minimum", "maximum")}


def test_the_exit_codes_of_the_gate_are_the_documented_ones() -> None:
    documented = {
        name: int(code) for code, name in re.findall(r"^\| (\d+) \| `(\w+)` \|", TEXT, re.M)
    }
    assert documented == EXIT_CODES
    assert {code for code in EXIT_CODES.values() if code} == {int(c) for c in Exit if c >= 10}
    assert "| 1 to 4 | none |" in TEXT


def test_the_ranges_of_the_policy_are_the_documented_ones() -> None:
    rows = {
        name: re.findall(r"[\d.,]*\d", row.split("|")[2])
        for row in TEXT.splitlines()
        if row.startswith("| `")
        for name in re.findall(r"`(\w+)`", row.split("|")[1])
    }
    for field in ("min_repeats", "min_cases", "max_failure_rate"):
        shown = [float(number.replace(",", "")) for number in rows[field]]
        assert shown == list(_limits(field).values()), field
    shown = [float(number.replace(",", "")) for number in rows["interval_level"]]
    assert shown == [*_limits("interval_level").values(), *_limits("resamples").values()]
    top = {"quality", "cost", "latency", "missing_cost"}
    named = set(re.findall(r"`(\w+)(?:\[\])?`", TEXT[TEXT.index("## The policy") :]))
    described = set(policy.PolicyContent.model_fields) - {"format", "policy_id", "version"}
    assert described <= named | top


def test_the_example_pipeline_is_not_enabled() -> None:
    assert (ROOT / "examples" / "release-gate.yml").is_file()
    workflows = list((ROOT / ".github" / "workflows").glob("*.y*ml"))
    assert workflows
    for path in workflows:
        text = path.read_text(encoding="utf-8")
        assert "self-hosted" not in text
        assert "DRIFTWATCH_MODEL_PROVIDER: ollama" not in text
