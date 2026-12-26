"""The memory sampler with real containers (docs/phase-3/VM-REMEASUREMENT.md section 2)."""

import subprocess
import time

import pytest
from vm_sampler import VmSampler, _docker, summary

pytestmark = pytest.mark.integration


def test_it_samples_every_second_and_sees_the_whole_machine() -> None:
    with VmSampler() as sampler:
        began = sampler.now()
        time.sleep(12)
        assert not sampler.stalled()
        assert sampler.problems(began) == []
    figures = summary(sampler.samples)
    assert figures["total_mib"] > 1000  # The machine's memory, not the container's 48 MiB.
    assert 0 < figures["available_min_mib"] < figures["total_mib"]


def test_a_sampler_that_dies_makes_the_run_invalid() -> None:
    with VmSampler() as sampler:
        began = sampler.now()
        time.sleep(3)
        subprocess.run(  # noqa: S603 - fixed program, a name made by this test's own sampler
            [_docker(), "kill", sampler.name], capture_output=True, check=True, timeout=30
        )
        time.sleep(7)
        assert sampler.stalled()
        assert any("without a sample" in problem for problem in sampler.problems(began))


def test_a_sampler_that_cannot_start_says_so() -> None:
    with pytest.raises(RuntimeError, match="did not start"), VmSampler("driftwatch-none:missing"):
        pass
