"""Joins the parts of ``release check``: releases, passes, saved run, decision, store, files.

The order is what makes a killed check recoverable (PLAN of Phase 6, section 5): the saved run is
written after every pass and put into the store when it is complete, the decision is stored before
its files are written, and deciding again on the same saved run gives the same decision and the
same bytes. A run that is not in the store is an imported one (P6-D32).
"""

import json
import platform
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal

from driftwatch_core.settings import Settings
from driftwatch_evaluations import heldout
from driftwatch_evaluations.dataset import Case, Dataset, load
from driftwatch_evaluations.evaluators import Evaluator, deterministic
from driftwatch_evaluations.files import Refused, canonical, guard_output, value_hash, write_text
from driftwatch_evaluations.release import decision as deciding
from driftwatch_evaluations.release import saved, verify
from driftwatch_evaluations.release.decision import Decision, JudgeRecord
from driftwatch_evaluations.release.policy import MAX_CASES, Policy, load_policy
from driftwatch_evaluations.release.report import json_text, markdown_text
from driftwatch_evaluations.release.versions import Release, content_hash, parse_reference
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.decisions import DecisionRefused, DecisionStore
from driftwatch_ingest.pricing import Catalog, add_costs, load_catalog
from driftwatch_ingest.registry import Corrupt, Registry
from driftwatch_ingest.runs import RunRefused, RunStore
from driftwatch_providers import (
    ChatResult,
    EmbeddingResult,
    ModelIdentity,
    ModelProvider,
    ProviderError,
    Usage,
    make_provider,
)
from driftwatch_providers.base import Purpose
from driftwatch_sample_rag import prompt
from driftwatch_sample_rag.chunkset import chunking_id

from driftwatch_cli import releases
from driftwatch_cli.evaluation import valid_project
from driftwatch_cli.target import DETERMINISM, SampleTarget

RUN_FILE: Final = "saved-run.json"
JSON_FILE: Final = "decision.json"
MARKDOWN_FILE: Final = "decision.md"
_ARMS: Final = saved.ARMS


@dataclass(frozen=True, slots=True)
class Options:
    dataset: Path
    policy: Path
    output: Path
    project: str | None = None
    repeats: int | None = None


class Metered:
    """A provider that remembers what each question used."""

    def __init__(self, inner: ModelProvider) -> None:
        self._inner = inner
        self.used: list[tuple[str, Usage]] = []

    @property
    def name(self) -> str:
        return self._inner.name

    @property
    def chat_model(self) -> str:
        return self._inner.chat_model

    @property
    def embedding_model(self) -> str:
        return self._inner.embedding_model

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> ChatResult:
        result = self._inner.chat(system, user, schema)
        self.used.append((self.chat_model, result.usage))
        return result

    def embed(self, texts: Sequence[str], purpose: Purpose) -> EmbeddingResult:
        result = self._inner.embed(texts, purpose)
        self.used.append((self.embedding_model, result.usage))
        return result

    def identity(self, model: str) -> ModelIdentity:
        return self._inner.identity(model)

    def runtime(self) -> str | None:
        return self._inner.runtime()

    def close(self) -> None:
        self._inner.close()


def settings_of(settings: Settings, release: Release) -> Settings:
    """The release says how it runs, not the environment."""
    model, search = release.model, release.retrieval
    return settings.model_copy(
        update={
            "chat_model": model.model,
            "model_context_tokens": model.parameters.context_tokens,
            "model_max_output_tokens": model.parameters.max_output_tokens,
            "embedding_model": search.embedding_model,
            "chunk_max_chars": search.chunk_max_chars,
            "chunk_overlap_chars": search.chunk_overlap_chars,
            "retrieval_top_k": search.top_k,
            "retrieval_min_similarity_percent": search.min_similarity_percent,
        }
    )


