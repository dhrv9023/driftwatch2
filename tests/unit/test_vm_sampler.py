"""The self-check of the memory sampler: a record that stopped is never a result (P3-12)."""

import pytest
from vm_sampler import Sample, VmSampler, parse, problems, summary


def _record(times: list[float], numbers: list[int] | None = None) -> list[Sample]:
    numbered = numbers or list(range(len(times)))
    return [
        Sample(t, n, 4_000_000, 900_000 - n, 0, 3) for t, n in zip(times, numbered, strict=True)
    ]


FULL = [float(t) for t in range(61)]


def test_a_complete_record_has_no_problems() -> None:
    assert problems(_record(FULL), 0.0, 60.0) == []


@pytest.mark.parametrize(
    ("samples", "reason"),
    [
        ([], "no sample"),  # The old sampler, in some of the runs of P2-17.
        (_record([0.5]), "without a sample"),  # And in most of the others.
        (_record(FULL[:30]), "without a sample"),  # Stops in the middle.
        (_record([t + 12 for t in FULL[:48]]), "first sample"),
        (_record(FULL, [*range(30), *range(31, 62)]), "hole"),
        (_record([t for t in FULL if not 20 < t < 27]), "without a sample"),
        (_record([t * 1.2 for t in range(51)]), "expected"),  # Too slow, but without a gap.
    ],
)
def test_an_incomplete_record_is_refused(samples: list[Sample], reason: str) -> None:
    assert any(reason in problem for problem in problems(samples, 0.0, 60.0))


def test_a_run_that_starts_later_is_judged_on_its_own_time() -> None:
    record = _record(FULL)
    assert problems(record, 20.0, 60.0) == []
    assert problems(record, 20.0, 90.0)


def test_a_line_is_parsed_and_a_broken_one_is_not_guessed() -> None:
    assert parse("7 4000 1000 500 200 1\n", 1.5) == Sample(1.5, 7, 4000, 1000, 300, 1)
    for line in ("", "7 4000", "7 4000 1000 500 200 x", "Error: no such container"):
        with pytest.raises(ValueError, match=r"unpack|literal"):
            parse(line, 0.0)


def test_the_summary_takes_the_worst_moment() -> None:
    record = [Sample(0, 0, 4096, 2048, 0, 3), Sample(1, 1, 4096, 1024, 512, 5)]
    assert summary(record) == {
        "samples": 2,
        "total_mib": 4.0,
        "available_min_mib": 1.0,
        "swap_used_max_mib": 0.5,
        "oom_kill_change": 2,
    }


def test_a_stall_is_seen_while_the_run_goes_on() -> None:
    sampler = VmSampler()
    sampler.samples = _record([sampler.now()])
    assert not sampler.stalled()
    sampler.samples = _record([sampler.now() - 5.1])
    assert sampler.stalled()
