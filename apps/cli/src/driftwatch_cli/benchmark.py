"""``driftwatch benchmark run`` and ``benchmark report`` (gates P7-6, P7-9, P7-12).

The order is fixed: scenarios and splits are checked, then the place of the output, then the
database; only then the held-out ledger gets its line, and only then the first run starts. The
result file is written once, whole, before any export is made from it.
"""

import logging
import secrets
import subprocess
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import Future, ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import suppress
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any, Final

import structlog
from driftwatch_benchmark import ledger, metrics, records, report
from driftwatch_benchmark.records import Header, Reason, Result, RunRecord
from driftwatch_benchmark.schema import Scenario, ScenarioSet, Split, load_set
from driftwatch_core.settings import Settings
from driftwatch_detection.config import load_current
from driftwatch_evaluations.files import (
    Refused,
    file_hash,
    parse_json,
    read_text,
    text_hash,
    write_text,
)
from sqlalchemy.exc import SQLAlchemyError

from driftwatch_cli import benchmark_engine as engine
from driftwatch_cli import benchmark_traffic as traffic
from driftwatch_cli.benchmark_store import Server

RESULTS: Final = "results.json"
FOLDER: Final = Path("benchmarks")
SPLITS: Final = "splits.json"
PRE_REGISTRATION: Final = Path("docs/phase-7/PREREGISTRATION.md")
MAX_JOBS: Final = 4
# What decides the content of a run, and what judges it. A change after the freeze is refused:
# scoring that was changed after a look at the held-out result would be tuning as well.
ENGINE_FILES: Final = tuple(
    Path(__file__).parent / f"benchmark_{name}.py" for name in ("engine", "store", "traffic")
) + tuple(
    Path(metrics.__file__).parent / f"{name}.py" for name in ("labels", "metrics", "intervals")
)
DRAFTS: Final = {
    "fixture": "Recorded answers to 20 of 40 questions; 10 of the 20 are AI drafts that nobody "
    "reviewed. One model, one laptop.",
    "synthetic": "Made-up requests. No question, no model.",
    "live-model": "20 of 40 questions; 10 of the 20 are AI drafts that nobody reviewed. One "
    "model, one laptop.",
}


class OutputRefused(Refused):
    """The place of the output is not acceptable. It has an exit code of its own."""


@dataclass(frozen=True, slots=True)
class Options:
    set_file: Path
    split: Split
    output: Path
    jobs: int = 1
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class Done:
    result: Result
    result_sha256: str
    analysis: dict[str, Any]

    @property
    def complete(self) -> bool:
        return not self.result.missing()


# ----- the place of the output


def guard_folder(path: Path, option: str = "--output") -> Path:
    """A folder that does not exist yet, or an empty one. Nothing is ever overwritten (AR-18).

    A link is followed first. Never inside a dataset or the folder of the scenarios.
    """
    try:
        target = path.resolve()
        around = (target, *target.parents)
        if any((folder / "dataset.json").exists() for folder in around):
            raise OutputRefused(f"{option}: must not be inside a dataset folder")
        if any((folder / SPLITS).exists() for folder in around):
            raise OutputRefused(f"{option}: must not be inside the folder of the scenarios")
        if any(folder.name == ".git" for folder in around):
            raise OutputRefused(f"{option}: must not be inside the data of Git")
        if target.exists():
            if not target.is_dir():
                raise OutputRefused(f"{option}: is a file, a folder is needed")
            if any(target.iterdir()):
                raise OutputRefused(f"{option}: the folder is not empty")
        # Found out now, not after hours of runs.
        target.mkdir(parents=True, exist_ok=True)
        probe = target / f".{secrets.token_hex(8)}.probe"
        probe.touch(exist_ok=False)
        probe.unlink()
    except (OSError, ValueError) as error:
        raise OutputRefused(f"{option}: cannot be written ({type(error).__name__})") from None
    return target


# ----- the parts of a run


def root_of(set_file: Path) -> Path:
    """The repository: the folder above ``benchmarks``, where the recorded data are."""
    for folder in set_file.resolve().parents:
        if (folder / FOLDER / SPLITS).exists():
            return folder
    raise Refused(f"{set_file.name}: not below a folder benchmarks with {SPLITS}")


def split_questions(root: Path) -> dict[str, list[str]]:
    """The questions of both splits. They must not share one (AR-14)."""
    value = parse_json(read_text(root / FOLDER / SPLITS, 64 * 1024), SPLITS)
    wanted = {"format", "rule", "calibration", "held_out"}
    if not isinstance(value, dict) or set(value) != wanted:
        raise Refused(f"{SPLITS}: not a file of splits")
    found = {name: value[name] for name in ("calibration", "held_out")}
    for name, ids in found.items():
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
            raise Refused(f"{SPLITS}: {name}: not a list of questions")
    both = [*found["calibration"], *found["held_out"]]
    if len(set(both)) != len(both):
        raise Refused(f"{SPLITS}: a question is there twice")
    return found


