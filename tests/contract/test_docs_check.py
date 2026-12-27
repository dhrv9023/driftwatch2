"""The comparison of documents and code (scripts/check_docs.py), and that it can fail."""

from pathlib import Path

import check_docs
import pytest


def test_the_documents_agree_with_the_code() -> None:
    assert check_docs.mistakes() == []


@pytest.mark.parametrize(
    ("path", "old", "new", "expected"),
    [
        ("docs/phase-4/query-api.md", "window is 31 days", "window is 30 days", "says 30"),
        ("docs/phase-4/metrics.md", "At most 167 from", "At most 168 from", "says 168"),
        ("docs/phase-4/metrics.md", "`driftwatch_events_total`", "`driftwatch_x`", "driftwatch_x"),
        ("docs/phase-4/RTM.md", "`test_percentiles_come", "`test_nothing_comes", "no test is"),
        ("docs/phase-4/RTM.md", "`test_the_trace_link`", "", "test_the_trace_link belongs to"),
        ("docs/phase-4/PLAN.md", "| `DeadLetters` |", "| `LostLetters` |", "LostLetters"),
        ("docs/phase-4/PLAN.md", "| B17 |", "| B18 |", "B1 to B17"),
        ("docs/phase-4/PLAN.md", "| 3000 | 100 to", "| 3001 | 100 to", "QUERY_TIMEOUT_MS"),
        ("docs/phase-4/PLAN.md", "sha256:51c6", "sha256:51c7", "another digest"),
        # The places in which the closing audit of Phase 4 altered a number unnoticed (F13).
        ("docs/phase-4/metrics.md", "keeps 7 days", "keeps 8 days", "says 8"),
        ("docs/phase-4/metrics.md", "600 s for the delay", "60 s for the delay", "says 60"),
        ("docs/evidence/phase-4/results.md", "3,574", "3,754", "results.md: run 5"),
        ("docs/BASELINE_REPORT.md", "2,596 MiB", "2,569 MiB", "8.5: O"),
        ("docs/BASELINE_REPORT.md", "(0.918 of A)", "(0.981 of A)", "8.5: M"),
        ("docs/phase-4/PLAN.md", "more than 80,000 entries", "more than 90,000 entries", "Near"),
        ("infra/prometheus-rules.yaml", "> 0.05", "> 0.5", "ApiErrorSpike has other"),
        ("README.md", "content after 30 days", "content after 90 days", "says 90"),
        ("README.md", "127.0.0.1:3000", "127.0.0.1:3001", "says 3001"),
        ("docs/phase-5/PLAN.md", "| E24 |", "| E25 |", "E1 to E24"),
    ],
)
def test_a_wrong_document_is_noticed(
    path: str, old: str, new: str, expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    read = check_docs._read
    assert old in read(path)

    def changed(name: str) -> str:
        return read(name).replace(old, new) if name == path else read(name)

    monkeypatch.setattr(check_docs, "_read", changed)
    assert any(expected in mistake for mistake in check_docs.mistakes())


def test_a_broken_link_and_an_unknown_task_are_noticed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "page.md").write_text("[x](gone.md) `poe no-such-task`", encoding="utf-8")
    monkeypatch.setattr(check_docs, "PHASE4", tmp_path)
    found = check_docs.mistakes()
    assert "page.md: broken link gone.md" in found
    assert "page.md: there is no task no-such-task" in found


@pytest.mark.parametrize("status", ["deferred", "deferred: later", "deferred: Phase", "done"])
def test_a_row_that_was_not_built_says_what_it_is(
    monkeypatch: pytest.MonkeyPatch, status: str
) -> None:
    text = check_docs._read("docs/phase-5/RTM.md")
    assert not [found for found in check_docs.matrix() if "unknown status" in found]
    changed = text.replace("| deferred: Phase 10A |", f"| {status} |")
    assert changed != text
    monkeypatch.setattr(check_docs, "_read", lambda path: changed if "phase-5" in path else "")
    assert f"RTM T18: unknown status {status!r}" in list(check_docs.matrix())
