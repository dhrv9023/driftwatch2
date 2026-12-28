"""Is a saved run what it says it is? (audit finding F2; P6-D32, P6-D33)

Asked before every decision. The registry, the dataset and the evaluators are looked up by the
caller; here they are compared with the run. A finding makes the decision ``invalid``. The
findings are part of the decision, so it can be made again without a database.

Two origins. ``runner``: exactly this run is in the store, where only the runner puts one.
``imported``: a file from somewhere. An imported run is never shown as anything but ``fixture``.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any, Final, Literal

from driftwatch_evaluations.release.saved import Arm, SavedRun
from driftwatch_evaluations.release.versions import Release
from driftwatch_evaluations.runner import Kind

Origin = Literal["runner", "imported"]
LIVE_PROVIDERS: Final = frozenset({"ollama"})
FINDINGS: Final = (
    "release_not_registered",
    "release_content_mismatch",
    "dataset_mismatch",
    "evaluator_mismatch",
    "evidence_kind_mismatch",
)


@dataclass(frozen=True, slots=True)
class Checked:
    """What was found out about a run. Only ``verify`` and a stored decision make one."""

    origin: Origin
    findings: tuple[tuple[str, str | None], ...] = ()

    @property
    def fixture_only(self) -> bool:
        """The run may not be shown as answers of a model or of the stub."""
        return self.origin == "imported" or any(
            code == "evidence_kind_mismatch" for code, _ in self.findings
        )

    def as_dict(self) -> dict[str, Any]:
        found = [{"code": code, "where": where} for code, where in self.findings]
        return {"origin": self.origin, "findings": found}


@dataclass(frozen=True, slots=True)
class Expected:
    """What the run is compared with: the dataset and the evaluators as they are now."""

    dataset: Mapping[str, Any]
    evaluators: Collection[tuple[str, str]]


def used_by(release: Release) -> dict[str, Any]:
    """A registered release as a saved run writes it down."""
    return {
        "release": release.part.as_dict(),
        "prompt": release.content.prompt.as_dict(),
        "prompt_label": release.prompt.label,
        "model": release.content.model.as_dict(),
        "model_content": release.model.as_dict(),
        "retrieval": release.content.retrieval.as_dict(),
        "retrieval_content": release.retrieval.as_dict(),
    }


def verify(
    run: SavedRun,
    origin: Origin,
    registered: Mapping[str, Release | Literal["corrupt"] | None],
    expected: Expected,
) -> Checked:
    """``registered``: for each arm with a release that is registered in the project of the run,
    that release. None, or no entry: there is none with this name and number. ``corrupt``: its
    rows do not fit their hashes."""
    found: list[tuple[str, str | None]] = []
    for name, arm in run.arms.items():
        release = registered.get(name)
        if release is None:
            found.append(("release_not_registered", name))
        elif (
            release == "corrupt"
            or arm.used.as_dict() != used_by(release)
            or not _was_asked(run, name, arm)
        ):
            found.append(("release_content_mismatch", name))
    if run.dataset.as_dict() != dict(expected.dataset):
        found.append(("dataset_mismatch", None))
    evaluators = sorted((item.name, item.version) for item in run.evaluators if not item.advisory)
    if evaluators != sorted(expected.evaluators) or any(e.advisory for e in run.evaluators):
        found.append(("evaluator_mismatch", None))
    if not _kind_fits(run, origin):
        found.append(("evidence_kind_mismatch", None))
    return Checked(origin, tuple(found))


def _was_asked(run: SavedRun, name: str, arm: Arm) -> bool:
    asked = run.asked.get("candidate" if name == "candidate" else "baseline")
    return asked == arm.used.release.reference


def kind_of(provider: str) -> Kind:
    if provider in LIVE_PROVIDERS:
        return "live-model"
    return "stub" if provider == "stub" else "fixture"


def _kind_fits(run: SavedRun, origin: Origin) -> bool:
    """The kind follows from the provider that ran and the one that is registered."""
    if origin == "imported":
        return run.kind == "fixture"
    if run.provider is None or run.kind != kind_of(run.provider):
        return False
    return all(arm.used.model_content.provider == run.provider for arm in run.arms.values())
