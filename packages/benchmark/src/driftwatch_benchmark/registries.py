"""The closed lists that a scenario may choose from (P7-D8). A new entry extends one; a scenario
file never does. Entries with ``runnable`` false are known so that a later phase can declare its
scenarios with the same schema (gate P7-11)."""

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class Entry:
    meaning: str
    runnable: bool = True


DETECTORS: Final[dict[str, Entry]] = {
    "latency": Entry("median duration of a request against a declared baseline"),
    "tokens-input": Entry("median of the measured input tokens"),
    "tokens-output": Entry("median of the measured output tokens"),
    "quality": Entry("mean lexical groundedness of captured answers"),
    "feature-drift": Entry("shift of an input feature (Phase 8)", runnable=False),
    "concept-drift": Entry("fall of a model's own metric (Phase 8)", runnable=False),
    "data-quality": Entry("missing or invalid feature values (Phase 8)", runnable=False),
}

# What each fault changes, and the unit of its levels.
FAULTS: Final[dict[str, tuple[Entry, str]]] = {
    "prompt_regression": (Entry("answers to another prompt"), "prompt"),
    "retrieval_degradation": (Entry("passages that do not fit the question"), "share"),
    "weaker_model": (Entry("answers without support, from a degraded stub"), "share"),
    "groundedness_regression": (Entry("recorded answers replaced by unsupported ones"), "share"),
    "token_increase_input": (Entry("reported input tokens, times a factor"), "factor"),
    "token_increase_output": (Entry("reported output tokens, times a factor"), "factor"),
    "token_increase": (Entry("reported tokens of both kinds, times a factor"), "factor"),
    "latency_increase": (Entry("time added to each model call"), "ms"),
    "question_mix": (Entry("the same questions, asked in another proportion"), "weight"),
    "feature_shift": (Entry("a feature's distribution moves (Phase 8)", runnable=False), "sd"),
    "concept_change": (Entry("the target's rule changes (Phase 8)", runnable=False), "share"),
    "data_quality_failure": (Entry("values go missing (Phase 8)", runnable=False), "share"),
    "delayed_labels": (Entry("labels come late or in part (Phase 8)", runnable=False), "hours"),
}

INJECTION_POINTS: Final[dict[str, Entry]] = {
    "prompt_change": Entry("another prompt template"),
    "retrieval_change": Entry("another result of the retrieval"),
    "adapter_wrapper": Entry("around the call of the model"),
    "usage_inflation": Entry("the token counts that the model call reports"),
    "dataset_transform": Entry("the recorded or generated data, before they are stored"),
    "none": Entry("nothing is changed"),
}

WORKLOADS: Final[dict[str, Entry]] = {
    "recorded": Entry("numbers of answers that were recorded in Phase 6, drawn again"),
    "generated": Entry("made-up requests"),
    "sample-application": Entry("the sample application with a local model"),
    "public-dataset": Entry("rows of a public dataset (Phase 8)", runnable=False),
}

GRANULARITIES: Final[dict[str, Entry]] = {
    "window": Entry("one window of one detector"),
    "request": Entry("one request", runnable=False),
    "feature": Entry("one feature in one window (Phase 8)", runnable=False),
    "scenario": Entry("one whole run (Phase 8)", runnable=False),
}

EVIDENCE: Final[dict[str, Entry]] = {
    "requests": Entry("ids of requests"),
    "traces": Entry("ids of traces"),
    "windows": Entry("figures of a window and its baseline"),
    "feature_windows": Entry("figures of a feature; no request is named (Phase 8)", runnable=False),
    "labels": Entry("counts of labels that have arrived (Phase 8)", runnable=False),
}
