"""The live part without a model: timetable, rules, and the faults around the application."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import benchmark_freeze
import benchmark_gate_fixture
import pytest
from benchmark_support import at, made, run, scenario
from driftwatch_benchmark import live, records, registries
from driftwatch_benchmark.schema import Scenario, Split, load_scenario, load_set
from driftwatch_cli import benchmark
from driftwatch_cli.benchmark_engine import Task
from driftwatch_cli.benchmark_faults import FaultyProvider, FaultyStore, Switch
from driftwatch_core.settings import Settings
from driftwatch_detection.config import load_current
from driftwatch_evaluations.files import file_hash
from driftwatch_providers import ChatResult, EmbeddingResult, ModelIdentity, Usage
from driftwatch_sample_rag.store import Passage

ROOT = Path(__file__).parents[2]
NOW = datetime(2027, 1, 1, 10, 1, tzinfo=UTC)
MINUTE = timedelta(minutes=1)


def _scenarios() -> tuple[Scenario, ...]:
    return load_set(ROOT / "benchmarks" / "live-1.json")[1]


# ----- the timetable


def test_live_course_is_the_pre_registered_one() -> None:
    found = live.course(_scenarios(), "held_out", NOW)
    assert (found.baseline_start.minute, found.baseline_end - found.baseline_start) == (
        10,
        20 * MINUTE,
    )
    names = [(b.scenario.scenario_id, b.level) for b in found.blocks]
    assert names == [
        ("live-no-fault", None),
        ("live-latency-increase", 700.0),
        ("live-token-increase", 2.0),
        ("live-retrieval-degradation", 1.0),
        ("live-prompt-regression", "degraded"),
        ("live-prompt-regression", "degraded-2"),
    ]
    assert found.blocks[0].start == found.baseline_end
    for one, after in zip(found.blocks, found.blocks[1:], strict=False):
        assert one.end == after.start
    for block in found.blocks:
        assert block.end - block.start == 30 * MINUTE
        assert block.start.timestamp() % 600 == 0  # Every detector begins a window here.
        if block.fault_start is None:
            assert not block.faulty(block.end - MINUTE)
            continue
        after_clean = block.fault_start - block.start - 10 * MINUTE
        assert MINUTE <= after_clean <= 4 * MINUTE and after_clean.microseconds == 0
        assert not block.faulty(block.fault_start - timedelta(microseconds=1))
        assert block.faulty(block.fault_start) and not block.faulty(block.end)


def test_live_calibration_has_ten_healthy_and_ten_faulty_minutes() -> None:
    found = live.course(_scenarios(), "calibration", NOW)
    assert found.baseline_end - found.baseline_start == 10 * MINUTE
    assert len(found.blocks) == 5 and all(b.scenario.fault is not None for b in found.blocks)
    assert all(b.fault_start == b.start + 10 * MINUTE for b in found.blocks)
    assert all(b.end == b.start + 20 * MINUTE for b in found.blocks)
    other = live.course(_scenarios(), "held_out", NOW)
    assert not {b.seed for b in found.blocks} & {b.seed for b in other.blocks}


@pytest.mark.parametrize("split", ["calibration", "held_out"])
def test_every_live_fault_leaves_a_whole_faulty_window(split: Split) -> None:
    for block in live.course(_scenarios(), split, NOW).blocks:
        for config in load_current():
            if block.fault_start is None or config.detector_id not in block.scenario.detectors:
                continue
            last = block.end - config.length
            assert last >= block.fault_start and last.timestamp() % config.window.length_s == 0


def test_baseline_waits_for_two_minutes_of_warm_up() -> None:
    base = datetime(2027, 1, 1, 10, 8, tzinfo=UTC)
    second = timedelta(seconds=1)
    starts = [
        live.course(_scenarios(), "calibration", base + n * second).baseline_start.minute
        for n in (-1, 0, 1)
    ]
    assert starts == [10, 10, 20]


# ----- the rules, on both sides of each limit


READY: dict[str, Any] = {
    "memory_mb": 4096.0, "disk_gb": 10.0, "load": 0.15, "on_mains": True, "containers": 0,
    "models": 0,
}  # fmt: skip


@pytest.mark.parametrize(
    ("name", "below"),
    [("memory_mb", 4095.0), ("disk_gb", 9.9), ("load", 0.151), ("on_mains", False),
     ("containers", 1), ("models", 1)],
)  # fmt: skip
def test_live_part_starts_only_when_the_rule_is_met(name: str, below: Any) -> None:
    assert live.not_ready(**READY) == []
    assert len(live.not_ready(**READY | {name: below})) == 1


FINE: dict[str, Any] = {
    "longest_gap_s": 120.0, "on_mains": True, "foreign_model": False, "same_digests": True,
    "services_up": True,
}  # fmt: skip


@pytest.mark.parametrize(
    ("change", "reason"),
    [({"longest_gap_s": 120.1}, "computer_slept"), ({"on_mains": False}, "mains_lost"),
     ({"foreign_model": True}, "foreign_model"), ({"same_digests": False}, "model_changed"),
     ({"services_up": False}, "service_failed")],
)  # fmt: skip
def test_live_session_is_invalid_only_for_a_listed_reason(
    change: dict[str, Any], reason: str
) -> None:
    assert live.reasons(**FINE) == []
    assert live.reasons(**FINE | change) == [reason]


# ----- the faults


class Model:
    name, chat_model, embedding_model = "stub", "chat", "embedding"

    def __init__(self, usage: Usage) -> None:
        self.usage = usage

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        return ChatResult("{}", self.usage, "stop")

    def embed(self, texts: Sequence[str], purpose: str) -> EmbeddingResult:
        return EmbeddingResult(((1.0,),), Usage(7, None))

    def identity(self, model: str) -> ModelIdentity:
        return ModelIdentity("stub", model, "0" * 64)

    def runtime(self) -> str | None:
        return "1"

    def close(self) -> None:
        self.closed = True


def test_faulty_provider_does_nothing_until_it_is_switched_on() -> None:
    switch, slept = Switch(), list[float]()
    inner = Model(Usage(100, 9))
    wrapped = FaultyProvider(inner, switch, slept.append)
    assert wrapped.chat("", "", {}) == inner.chat("", "", {}) and slept == []
    switch.delay_ms = 700.0
    assert wrapped.chat("", "", {}).usage == Usage(100, 9) and slept == [0.7]
    switch.off()
    switch.token_factor = 2.0
    changed = wrapped.chat("", "", {})
    assert (changed.usage, changed.text, slept) == (Usage(200, 18), "{}", [0.7])
    # The identity, the vectors and their token count stay: only the chat call is faulty.
    assert wrapped.embed(["x"], "query").usage == Usage(7, None)
    assert wrapped.identity("chat") == inner.identity("chat")
    assert (wrapped.name, wrapped.chat_model, wrapped.embedding_model, wrapped.runtime()) == (
        "stub", "chat", "embedding", "1",
    )  # fmt: skip
    wrapped.close()
    assert inner.closed


def test_unknown_token_count_stays_unknown() -> None:
    wrapped = FaultyProvider(Model(Usage(None, 3)), Switch(token_factor=2.0))
    assert wrapped.chat("", "", {}).usage == Usage(None, 6)


class Shelf:
    def __init__(self) -> None:
        self.saved: list[Any] = []

    def has_index(self, version: str) -> bool:
        return version == "v"

    def save_index(self, *given: Any) -> None:
        self.saved.append(given)

    def search(
        self, version: str, vector: Sequence[float], top_k: int, min_similarity: float
    ) -> tuple[Passage, ...]:
        return (Passage(f"doc#{vector[0]:g}", "doc", "text", 1.0),)


def test_faulty_store_gives_the_passages_of_the_other_question() -> None:
    switch, inner = Switch(), Shelf()
    store = FaultyStore(inner, switch)
    assert store.search("v", (1.0,), 4, 0.0)[0].source_id == "doc#1"
    switch.other_vector = (2.0,)
    assert store.search("v", (1.0,), 4, 0.0)[0].source_id == "doc#2"
    switch.off()
    assert store.search("v", (1.0,), 4, 0.0)[0].source_id == "doc#1"
    store.save_index("config", [], [])  # type: ignore[arg-type]
    assert inner.saved == [("config", [], [])] and store.has_index("v")


# ----- the freeze


def test_freeze_is_written_once_and_never_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "benchmarks"
    (folder / "scenarios").mkdir(parents=True)
    (tmp_path / benchmark.PRE_REGISTRATION).parent.mkdir(parents=True)
    names = ["splits.json", "fixture-1.json", "synthetic-1.json"]
    names += [f"scenarios/{p.name}" for p in (ROOT / "benchmarks/scenarios").glob("*.json")]
    for place in (benchmark.PRE_REGISTRATION, *(Path("benchmarks") / name for name in names)):
        (tmp_path / place).write_bytes((ROOT / place).read_bytes())
    monkeypatch.setattr(benchmark_freeze, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["benchmark_freeze.py"])
    assert benchmark_freeze.main() == 0
    first = (folder / "freeze.json").read_bytes()
    kept = json.loads(first)
    assert len(kept["scenarios"]) == 10
    assert kept["pre_registration_sha256"] == file_hash(ROOT / benchmark.PRE_REGISTRATION)
    assert benchmark_freeze.main() == 22
    assert (folder / "freeze.json").read_bytes() == first
    assert "never replaced" in capsys.readouterr().err


# ----- a workload of Phase 8 in the same harness (gate P7-11)


def test_workload_of_phase_8_needs_one_entry_and_no_change_of_the_harness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = json.loads((ROOT / "benchmarks/examples/p8-harmful-shift.json").read_text("utf-8"))
    known = {
        "DETECTORS": ("feature-drift", "concept-drift"),
        "WORKLOADS": ("public-dataset",),
        "GRANULARITIES": ("feature",),
        "EVIDENCE": ("feature_windows",),
    }
    for registry, names in known.items():
        for name in names:
            entry = registries.Entry(getattr(registries, registry)[name].meaning)
            monkeypatch.setitem(getattr(registries, registry), name, entry)
    monkeypatch.setitem(
        registries.FAULTS, "feature_shift", (registries.Entry("a feature moves"), "sd")
    )
    chosen = Scenario.model_validate(value | {"runnable": True})

    def dataset(_: Path, __: Sequence[str], ___: Settings, task: Task) -> records.RunRecord:
        return run(
            value | {"runnable": True}, "ooddd", [(20, 26)], (20, 35), detector="feature-drift",
            level=task.level, repeat=task.repeat, expected=task.expected, seed=task.seed,
        )  # fmt: skip

    monkeypatch.setitem(benchmark.WORKLOADS, "public-dataset", dataset)
    planned = [
        Task(chosen, "calibration", level, expected, repeat, "0" * 64, controls=False)
        for level, expected, repeat in records.planned(chosen, "calibration")
    ]
    made_runs = [benchmark._in_worker(ROOT, [], Settings(), task) for task in planned]
    assert [(r.level, r.expected) for r in made_runs] == [(0.5, False), (1.0, True)]
    assert made_runs[0].series["feature-drift"].states[-1] == "detected"
    assert made_runs[0].alerts[0].created_at == at(26)


def test_every_runnable_workload_has_somebody_who_runs_it() -> None:
    runnable = {name for name, entry in registries.WORKLOADS.items() if entry.runnable}
    assert set(benchmark.WORKLOADS) == runnable - {"sample-application"}  # benchmark_live.py


# ----- more edges


def test_one_and_the_most_repeats_can_be_planned() -> None:
    chosen = made(scenario(repeats={"calibration": 1, "held_out": 100}))
    assert [len(records.planned(chosen, s)) for s in ("calibration", "held_out")] == [2, 200]
    seeds = {
        records.run_seed("x", s, chosen, level, n)
        for s in ("calibration", "held_out")
        for level, _, n in records.planned(chosen, s)
    }
    assert len(seeds) == 202


def test_live_scenarios_name_the_prompts_that_are_released() -> None:
    chosen = load_scenario(ROOT / "benchmarks/scenarios/live-prompt-regression-1.json")
    for name, source in chosen.injection.changed.items():
        assert source.file == f"release/prompts/{name}.json"
        assert file_hash(ROOT / source.file) == source.sha256


# ----- what the metrics of the release gate can see (O1, AR-23)


def test_worse_retrieval_moves_a_metric_of_the_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "fixture.json"
    assert benchmark_gate_fixture.main(["--output", str(target)]) == 0
    found = json.loads(target.read_text("utf-8"))
    rows = {(r["change"], r["share_of_questions"]): r["metrics"] for r in found["rows"]}
    before = rows["unchanged", 1.0]
    assert rows["best passage only", 1.0] == before  # Fewer passages alone change nothing.
    ignored = rows["wrong passages, answer as before", 0.25]
    assert ignored["groundedness_lexical"]["over_tolerance"]
    assert not ignored["answer_relevance"]["over_tolerance"]
    followed = rows["wrong passages, answer follows them", 0.25]
    assert not followed["groundedness_lexical"]["over_tolerance"]  # It cannot see this one.
    assert followed["answer_relevance"]["over_tolerance"]
    nothing = rows["no passages", 1.0]
    assert nothing["groundedness_lexical"]["questions_counted"] == 0
    assert not nothing["groundedness_lexical"]["enough_questions"]
    text = target.read_text("utf-8")
    assert "Prometheus" not in text and "passage id" not in text
    capsys.readouterr()
    assert benchmark_gate_fixture.main(["--output", str(target)]) == 20  # Never over a file.
    assert "refused" in capsys.readouterr().err