class Side:
    """One release, ready to answer."""

    def __init__(self, settings: Settings, release: Release, catalog: Catalog) -> None:
        self.release = release
        self._settings = settings_of(settings, release)
        self._provider = Metered(make_provider(self._settings))
        self._catalog = catalog
        template = prompt.Template(
            release.prompt.prompt_id, release.prompt.label, release.prompt.system
        )
        self._target = SampleTarget(self._settings, self._provider, template)

    @property
    def provider(self) -> str:
        return self._provider.name

    def in_use(self) -> dict[str, str]:
        """The hashes of what would run now, for the saved run (P6-D35)."""
        now = self.release.prompt.model_copy(update={"user_form": releases.user_form()})
        return {
            "prompt": content_hash(now),
            "model": content_hash(releases.model_in_use(self._settings, self._provider)),
            "retrieval": content_hash(releases.retrieval_in_use(self._settings, self._provider)),
        }

    def problem(self) -> saved.Problem | None:
        """Whether what would run now is what was registered."""
        now_model = releases.model_in_use(self._settings, self._provider)
        now_search = releases.retrieval_in_use(self._settings, self._provider)
        unknown = (
            self.release.model.digest,
            self.release.model.runtime,
            self.release.retrieval.embedding_digest,
        )
        if None in unknown:
            return "metadata_unverified"
        if (
            now_model != self.release.model
            or now_search != self.release.retrieval
            or self.release.prompt.user_form != releases.user_form()
        ):
            return "metadata_mismatch"
        return None

    def prepare(self) -> None:
        self._target.describe()  # Builds the index.

    def warm_up(self, case: Case) -> None:
        self._target.observe(case)

    def answer(self, case: Case, repeat: int, evaluators: Sequence[Evaluator]) -> dict[str, Any]:
        self._provider.used.clear()
        begun = time.perf_counter()
        seen = self._target.observe(case)
        elapsed = (time.perf_counter() - begun) * 1000
        used = list(self._provider.used)
        chats = [usage for model, usage in used if model == self._provider.chat_model]
        if seen.error is not None and not chats:
            # The call may have cost something before it failed: unknown, not zero.
            chats = [Usage()]
            used.append((self._provider.chat_model, Usage()))
        cost = add_costs(
            [
                self._catalog.cost(
                    self._provider.name,
                    model,
                    usage.input_tokens,
                    # An embedding has no output; that is known, not missing.
                    0 if model == self._provider.embedding_model else usage.output_tokens,
                )
                for model, usage in used
            ]
        )
        results = {}
        for evaluator in evaluators:
            found = evaluator.evaluate(case, seen)
            results[evaluator.name] = {
                "state": found.state,
                "n": found.numerator,
                "d": found.denominator,
            }
        return {
            "case_id": case.case_id,
            "repeat": repeat,
            "error": seen.error,
            "latency_ms": round(elapsed, 3) if seen.error is None else None,
            # No call of the model at all (nothing was retrieved) used no token: known, not missing.
            "input_tokens": _sum([usage.input_tokens for usage in chats]),
            "output_tokens": _sum([usage.output_tokens for usage in chats]),
            "cost": {
                "amount": None if cost.amount is None else format(cost.amount, "f"),
                "state": cost.state,
                "basis": cost.basis,
                "currency": cost.currency,
            },
            "results": results,
        }

    def close(self) -> None:
        self._target.close()
        self._provider.close()


def _sum(counts: Sequence[int | None]) -> int | None:
    known = [count for count in counts if count is not None]
    return sum(known) if len(known) == len(counts) else None


def judge_record(dataset: Dataset) -> JudgeRecord | None:
    """As it is in this moment, checked as in Phase 5: an edited record is refused."""
    record = heldout.verified_record(dataset, heldout.evidence_of(dataset.folder))
    if record is None:
        return None
    binding = record.get("binding")
    return JudgeRecord(
        str(record["status"]),
        record.get("labelled_by"),
        binding if isinstance(binding, dict) else {},
    )