def engine_hash() -> str:
    return text_hash("".join(file_hash(path) for path in ENGINE_FILES))


def freeze_now(root: Path, scenarios: Sequence[Scenario]) -> dict[str, Any]:
    """What is in use now, in the form of a freeze."""
    return ledger.freeze_content(
        file_hash(root / PRE_REGISTRATION),
        engine_hash(),
        {c.detector_id: c.sha256 for c in load_current()},
        file_hash(root / FOLDER / SPLITS),
        scenarios,
    )


def commit(root: Path) -> str:
    def git(*arguments: str) -> str | None:
        try:
            done = subprocess.run(  # noqa: S603 - fixed program and arguments
                ["git", *arguments],  # noqa: S607
                cwd=root, capture_output=True, text=True, timeout=30, check=False,
            )  # fmt: skip
        except OSError:
            return None
        return done.stdout.strip() if done.returncode == 0 else None

    found = git("rev-parse", "--short=12", "HEAD")
    if not found:
        return "unknown"
    return found + ("+changes" if git("status", "--porcelain", "--untracked-files=no") else "")


def tasks(chosen: ScenarioSet, scenarios: Sequence[Scenario], split: Split) -> list[engine.Task]:
    """Every planned run. The absurd control goes through the runner, on the latency scenario and
    on the one without a fault (PREREGISTRATION section 5)."""
    return [
        engine.Task(
            scenario=s,
            split=split,
            level=float(level) if isinstance(level, int | float) else level,
            expected=expected,
            repeat=repeat,
            seed=records.run_seed(s.seed, split, s, level, repeat),
            controls=chosen.controls and (s.fault is None or s.fault.type == "latency_increase"),
        )
        for s in scenarios
        for level, expected, repeat in records.planned(s, split)
    ]


def _quiet() -> None:
    """The runner logs a line for each window. Thousands of them would hide everything else."""
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.ERROR))


def _generated(_: Path, __: Sequence[str], database: Settings, task: engine.Task) -> RunRecord:
    return engine.run(task, database, None, None)


def _recorded(
    root: Path, questions: Sequence[str], database: Settings, task: engine.Task
) -> RunRecord:
    injection = task.scenario.injection
    pool, other = traffic.load_pool(root, injection.sources, questions), None
    if isinstance(task.level, str):
        other = traffic.load_pool(root, [injection.changed[task.level]], questions)
    return engine.run(task, database, pool, other)


# Who makes a run, by the workload of its scenario. Phase 8 adds an entry for its datasets; the
# plan, the databases, the records, the metrics and the exports stay as they are (P7-11).
WORKLOADS: Final[dict[str, Callable[[Path, Sequence[str], Settings, engine.Task], RunRecord]]] = {
    "generated": _generated,
    "recorded": _recorded,
}


def _in_worker(root: Path, questions: Sequence[str], database: Settings,
               task: engine.Task) -> RunRecord:  # fmt: skip
    _quiet()
    return WORKLOADS[task.scenario.injection.workload](root, questions, database, task)


def _invalid(task: engine.Task, reason: Reason) -> RunRecord:
    """A run that ended early. Its times are those of the plan; it has no figure."""
    course = traffic.plan(task.scenario, task.seed, engine.BEGIN)
    fault = task.scenario.fault
    return RunRecord(
        scenario_id=task.scenario.scenario_id,
        scenario_version=task.scenario.scenario_version,
        scenario_sha256=task.scenario.sha256,
        kind=task.scenario.kind,
        split=task.split,
        level=task.level,
        expected=task.expected,
        harmful=fault is not None and fault.harmful,
        repeat=task.repeat,
        attempt=task.attempt,
        seed=task.seed,
        clock="virtual",
        baseline_start=course.baseline_start,
        baseline_end=course.watch_start,
        watch_start=course.watch_start,
        watch_end=course.watch_end,
        fault_start=course.fault_start,
        fault_end=course.fault_end,
        requests=0,
        configurations={},
        series={},
        alerts=[],
        invalid=[reason],
    )


