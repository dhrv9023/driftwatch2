"""The check of committed decisions (ADR-0022 D21)."""

import json
from pathlib import Path

import check_decisions
import pytest
from driftwatch_evaluations.release.decision import JudgeRecord
from driftwatch_evaluations.release.report import json_text, markdown_text
from release_support import decide, policy, saved_run


@pytest.fixture
def evidence(tmp_path: Path) -> Path:
    folder = tmp_path / "live" / "one"
    folder.mkdir(parents=True)
    run = saved_run()
    artifact = decide(run, policy(), JudgeRecord("ADVISORY", "ai", {"a": 1})).artifact
    (folder / "saved-run.json").write_text(json.dumps(run), encoding="utf-8")
    (folder / "decision.json").write_text(json_text(artifact), encoding="utf-8")
    (folder / "decision.md").write_text(markdown_text(artifact), encoding="utf-8")
    return tmp_path


def test_untouched_decisions_are_good(evidence: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert check_decisions.main([], evidence) == 0
    assert "1 committed decisions" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        ("decision.json", '"outcome": "pass"', '"outcome": "regression"'),
        ("decision.json", '"threshold": 0.15', '"threshold": 0.25'),
        ("decision.json", '"max_regression": 0.15', '"max_regression": 0.25'),
        ("decision.json", "{", "["),
        ("decision.json", '"judge": {', '"other": {'),
        ("decision.md", "decision: pass", "decision: invalid"),
        ("saved-run.json", '"latency_ms": 100.0', '"latency_ms": 101.0'),
        ("saved-run.json", '"arms"', '"legs"'),
    ],
)
def test_a_change_by_hand_is_found(evidence: Path, name: str, old: str, new: str) -> None:
    path = evidence / "live" / "one" / name
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    assert check_decisions.main([], evidence) == 1


@pytest.mark.parametrize("name", ["saved-run.json", "decision.md"])
def test_a_missing_file_is_found(evidence: Path, name: str) -> None:
    (evidence / "live" / "one" / name).unlink()
    assert check_decisions.main([], evidence) == 1
