"""The Phase 2 plan copies the gate table word for word; this keeps the copy honest."""

from pathlib import Path

DOCS = Path(__file__).parents[2] / "docs"


def _phase_2_rows(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("| P2-")]


def test_the_plan_gate_block_is_identical_to_the_gate_file() -> None:
    gates = _phase_2_rows((DOCS / "PHASE_GATES.md").read_text(encoding="utf-8"))
    plan_text = (DOCS / "phase-2" / "PLAN.md").read_text(encoding="utf-8")
    copied = _phase_2_rows(plan_text.split("## 9. Gate text", 1)[1].split("\n## ", 1)[0])
    assert len(gates) == 17
    assert copied == gates
