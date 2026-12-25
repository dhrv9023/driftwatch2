"""Memory of the Docker VM once per second, with proof that the sampling never stopped.

Replaces the ``wsl -d docker-desktop`` stream of ``measure_p2_17.py``, which stopped after one
sample or none in 12 of 14 runs without anybody noticing. Here a small container of the project's
own image reads ``/proc/meminfo`` and ``/proc/vmstat``, which show the values of the whole VM, and
numbers every line. ``problems`` then decides whether a record is complete; an incomplete record
is never a result (docs/phase-3/VM-REMEASUREMENT.md section 2).

    uv run python scripts/vm_sampler.py 20      # sample for 20 s and print the summary
"""

import json
import secrets
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Self

IMAGE = "driftwatch-app:local"
FIRST_SAMPLE_S = 10.0
MAX_GAP_S = 5.0
MIN_SHARE = 0.95

# Runs inside the container. A fixed schedule, so that slow reads do not add up.
_READER = """
import time
began = time.monotonic()
number = 0
while True:
    mem = dict(line.split(":") for line in open("/proc/meminfo"))
    kib = [int(mem[k].split()[0]) for k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree")]
    oom = [line.split()[1] for line in open("/proc/vmstat") if line.startswith("oom_kill ")][0]
    print(number, *kib, oom, flush=True)
    number += 1
    time.sleep(max(0.0, began + number - time.monotonic()))
"""


@dataclass(frozen=True, slots=True)
class Sample:
    t: float  # Seconds since the sampler was started, on this computer's clock.
    number: int
    total_kib: int
    available_kib: int
    swap_used_kib: int
    oom_kill: int


def parse(line: str, t: float) -> Sample:
    number, total, available, swap_total, swap_free, oom = (int(part) for part in line.split())
    return Sample(t, number, total, available, swap_total - swap_free, oom)


def problems(samples: Sequence[Sample], began: float, ended: float) -> list[str]:
    """Why a record cannot be used for the time from ``began`` to ``ended``. Empty means it can."""
    if not samples:
        return ["no sample arrived"]
    found: list[str] = []
    if samples[0].t > began + FIRST_SAMPLE_S:
        found.append(f"the first sample came after {samples[0].t - began:.1f} s")
    numbers = [sample.number for sample in samples]
    if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
        found.append("the sample numbers have a hole")
    inside = [sample.t for sample in samples if began <= sample.t <= ended]
    edges = [began, *inside, ended]
    gap = max(after - before for before, after in pairwise(edges))
    if gap > MAX_GAP_S:
        found.append(f"{gap:.1f} s without a sample")
    expected = ended - began
    if len(inside) < MIN_SHARE * expected:
        found.append(f"{len(inside)} samples, about {expected:.0f} expected")
    return found


class VmSampler:
    """``with VmSampler() as sampler:`` starts only once samples arrive, or raises."""

    def __init__(self, image: str = IMAGE) -> None:
        self.name = f"dwsampler{secrets.token_hex(4)}"
        self.samples: list[Sample] = []
        self._image = image
        self._t0 = time.monotonic()
        self._process: subprocess.Popen[str] | None = None

    def now(self) -> float:
        return time.monotonic() - self._t0

    def __enter__(self) -> Self:
        self._process = subprocess.Popen(
            [
                *(_docker(), "run", "--rm", "--name", self.name, "--network", "none"),
                *("--memory", "48m", self._image, "python", "-u", "-c", _READER),
            ],
            # Its own closed input: a child must never wait for, or take, this console's input.
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        self._reader = threading.Thread(target=self._read, args=(self._process,), daemon=True)
        self._reader.start()
        deadline = time.monotonic() + FIRST_SAMPLE_S
        while not self.samples:
            if time.monotonic() > deadline or self._process.poll() is not None:
                self.close()
                raise RuntimeError("the VM sampler did not start")
            time.sleep(0.05)
        return self

    def _read(self, process: subprocess.Popen[str]) -> None:
        assert process.stdout is not None  # noqa: S101 - PIPE above
        for line in process.stdout:
            try:
                self.samples.append(parse(line, self.now()))
            except ValueError:
                return  # A line that cannot be read ends the record; the check then sees a gap.

    def stalled(self) -> bool:
        """Whether a run must be aborted now."""
        return self.now() - self.samples[-1].t > MAX_GAP_S

    def problems(self, began: float) -> list[str]:
        return problems(self.samples, began, self.now())

    def close(self) -> None:
        subprocess.run(
            [_docker(), "rm", "--force", self.name], capture_output=True, timeout=60, check=False
        )
        if self._process is not None:
            self._process.wait(timeout=30)
            self._reader.join(timeout=10)
            assert self._process.stdout is not None  # noqa: S101 - PIPE above
            self._process.stdout.close()

    def __exit__(self, *exc: object) -> None:
        self.close()


def _docker() -> str:
    path = shutil.which("docker")
    if path is None:
        raise RuntimeError("docker is not on PATH")
    return path


def summary(samples: Sequence[Sample]) -> dict[str, float]:
    return {
        "samples": len(samples),
        "total_mib": round(samples[0].total_kib / 1024, 1),
        "available_min_mib": round(min(s.available_kib for s in samples) / 1024, 1),
        "swap_used_max_mib": round(max(s.swap_used_kib for s in samples) / 1024, 1),
        "oom_kill_change": samples[-1].oom_kill - samples[0].oom_kill,
    }


def main(seconds: float) -> int:
    with VmSampler() as sampler:
        began = sampler.now()
        while sampler.now() - began < seconds and not sampler.stalled():
            time.sleep(0.2)
        found = sampler.problems(began)
    print(json.dumps(summary(sampler.samples) | {"problems": found}))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(float(sys.argv[1]) if len(sys.argv) > 1 else 20.0))