def execute(
    settings: Settings, root: Path, planned: Sequence[engine.Task], questions: Sequence[str],
    jobs: int,
) -> list[RunRecord]:  # fmt: skip
    """Every run, each in a database of its own. An invalid one is kept and repeated once."""
    found: list[RunRecord] = []
    with Server(settings, root) as server:
        first = _all(server, root, planned, questions, jobs, start=0)
        again = [
            replace(task, attempt=2)
            for task, record in zip(planned, first, strict=True)
            if not record.valid
        ]
        found = [*first, *_all(server, root, again, questions, jobs, start=len(planned))]
    return found


def _all(
    server: Server, root: Path, planned: Sequence[engine.Task], questions: Sequence[str],
    jobs: int, start: int,
) -> list[RunRecord]:  # fmt: skip
    work = partial(_in_worker, root, questions)
    found: list[RunRecord] = []
    for begin in range(0, len(planned), 20 * jobs):  # A dead process costs its own part only.
        part = planned[begin : begin + 20 * jobs]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            found += _part(server, pool, work, part, start + begin)
        structlog.get_logger("driftwatch.benchmark").info(
            "benchmark_progress", done=start + begin + len(part), of=start + len(planned)
        )
    return found


def _part(server: Server, pool: ProcessPoolExecutor, work: Any, part: Iterable[engine.Task],
          first: int) -> list[RunRecord]:  # fmt: skip
    waiting: list[tuple[engine.Task, Settings | None, Future[RunRecord] | None]] = []
    for number, task in enumerate(part, first):
        try:
            made = server.add_database(number)
        except SQLAlchemyError:
            waiting.append((task, None, None))
        else:
            waiting.append((task, made, pool.submit(work, made, task)))
    found = []
    for task, database, future in waiting:
        if database is None or future is None:
            found.append(_invalid(task, "database_failed"))
            continue
        try:
            found.append(future.result())
        except Refused:
            raise  # A wrong input is wrong for every run.
        except SQLAlchemyError:
            found.append(_invalid(task, "database_failed"))
        except BrokenProcessPool:
            found.append(_invalid(task, "process_failed"))
        except engine.Incomplete:
            found.append(_invalid(task, "service_failed"))
        except Exception as error:
            # One broken run must not hide the others. It is listed and repeated once. Only the
            # type is told: a message could hold a value.
            structlog.get_logger("driftwatch.benchmark").error(
                "benchmark_run_failed", scenario=task.scenario.name, error=type(error).__name__
            )
            found.append(_invalid(task, "process_failed"))
        with suppress(SQLAlchemyError):  # Else it goes with the rest at the end.
            server.drop_database(database)
    return found


# ----- the commands


def run(settings: Settings, options: Options) -> Done:
    chosen, scenarios = load_set(options.set_file)
    if chosen.kind == "live-model":
        raise Refused("a live set is run by scripts/benchmark_live.py, which needs a stack")
    root = root_of(options.set_file)
    questions = split_questions(root)[options.split]
    target = guard_folder(options.output)
    planned = tasks(chosen, scenarios, options.split)
    run_id = f"bench-{secrets.token_hex(6)}"
    revision = commit(root)  # Before the ledger gets its line, which changes a tracked file.
    freeze = None
    with Server(settings, root):
        pass  # The database and the migrations work, before the ledger says that a run began.
    if options.split == "held_out":
        now = freeze_now(root, scenarios)
        freeze = ledger.begin(root / FOLDER, run_id, chosen.kind, now, scenarios, options.reason)
    header = Header(
        run_id=run_id,
        kind=chosen.kind,
        split=options.split,
        set_id=chosen.set_id,
        set_version=chosen.set_version,
        set_sha256=chosen.sha256,
        commit=revision,
        engine_sha256=engine_hash(),
        freeze_sha256=freeze,
        planned_runs=len(planned),
        controls=chosen.controls,
        drafts_note=DRAFTS[chosen.kind],
    )
    runs = execute(settings, root, planned, questions, options.jobs)
    result = Result(
        header=header, scenarios=list(scenarios), runs=records.in_order(runs, scenarios)
    )
    return write(target, result)


def write(target: Path, result: Result) -> Done:
    """The result first, whole and in one step; then what is made from it."""
    text = report.json_text(records.as_file(result))
    write_text(target / RESULTS, text)
    return _export(target / RESULTS, target)


def _export(source: Path, target: Path) -> Done:
    """From the file, not from memory, so that every export says what the file says."""
    result, sha256 = records.read_result(source)
    for name, text in report.exports(result, sha256).items():
        if (target / name).exists():
            raise OutputRefused(f"{name}: exists already")
        write_text(target / name, text)
    return Done(result, sha256, report.analysis(result, sha256))


def again(source: Path, output: Path) -> Done:
    """The exports once more from a stored result. Nothing is run."""
    records.read_result(source)
    return _export(source, guard_folder(output))