def check(settings: Settings, options: Options, baseline: str, candidate: str) -> Decision:
    """Runs both releases and decides. Everything that can be refused is refused first."""
    _guard(options.output)
    asked = {"baseline": baseline, "candidate": candidate}
    wanted = {name: parse_reference(text, f"--{name}") for name, text in asked.items()}
    policy = load_policy(options.policy)
    repeats = options.repeats or policy.content.min_repeats
    project = valid_project(options.project or settings.sample_project_id)
    dataset = _dataset(settings, options.dataset)
    judge_record(dataset)  # A record that was changed by hand is found before the work.
    cases = [*dataset.cases("development"), *dataset.cases("held_out")]
    if len(cases) > MAX_CASES:
        raise Refused(f"dataset: more than {MAX_CASES} cases")
    evaluators = deterministic(settings.eval_max_claims)
    engine = make_engine(settings)
    sides: dict[str, Side] = {}
    try:
        decisions = DecisionStore(engine)
        _policy_is_free(decisions, project, policy)
        problems: list[saved.Problem] = []
        found: dict[str, Release] = {}
        for name, (release_name, version) in wanted.items():
            try:
                release = releases.find(Registry(engine), project, release_name, version)
            except Corrupt:
                problems.append("metadata_mismatch")
                continue
            if release is None:
                problems.append("unknown_baseline" if name == "baseline" else "unknown_candidate")
            else:
                found[name] = release
        if repeats < policy.content.min_repeats:
            problems.append("insufficient_repeats")
        catalog = load_catalog()
        for name, release in found.items():
            sides[name] = Side(settings, release, catalog)
            state = sides[name].problem()
            if state is not None:
                problems.append(state)
        run = _new_run(settings, project, dataset, cases, evaluators, repeats, asked)
        if problems:
            run |= {"state": "completed", "finished_at": _now(), "order": []}
            run["problems"] = list(dict.fromkeys(problems))
        else:
            _execute(run, sides, cases, evaluators, options.output)
        run = _write_run(options.output, run)
        try:
            RunStore(engine).add(project, run["run_id"], canonical(run))
        except RunRefused as error:
            raise Refused(f"saved run: {error}") from None
        checked = _verified(engine, run, dataset, evaluators)
        return _decide(run, policy, dataset, options.output, decisions, checked)
    finally:
        for side in sides.values():
            side.close()
        engine.dispose()


def again(settings: Settings, options: Options, path: Path, *, store: bool) -> Decision:
    """Decides on a run that was saved before. Needs no model. It needs the database, which says
    whether the runner made this run and whether its releases are registered."""
    _guard(options.output, run_too=False)
    policy = load_policy(options.policy)
    dataset = _dataset(settings, options.dataset)
    run = saved.load_run(path)
    evaluators = deterministic(settings.eval_max_claims)
    engine = make_engine(settings)
    try:
        checked = _verified(engine, run, dataset, evaluators)
        decisions = DecisionStore(engine) if store else None
        return _decide(run, policy, dataset, options.output, decisions, checked)
    finally:
        engine.dispose()


def _verified(
    engine: Any, value: dict[str, Any], dataset: Dataset, evaluators: Sequence[Evaluator]
) -> verify.Checked:
    """Looks up what the run says it used, in the project of the run."""
    run = saved.parse_run(value)
    known = RunStore(engine).has(run.project_id, value_hash(value))
    registry = Registry(engine)
    registered: dict[str, Release | Literal["corrupt"] | None] = {}
    for name, arm in run.arms.items():
        part = arm.used.release
        try:
            registered[name] = releases.find(registry, run.project_id, part.name, part.version)
        except Corrupt:
            registered[name] = "corrupt"
    cases = [*dataset.cases("development"), *dataset.cases("held_out")]
    expected = verify.Expected(
        _dataset_used(dataset, cases), [(item.name, item.version) for item in evaluators]
    )
    return verify.verify(run, "runner" if known else "imported", registered, expected)


def _dataset(settings: Settings, folder: Path) -> Dataset:
    return load(
        folder, chunking_id=chunking_id(settings.chunk_max_chars, settings.chunk_overlap_chars)
    )


def _policy_is_free(store: DecisionStore, project: str, policy: Policy) -> None:
    content = policy.content
    try:
        store.refuse_policy(project, content.policy_id, content.version, policy.sha256)
    except DecisionRefused as error:
        raise Refused(f"--policy: {error}") from None


def _dataset_used(dataset: Dataset, cases: Sequence[Case]) -> dict[str, Any]:
    return {
        "id": dataset.manifest.dataset_id,
        "version": dataset.manifest.version,
        "sha256": dataset.sha256,
        "chunking_id": dataset.manifest.chunking_id,
        "cases": [case.case_id for case in cases],
        "drafts": [case.case_id for case in cases if case.status == "draft"],
    }


def _new_run(
    settings: Settings,
    project: str,
    dataset: Dataset,
    cases: Sequence[Case],
    evaluators: Sequence[Evaluator],
    repeats: int,
    asked: dict[str, str],
) -> dict[str, Any]:
    order = [_ARMS[(turn + n) % 3] for turn in range(repeats) for n in range(3)]
    return {
        "format": saved.FORMAT,
        "run_id": str(uuid.uuid4()),
        "project_id": project,
        "kind": verify.kind_of(settings.model_provider),
        "state": "running",
        "started_at": _now(),
        "finished_at": None,
        "asked": asked,
        "dataset": _dataset_used(dataset, cases),
        "evaluators": [
            {"name": e.name, "version": e.version, "advisory": False} for e in evaluators
        ],
        "judge": {"state": "off"},
        "provider": settings.model_provider,
        "runtime": {
            "system": platform.system() or "unknown",
            "python": platform.python_version(),
            "determinism": DETERMINISM,
        },
        "repeats": repeats,
        "order": order,
        "problems": [],
        "arms": {},
    }


def _execute(
    run: dict[str, Any],
    sides: dict[str, Side],
    cases: Sequence[Case],
    evaluators: Sequence[Evaluator],
    output: Path,
) -> None:
    """Pass by pass, in turns (P6-D15). The run is on the disk after every pass."""
    by_arm = {
        "baseline": sides["baseline"],
        "candidate": sides["candidate"],
        "repeat": sides["baseline"],
    }
    for side in sides.values():
        side.prepare()
    before = {name: side.in_use() for name, side in sides.items()}
    run["provider"] = sides["baseline"].provider
    run["arms"] = {
        name: {
            "used": verify.used_by(side.release),
            "in_use": [before["candidate" if name == "candidate" else "baseline"]],
            "answers": [],
        }
        for name, side in by_arm.items()
    }
    _write_run(output, run)
    for number, name in enumerate(run["order"]):
        side = by_arm[name]
        side.warm_up(cases[-1])  # Not the first: the runtime would remember its prompt.
        for case in cases:
            run["arms"][name]["answers"].append(side.answer(case, number // 3 + 1, evaluators))
        _write_run(output, run)
    for key, side in sides.items():  # A model can be pulled again while the check runs.
        try:
            state = side.problem()
            after = side.in_use()
            for name in ("candidate",) if key == "candidate" else ("baseline", "repeat"):
                run["arms"][name]["in_use"].append(after)
        except ProviderError:
            state = "metadata_unverified"
        if state is not None and state not in run["problems"]:
            run["problems"].append(state)
    run |= {"state": "completed", "finished_at": _now()}


def _decide(
    run: dict[str, Any],
    policy: Policy,
    dataset: Dataset,
    output: Path,
    store: DecisionStore | None,
    checked: verify.Checked,
) -> Decision:
    """Decided, then stored, then written."""
    record = judge_record(dataset)
    made = deciding.decide(run, policy, record, checked)
    text = json_text(made.artifact)
    if store is not None:
        try:
            store.add(text)
        except DecisionRefused as error:
            raise Refused(f"--policy: {error}") from None
    _write(output / JSON_FILE, text)
    _write(output / MARKDOWN_FILE, markdown_text(made.artifact))
    return made


def _guard(output: Path, *, run_too: bool = True) -> None:
    if output.exists() and not output.is_dir():
        raise Refused("--output: is not a folder")
    decisions = (deciding.FORMAT, deciding.FORMAT_1)
    guard_output(output / JSON_FILE, decisions)
    guard_output(output / MARKDOWN_FILE, decisions)
    if run_too:
        guard_output(output / RUN_FILE, (saved.FORMAT, saved.FORMAT_1))


def _write_run(output: Path, run: dict[str, Any]) -> dict[str, Any]:
    """The run with its hashes, as it was written."""
    whole = saved.sealed(run)
    _write(output / RUN_FILE, json.dumps(whole, indent=1, ensure_ascii=False) + "\n")
    return whole


def _write(path: Path, text: str) -> None:
    try:
        write_text(path, text)
    except (OSError, ValueError) as error:
        raise Refused(f"--output: cannot be written ({type(error).__name__})") from None


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")
