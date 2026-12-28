"""Measurement tool for gate P2-17 (docs/phase-2/P2-17-PROCEDURE.md). Not part of the product.

Runs the pre-registered sequence of the procedure on the home laptop: a fresh core-profile
Compose stack per run, the Phase 2 load (10,000 events, 4 clients, batches of 50, 1 worker),
with no model (A), qwen2.5:3b resident and idle (B), resident and generating (C), and
qwen2.5:7b generating (D, informational). Standard library only; it calls docker, wsl,
nvidia-smi, tasklist, powercfg and ``uv run python scripts/reconcile.py`` as subprocesses, and
Ollama's HTTP API on 127.0.0.1. Windows only.

Privacy: throwaway passwords and token live only in this process and the containers'
environment and are never printed or written. No model output text is kept. Outputs hold no
host name, user name or absolute path.

    uv run python scripts/measure_p2_17.py --dry-run
    uv run python scripts/measure_p2_17.py                 # the whole sequence, runs 0-14
    uv run python scripts/measure_p2_17.py --runs 3 7      # given run numbers only
"""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from ctypes import wintypes
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Windows only (the home laptop). mypy skips the rest of this module on other platforms.
assert sys.platform == "win32"  # noqa: S101

import winreg  # noqa: E402 - after the platform check, which mypy needs first

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "evidence" / "phase-2" / "p2-17" / "outputs"
OLLAMA = "http://127.0.0.1:11434"
PROJECT_ID = "sample-rag"
STREAM_EVENTS = "driftwatch:v1:events"
PROMPT = "Count from 1 to 20, separated by commas."
NUM_CTX = 4096
MODELS = {"B": "qwen2.5:3b", "C": "qwen2.5:3b", "D": "qwen2.5:7b"}

# The pre-registered order (procedure section 7): (run number, condition, note).
SEQUENCE: list[tuple[int, str, str]] = [
    (0, "A", "warm-up, excluded from medians"),
    (1, "A", "A/A pair, first"),
    (2, "A", "A/A pair, second"),
    (3, "B", ""),
    (4, "C", ""),
    (5, "A", ""),
    (6, "C", ""),
    (7, "B", ""),
    (8, "A", ""),
    (9, "B", ""),
    (10, "C", ""),
    (11, "D", "informational"),
    (12, "D", "informational"),
    (13, "D", "informational"),
    (14, "A", "closing control"),
]

AVAILABLE_ABORT_MB = 1024
HEARTBEAT_ABORT_S = 10.0
ANTIVIRUS_INVALID_CPU_S = 60.0
DRAIN_TIMEOUT_S = 300.0
COOL_DOWN_S = 120.0
COOL_DOWN_MAX_S = 600.0

BROWSERS = re.compile(r"^(chrome|msedge|firefox|brave|opera|vivaldi)\.exe$", re.I)
UPDATES = re.compile(r"^(TiWorker|TrustedInstaller|MoUsoCoreWorker|wuauclt|UsoClient)\.exe$", re.I)
CATEGORIES = {
    "browser": BROWSERS,
    "editor": re.compile(r"^(code|idea64|pycharm64|devenv)\.exe$", re.I),
    "docker_wsl": re.compile(r"^(docker.*|com\.docker.*|vmmem.*|wsl.*)\.exe$", re.I),
    "ollama": re.compile(r"^ollama.*\.exe$", re.I),
    "antivirus": re.compile(r"^(MsMpEng|MpDefenderCoreService|NisSrv)\.exe$", re.I),
    "indexing": re.compile(r"^(SearchIndexer|SearchProtocolHost|SearchFilterHost)\.exe$", re.I),
    "sync": re.compile(r"^(OneDrive|Dropbox|GoogleDriveFS)\.exe$", re.I),
    "chat_media": re.compile(r"^(ms-teams|Teams|Slack|Discord|Spotify|Zoom|WhatsApp)\.exe$", re.I),
    "windows_update": UPDATES,
}


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def run(cmd: list[str], timeout: float = 120, env: dict[str, str] | None = None) -> str:
    exe = shutil.which(cmd[0])
    if exe is None:
        raise RuntimeError(f"{cmd[0]} is not on PATH")
    result = subprocess.run(
        [exe, *cmd[1:]], capture_output=True, text=True, timeout=timeout, env=env, check=False
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"{cmd[0]} {cmd[1] if len(cmd) > 1 else ''} failed: exit {result.returncode}"
        )
    return result.stdout


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def percentiles(values: list[float]) -> dict[str, float]:
    """The same function as tests/integration/proof.py."""
    if not values:
        return {}
    ordered = sorted(values)

    def at(share: float) -> float:
        return round(ordered[min(len(ordered) - 1, round(share * (len(ordered) - 1)))], 1)

    return {"p50": round(statistics.median(ordered), 1), "p95": at(0.95), "p99": at(0.99)}


# ---------------------------------------------------------------- Windows: memory, power, PDH


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def available_mb() -> float:
    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return float(status.ullAvailPhys) / 2**20


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_ubyte),
        ("BatteryFlag", ctypes.c_ubyte),
        ("BatteryLifePercent", ctypes.c_ubyte),
        ("SystemStatusFlag", ctypes.c_ubyte),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]


def power_state() -> dict[str, Any]:
    status = SYSTEM_POWER_STATUS()
    ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status))
    plan = re.search(r"([0-9a-f-]{36})\s+\((.+)\)", run(["powercfg", "/getactivescheme"]))
    overlay = None
    with contextlib.suppress(OSError):
        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes"
        )
        overlay = str(winreg.QueryValueEx(key, "ActiveOverlayAcPowerScheme")[0])
    return {
        "on_mains": status.ACLineStatus == 1,
        "plan_guid": plan.group(1) if plan else None,
        "plan_name": plan.group(2) if plan else None,
        "power_mode_overlay_guid": overlay,
    }


class PDH_FMT_COUNTERVALUE(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("doubleValue", ctypes.c_double)]


class PDH_FMT_COUNTERVALUE_ITEM_W(ctypes.Structure):
    _fields_ = [("szName", wintypes.LPWSTR), ("FmtValue", PDH_FMT_COUNTERVALUE)]


PDH_FMT_DOUBLE_NOCAP = 0x00000200 | 0x00008000
PDH_MORE_DATA = 0x800007D2

COUNTERS = {
    "available_mb": r"\Memory\Available MBytes",
    "free_zero_bytes": r"\Memory\Free & Zero Page List Bytes",
    "committed_bytes": r"\Memory\Committed Bytes",
    "commit_limit_bytes": r"\Memory\Commit Limit",
    "pages_per_s": r"\Memory\Pages/sec",
    "pagefile_usage_pct": r"\Paging File(_Total)\% Usage",
    "cpu_pct": r"\Processor(_Total)\% Processor Time",
    "cpu_performance_pct": r"\Processor Information(_Total)\% Processor Performance",
    "vmmem_working_set": r"\Process(vmmemWSL)\Working Set",
    "vmmem_private": r"\Process(vmmemWSL)\Private Bytes",
    "antivirus_cpu_pct": r"\Process(MsMpEng)\% Processor Time",
}
ARRAY_COUNTERS = {
    "thermal_passive_limit_pct": r"\Thermal Zone Information(*)\% Passive Limit",
    "ollama_working_set": r"\Process(ollama*)\Working Set",
    "ollama_private": r"\Process(ollama*)\Private Bytes",
}


class Pdh:
    """Windows performance counters by English name, read through pdh.dll."""

    def __init__(self) -> None:
        self.dll = ctypes.windll.pdh
        self.query = wintypes.HANDLE()
        if self.dll.PdhOpenQueryW(None, None, ctypes.byref(self.query)) != 0:
            raise RuntimeError("PdhOpenQuery failed")
        self.single: dict[str, wintypes.HANDLE] = {}
        self.array: dict[str, wintypes.HANDLE] = {}
        self.missing: list[str] = []
        for name, path in COUNTERS.items():
            self._add(name, path, self.single)
        for name, path in ARRAY_COUNTERS.items():
            self._add(name, path, self.array)
        self.dll.PdhCollectQueryData(self.query)

    def _add(self, name: str, path: str, into: dict[str, wintypes.HANDLE]) -> None:
        handle = wintypes.HANDLE()
        if self.dll.PdhAddEnglishCounterW(self.query, path, None, ctypes.byref(handle)) == 0:
            into[name] = handle
        else:
            self.missing.append(path)

    def sample(self) -> dict[str, Any]:
        self.dll.PdhCollectQueryData(self.query)
        values: dict[str, Any] = {}
        for name, handle in self.single.items():
            value = PDH_FMT_COUNTERVALUE()
            status = self.dll.PdhGetFormattedCounterValue(
                handle, PDH_FMT_DOUBLE_NOCAP, None, ctypes.byref(value)
            )
            values[name] = value.doubleValue if status == 0 and value.CStatus in (0, 1) else None
        for name, handle in self.array.items():
            size, count = wintypes.DWORD(0), wintypes.DWORD(0)
            status = self.dll.PdhGetFormattedCounterArrayW(
                handle, PDH_FMT_DOUBLE_NOCAP, ctypes.byref(size), ctypes.byref(count), None
            )
            items: dict[str, float] = {}
            if status & 0xFFFFFFFF == PDH_MORE_DATA and size.value:
                buffer = (ctypes.c_byte * size.value)()
                status = self.dll.PdhGetFormattedCounterArrayW(
                    handle, PDH_FMT_DOUBLE_NOCAP, ctypes.byref(size), ctypes.byref(count), buffer
                )
                if status == 0:
                    rows = ctypes.cast(buffer, ctypes.POINTER(PDH_FMT_COUNTERVALUE_ITEM_W))
                    for i in range(count.value):
                        if rows[i].FmtValue.CStatus in (0, 1):
                            items[f"instance{i}"] = rows[i].FmtValue.doubleValue
            values[name] = items
        return values


def resource_exhaustion_events(since: datetime) -> int | None:
    """Count of System-log event 2004 (Resource-Exhaustion-Detector) since a time (C5, A1)."""
    stamp = since.strftime("%Y-%m-%dT%H:%M:%S")
    script = (
        "$f=@{LogName='System';ProviderName='Microsoft-Windows-Resource-Exhaustion-Detector';"
        f"Id=2004;StartTime=[datetime]'{stamp}'}};"
        "@(Get-WinEvent -FilterHashtable $f -ErrorAction SilentlyContinue).Count"
    )
    try:
        return int(run(["powershell", "-NoProfile", "-Command", script]).strip())
    except RuntimeError, ValueError:
        return None


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def seconds_since_input() -> float:
    """Seconds since the last keyboard or mouse input in this session."""
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
    return float((ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000


GIN_LINE = re.compile(
    r"\[GIN\] (\d{4}/\d\d/\d\d) - (\d\d:\d\d:\d\d) \|.*?\| *(GET|POST|DELETE|HEAD) +\"([^\"]+)\""
)


def ollama_foreign_requests(
    began: datetime, ended: datetime, mine_generate: bool
) -> dict[str, int]:
    """Ollama requests in a time window that this script did not send (from its server log).

    This script sends only POST /api/generate (in B, C and D) and GET /api/ps, /api/tags and
    /api/version. Any other POST, or any POST /api/generate during an A run, is another client.
    """
    log = Path(os.environ.get("LOCALAPPDATA", "")) / "Ollama" / "server.log"
    found: dict[str, int] = {}
    try:
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {"server_log_unreadable": 1}
    for line in lines[-20000:]:
        match = GIN_LINE.search(line)
        if not match:
            continue
        stamp = datetime.strptime(f"{match.group(1)} {match.group(2)}", "%Y/%m/%d %H:%M:%S")
        if not began.replace(microsecond=0) <= stamp <= ended:
            continue
        method, path = match.group(3), match.group(4)
        if method != "POST" or (path == "/api/generate" and mine_generate):
            continue
        found[f"{method} {path}"] = found.get(f"{method} {path}", 0) + 1
    return found


def process_counts() -> dict[str, int]:
    names = [
        line.split('","')[0].strip('"')
        for line in run(["tasklist", "/fo", "csv", "/nh"]).splitlines()
        if line.strip()
    ]
    counts = {cat: sum(1 for n in names if rx.match(n)) for cat, rx in CATEGORIES.items()}
    counts["processes_total"] = len(names)
    return counts


# ---------------------------------------------------------------- HTTP helpers


def http_json(
    url: str, body: Any = None, timeout: float = 30, headers: dict[str, str] | None = None
) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers=headers or {})  # noqa: S310
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return response.status, json.loads(response.read() or b"null")
    except urllib.error.HTTPError as error:
        with error:
            raw = error.read()
        try:
            return error.code, json.loads(raw)
        except ValueError:
            return error.code, None


def ollama_ps() -> list[dict[str, Any]]:
    _, body = http_json(OLLAMA + "/api/ps", timeout=10)
    return [
        {
            "name": m.get("name"),
            "size_bytes": m.get("size"),
            "size_vram_bytes": m.get("size_vram"),
            "gpu_share": round(m["size_vram"] / m["size"], 3) if m.get("size") else None,
            "context_length": m.get("context_length"),
        }
        for m in (body or {}).get("models", [])
    ]


def ollama_load(model: str) -> dict[str, Any]:
    began = time.perf_counter()
    status, body = http_json(
        OLLAMA + "/api/generate",
        {"model": model, "keep_alive": "30m", "options": {"num_ctx": NUM_CTX}},
        timeout=300,
    )
    return {
        "status": status,
        "ok": status == 200,
        "seconds": round(time.perf_counter() - began, 2),
        "load_duration_s": round((body or {}).get("load_duration", 0) / 1e9, 2),
    }


def ollama_unload(model: str) -> int:
    status, _ = http_json(OLLAMA + "/api/generate", {"model": model, "keep_alive": 0}, timeout=60)
    return status


# ---------------------------------------------------------------- Redis (RESP over loopback)


class Resp:
    def __init__(self, port: int, password: str) -> None:
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.file = self.sock.makefile("rb")
        if self.command("AUTH", password) != "OK":
            raise RuntimeError("Redis AUTH failed")

    def command(self, *parts: str) -> Any:
        out = f"*{len(parts)}\r\n".encode()
        for part in parts:
            raw = part.encode()
            out += f"${len(raw)}\r\n".encode() + raw + b"\r\n"
        self.sock.sendall(out)
        line = self.file.readline().rstrip(b"\r\n")
        kind, rest = line[:1], line[1:].decode()
        if kind == b"+":
            return rest
        if kind == b":":
            return int(rest)
        if kind == b"-":
            raise RuntimeError("Redis error reply")  # the text could name a key; not echoed
        raise RuntimeError("unexpected Redis reply type")

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self.file.close()
            self.sock.close()


# ---------------------------------------------------------------- the stack


@dataclass
class Stack:
    name: str = field(default_factory=lambda: f"dwp217{secrets.token_hex(4)}")
    redis_password: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    database_password: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    owner_password: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    api_port: int = field(default_factory=free_port)
    redis_port: int = field(default_factory=free_port)
    postgres_port: int = field(default_factory=free_port)
    worker_metrics_port: int = field(default_factory=free_port)

    def env(self) -> dict[str, str]:
        hashes = {PROJECT_ID: hashlib.sha256(self.token.encode()).hexdigest()}
        base = {k: v for k, v in os.environ.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
        return base | {
            "DRIFTWATCH_REDIS_PASSWORD": self.redis_password,
            "DRIFTWATCH_DATABASE_PASSWORD": self.database_password,
            "DRIFTWATCH_DATABASE_OWNER_PASSWORD": self.owner_password,
            "DRIFTWATCH_PROJECT_TOKEN_HASHES": json.dumps(hashes),
            "DW_RATE_LIMIT_EVENTS_PER_SECOND": "1000000",
            "DW_API_PORT": str(self.api_port),
            "DW_REDIS_PORT": str(self.redis_port),
            "DW_POSTGRES_PORT": str(self.postgres_port),
            "DW_WORKER_METRICS_PORT": str(self.worker_metrics_port),
        }

    def compose(self, *args: str, timeout: float = 300) -> str:
        docker = shutil.which("docker")
        if docker is None:
            raise RuntimeError("docker is not on PATH")
        result = subprocess.run(
            [docker, "compose", "--project-name", self.name, *args],
            cwd=ROOT,
            env=self.env(),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if result.returncode != 0:
            # Compose's stderr does not hold the passwords (they travel by environment), but
            # it is not saved anyway: only the step name is reported.
            raise RuntimeError(f"compose {args[0]} failed with exit {result.returncode}")
        return result.stdout

    def up(self) -> None:
        self.compose("up", "--detach", "--wait", "--no-build")

    def down(self) -> None:
        with contextlib.suppress(Exception):
            self.compose("down", "--volumes", "--remove-orphans", "--timeout", "5", timeout=120)

    def leftovers(self) -> dict[str, int]:
        label = f"label=com.docker.compose.project={self.name}"
        containers = run(["docker", "ps", "-a", "-q", "--filter", label]).split()
        volumes = run(["docker", "volume", "ls", "-q", "--filter", label]).split()
        return {"containers": len(containers), "volumes": len(volumes)}

    def reconcile_env(self) -> dict[str, str]:
        base = {k: v for k, v in os.environ.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
        return base | {
            "DRIFTWATCH_REDIS_HOST": "127.0.0.1",
            "DRIFTWATCH_REDIS_PORT": str(self.redis_port),
            "DRIFTWATCH_REDIS_PASSWORD": self.redis_password,
            "DRIFTWATCH_DATABASE_HOST": "127.0.0.1",
            "DRIFTWATCH_DATABASE_PORT": str(self.postgres_port),
            "DRIFTWATCH_DATABASE_PASSWORD": self.database_password,
        }


# ---------------------------------------------------------------- samplers


class Samplers:
    """Every 1 s series of procedure section 5 step 3, with this process's timestamps."""

    def __init__(self, stack: Stack, abort: threading.Event, reasons: list[str]) -> None:
        self.stack = stack
        self.abort = abort
        self.reasons = reasons
        self.stop = threading.Event()
        self.t0 = time.monotonic()
        self.host: list[dict[str, Any]] = []
        self.guard: list[tuple[float, float]] = []
        self.gpu: list[dict[str, Any]] = []
        self.vm: list[dict[str, Any]] = []
        self.docker: list[dict[str, Any]] = []
        self.readyz: list[dict[str, Any]] = []
        self.heartbeat_max_late_s = 0.0
        self.pdh = Pdh()
        self.threads: list[threading.Thread] = []
        self.procs: list[subprocess.Popen[str]] = []
        self.gpu_fields = gpu_fields()

    def t(self) -> float:
        return round(time.monotonic() - self.t0, 2)

    def start(self) -> None:
        for target in (self._host, self._guard, self._docker, self._readyz, self._heartbeat):
            thread = threading.Thread(target=target, daemon=True)
            thread.start()
            self.threads.append(thread)
        self._stream(
            [
                "nvidia-smi",
                f"--query-gpu={','.join(self.gpu_fields)}",
                "--format=csv,noheader,nounits",
                "-lms",
                "1000",
            ],
            self._gpu_line,
        )
        script = (
            "while :; do awk '/^(MemTotal|MemAvailable|SwapTotal|SwapFree):/{printf \"%s \", $2}' "
            "/proc/meminfo; awk '/^oom_kill /{print $2}' /proc/vmstat; sleep 1; done"
        )
        self._stream(["wsl", "-d", "docker-desktop", "-e", "sh", "-c", script], self._vm_line)

    def _stream(self, cmd: list[str], handle: Any) -> None:
        exe = shutil.which(cmd[0])
        if exe is None:
            return
        proc = subprocess.Popen(
            [exe, *cmd[1:]], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
        )
        self.procs.append(proc)

        def reader() -> None:
            for line in proc.stdout or ():
                if self.stop.is_set():
                    break
                with contextlib.suppress(ValueError, IndexError):
                    handle(line.strip())

        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        self.threads.append(thread)

    def _gpu_line(self, line: str) -> None:
        parts = [p.strip() for p in line.split(",")]
        row: dict[str, Any] = {"t": self.t()}
        for name, value in zip(self.gpu_fields, parts, strict=True):
            short = GPU_NAMES.get(name, name.split(".")[-1])
            row[short] = float(value) if re.fullmatch(r"[\d.]+", value) else value
        self.gpu.append(row)

    def _vm_line(self, line: str) -> None:
        total, available, swap_total, swap_free, oom = (int(x) for x in line.split())
        self.vm.append(
            {
                "t": self.t(),
                "mem_total_kib": total,
                "mem_available_kib": available,
                "swap_used_kib": swap_total - swap_free,
                "oom_kill": oom,
            }
        )

    def _host(self) -> None:
        while not self.stop.wait(1.0):
            self.host.append({"t": self.t()} | self.pdh.sample())

    def _guard(self) -> None:
        while not self.stop.wait(0.5):
            mb = available_mb()
            self.guard.append((self.t(), round(mb, 1)))
            if mb < AVAILABLE_ABORT_MB and not self.abort.is_set():
                self.reasons.append(f"available memory {mb:.0f} MB < {AVAILABLE_ABORT_MB} MB")
                self.abort.set()

    def _heartbeat(self) -> None:
        while not self.stop.is_set():
            began = time.monotonic()
            time.sleep(0.5)
            late = time.monotonic() - began - 0.5
            self.heartbeat_max_late_s = max(self.heartbeat_max_late_s, late)
            if late > HEARTBEAT_ABORT_S and not self.abort.is_set():
                self.reasons.append(f"heartbeat {late:.1f} s late")
                self.abort.set()

    def _docker(self) -> None:
        prefix = self.stack.name + "-"
        while not self.stop.is_set():
            with contextlib.suppress(Exception):
                ids = run(
                    [
                        "docker",
                        "ps",
                        "-q",
                        "--filter",
                        f"label=com.docker.compose.project={self.stack.name}",
                    ]
                ).split()
                if ids:
                    out = run(["docker", "stats", "--no-stream", "--format", "{{json .}}", *ids])
                    t = self.t()
                    for line in out.splitlines():
                        s = json.loads(line)
                        service = s["Name"].removeprefix(prefix)
                        self.docker.append(
                            {
                                "t": t,
                                "service": service,
                                "mem_mib": to_mib(s["MemUsage"].split("/")[0]),
                                "cpu_pct": float(s["CPUPerc"].rstrip("%") or 0),
                            }
                        )
            self.stop.wait(1.0)

    def _readyz(self) -> None:
        url = f"http://127.0.0.1:{self.stack.api_port}/readyz"
        while not self.stop.wait(1.0):
            began = time.perf_counter()
            try:
                status, body = http_json(url, timeout=5)
                state = (body or {}).get("state")
            except OSError, ValueError:
                status, state = None, "no_answer"
            self.readyz.append(
                {
                    "t": self.t(),
                    "status": status,
                    "state": state,
                    "ms": round((time.perf_counter() - began) * 1000, 1),
                }
            )

    def finish(self) -> None:
        self.stop.set()
        for proc in self.procs:
            with contextlib.suppress(Exception):
                proc.terminate()
                proc.wait(10)
        for thread in self.threads:
            thread.join(timeout=15)


GPU_NAMES = {
    "memory.used": "vram_mib",
    "utilization.gpu": "util_pct",
    "temperature.gpu": "temp_c",
    "clocks.sm": "sm_mhz",
}


def gpu_fields() -> list[str]:
    base = ["memory.used", "utilization.gpu", "temperature.gpu", "clocks.sm"]
    for family in ("clocks_event_reasons", "clocks_throttle_reasons"):
        extra = [f"{family}.hw_thermal_slowdown", f"{family}.sw_thermal_slowdown"]
        with contextlib.suppress(RuntimeError):
            run(["nvidia-smi", f"--query-gpu={','.join(extra)}", "--format=csv,noheader"])
            return base + extra
    return base


def gpu_temperature() -> float | None:
    with contextlib.suppress(Exception):
        return float(
            run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"])
        )
    return None


def to_mib(text: str) -> float:
    match = re.fullmatch(r"\s*([\d.]+)\s*([KMGT]?i?B)\s*", text)
    if not match:
        return float("nan")
    factor = {"B": 2**-20, "KiB": 2**-10, "kB": 2**-10, "MiB": 1, "MB": 1, "GiB": 1024, "GB": 1024}
    return round(float(match.group(1)) * factor.get(match.group(2), 1), 1)


# ---------------------------------------------------------------- load and generation


def make_event() -> str:
    moment = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
    return json.dumps(
        {
            "event_id": str(uuid.uuid4()),
            "schema_version": "1.0",
            "event_type": "request",
            "occurred_at": moment,
            "project_id": PROJECT_ID,
            "request_id": "req-p2-17",
            "environment": "development",
            "operation": "chat.answer",
            "status": "success",
        },
        separators=(",", ":"),
    )


class Senders:
    def __init__(self, stack: Stack, abort: threading.Event) -> None:
        self.url = f"http://127.0.0.1:{stack.api_port}/v1/events/batch"
        self.token = stack.token
        self.abort = abort
        self.lock = threading.Lock()
        self.accepted = 0
        self.rejected = 0
        self.failed_batches = 0
        self.latencies_ms: list[float] = []
        # Each accepted batch: seconds since the first one began, milliseconds, events queued.
        self.batches: list[tuple[float, float, int]] = []
        self.began: float | None = None
        self.statuses: dict[str, int] = {}
        self.retries = 0
        self.network_errors = 0

    def _batch(self, body: bytes) -> None:
        began = time.perf_counter()
        with self.lock:
            first = self.began = began if self.began is None else self.began
        for attempt in range(10):
            request = urllib.request.Request(  # noqa: S310
                self.url,
                data=body,
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/x-ndjson",
                },
            )
            retry_after = 1.0
            try:
                with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
                    status, reply = response.status, json.loads(response.read())
            except urllib.error.HTTPError as error:
                with error:
                    status, reply = error.code, None
                    retry_after = float(error.headers.get("Retry-After") or 1)
            except OSError:
                status, reply = None, None
            with self.lock:
                key = str(status) if status is not None else "network_error"
                self.statuses[key] = self.statuses.get(key, 0) + 1
                if status is None:
                    self.network_errors += 1
            if status == 202 and reply is not None:
                queued = sum(1 for r in reply.get("results", []) if r.get("state") == "queued")
                with self.lock:
                    self.accepted += queued
                    self.rejected += len(reply.get("results", [])) - queued
                    took_ms = (time.perf_counter() - began) * 1000
                    self.latencies_ms.append(took_ms)
                    self.batches.append((round(began - first, 4), round(took_ms, 2), queued))
                return
            if status not in (None, 429, 503) or attempt == 9 or self.abort.is_set():
                break
            with self.lock:
                self.retries += 1
            time.sleep(retry_after)
        with self.lock:
            self.failed_batches += 1

    def run(self, events: list[str], clients: int = 4, batch: int = 50) -> tuple[float, float]:
        bodies = [
            ("\n".join(events[i : i + batch]) + "\n").encode() for i in range(0, len(events), batch)
        ]
        shares = [bodies[i::clients] for i in range(clients)]

        def client(share: list[bytes]) -> None:
            for body in share:
                if self.abort.is_set():
                    return
                self._batch(body)

        threads = [threading.Thread(target=client, args=(s,)) for s in shares]
        began = time.perf_counter()
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return began, time.perf_counter()


class Generator:
    """Back-to-back generation with the one fixed prompt. Keeps timings and counts only."""

    def __init__(self, model: str) -> None:
        self.model = model
        self.stop = threading.Event()
        self.records: list[dict[str, Any]] = []
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self) -> None:
        body = {
            "model": self.model,
            "prompt": PROMPT,
            "stream": False,
            "keep_alive": "30m",
            "options": {"num_ctx": NUM_CTX, "num_predict": 64, "temperature": 0, "seed": 42},
        }
        while not self.stop.is_set():
            began = time.perf_counter()
            try:
                status, reply = http_json(OLLAMA + "/api/generate", body, timeout=120)
            except OSError:
                status, reply = None, None
            reply = reply or {}
            reply.pop("response", None)  # the model's text: dropped, never stored
            reply.pop("context", None)
            eval_s = reply.get("eval_duration", 0) / 1e9
            self.records.append(
                {
                    "status": status,
                    "wall_s": round(time.perf_counter() - began, 3),
                    "load_duration_s": round(reply.get("load_duration", 0) / 1e9, 3),
                    "prompt_eval_count": reply.get("prompt_eval_count"),
                    "prompt_eval_duration_s": round(reply.get("prompt_eval_duration", 0) / 1e9, 3),
                    "eval_count": reply.get("eval_count"),
                    "eval_duration_s": round(eval_s, 3),
                    "tokens_per_s": round(reply["eval_count"] / eval_s, 1)
                    if reply.get("eval_count") and eval_s
                    else None,
                    "total_duration_s": round(reply.get("total_duration", 0) / 1e9, 3),
                }
            )
            if status != 200:
                self.stop.wait(1.0)

    def start(self) -> None:
        self.thread.start()

    def finish(self) -> None:
        self.stop.set()
        self.thread.join(timeout=150)


# ---------------------------------------------------------------- one run


def series_stats(values: list[float]) -> dict[str, float | None]:
    # Non-numbers (for example nvidia-smi's "[N/A]") are not figures and are skipped.
    clean = [v for v in values if isinstance(v, int | float) and v == v]
    if not clean:
        return {"min": None, "median": None, "max": None}
    return {
        "min": round(min(clean), 1),
        "median": round(statistics.median(clean), 1),
        "max": round(max(clean), 1),
    }


def window(rows: list[dict[str, Any]], key: str, lo: float, hi: float) -> list[float]:
    return [r[key] for r in rows if lo <= r["t"] <= hi and r.get(key) is not None]


def summed(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    return [{"t": r["t"], key: sum(r[key].values()) / 2**20} for r in rows if r.get(key)]


def run_once(
    number: int,
    condition: str,
    note: str,
    events_n: int,
    idle_s: float,
    out_dir: Path,
    dry: bool,
    repeat: bool = False,
) -> dict[str, Any]:
    kind = "fixture" if condition == "A" else "live-model"
    model = MODELS.get(condition)
    record: dict[str, Any] = {
        "evidence_kind": kind,
        "machine": "home",
        "procedure": "docs/phase-2/P2-17-PROCEDURE.md",
        "run": number,
        "condition": condition,
        "note": "dry run, not a measurement" if dry else note,
        "repeat_of_invalid_run": number if repeat else None,
        "model": model,
        "workload": {
            "events": events_n,
            "clients": 4,
            "batch": 50,
            "workers": 1,
            "rate_limit_events_per_s": 1_000_000,
            "idle_window_s": idle_s,
        },
        "started": now_iso(),
    }
    print(f"run {number} {condition}: start {record['started']}", flush=True)

    # Pre-run checks (procedure section 5 step 1). A failure means "not started", not a run.
    power = power_state()
    counts = process_counts()
    others = run(["docker", "ps", "-q"]).split()
    loaded = ollama_ps()
    problems = []
    if not power["on_mains"]:
        problems.append("not on mains power")
    if counts["browser"]:
        problems.append(f"{counts['browser']} browser processes running")
    if counts["windows_update"]:
        problems.append("a Windows Update worker is running")
    if others:
        problems.append(f"{len(others)} other containers running")
    if loaded:
        problems.append(f"{len(loaded)} model(s) already loaded")
    record["pre_run"] = {
        "power": power,
        "process_counts": counts,
        "other_containers": len(others),
        "models_loaded": len(loaded),
        "available_mb": round(available_mb()),
        "gpu_temperature_c": gpu_temperature(),
    }
    if problems:
        record |= {"started_run": False, "not_started_reasons": problems}
        print(f"run {number}: NOT STARTED: {problems}", flush=True)
        return record

    run_began = datetime.now()
    run_began_mono = time.monotonic()
    stack = Stack()
    abort = threading.Event()
    reasons: list[str] = []
    samplers = Samplers(stack, abort, reasons)
    record["counters_missing"] = samplers.pdh.missing
    record["gpu_fields"] = samplers.gpu_fields
    phases: dict[str, float] = {}
    generator: Generator | None = None
    senders: Senders | None = None
    failure: str | None = None
    try:
        samplers.start()
        phases["stack_up_begin"] = samplers.t()
        stack.up()
        phases["stack_up_done"] = samplers.t()
        if model:
            record["model_load"] = ollama_load(model)
            record["ollama_ps_after_load"] = ollama_ps()
            phases["model_loaded"] = samplers.t()
        phases["idle_begin"] = samplers.t()
        abort.wait(idle_s)
        phases["idle_end"] = samplers.t()
        events = [make_event() for _ in range(events_n)]
        senders = Senders(stack, abort)
        if model and condition in ("C", "D"):
            generator = Generator(model)
            generator.start()
        phases["load_begin"] = samplers.t()
        began, ended = senders.run(events)
        phases["last_accept"] = samplers.t()
        record["accept_seconds"] = round(ended - began, 2)
        resp = Resp(stack.redis_port, stack.redis_password)
        drain_began = time.monotonic()
        try:
            while not abort.is_set():
                if resp.command("XLEN", STREAM_EVENTS) == 0:
                    break
                if time.monotonic() - drain_began > DRAIN_TIMEOUT_S:
                    failure = "drain timeout"
                    break
                time.sleep(0.25)
        finally:
            resp.close()
        phases["drained"] = samplers.t()
        record["drain_seconds"] = round(time.monotonic() - drain_began, 2)
    except Exception as error:
        failure = f"{type(error).__name__}: {error}"
    except BaseException:
        # Ctrl+C or similar: leave nothing behind, then stop.
        stack.down()
        raise
    finally:
        if generator:
            generator.finish()
        if model:
            with contextlib.suppress(Exception):
                record["ollama_ps_at_end"] = ollama_ps()
        samplers.finish()
        if model:
            with contextlib.suppress(Exception):
                record["model_unload_status"] = ollama_unload(model)

    # Correctness, before the stack goes away.
    with contextlib.suppress(Exception):
        out = subprocess.run(
            [shutil.which("uv") or "uv", "run", "--locked", "python", "scripts/reconcile.py"],
            cwd=ROOT,
            env=stack.reconcile_env(),
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        record["reconcile"] = {"exit": out.returncode, "counts": json.loads(out.stdout)}
    with contextlib.suppress(Exception):
        record["rows"] = int(
            stack.compose(
                "exec",
                "-T",
                "postgres",
                "psql",
                "-U",
                "driftwatch",
                "-d",
                "driftwatch",
                "-At",
                "-c",
                "SELECT count(*) FROM request_observations",
            ).strip()
        )
    with contextlib.suppress(Exception):
        ids = stack.compose("ps", "-a", "-q").split()
        info = run(
            [
                "docker",
                "inspect",
                "--format",
                "{{.Name}} {{.RestartCount}} {{.State.OOMKilled}}",
                *ids,
            ]
        ).split("\n")
        record["containers"] = [
            {
                "service": line.split()[0].lstrip("/").removeprefix(stack.name + "-"),
                "restarts": int(line.split()[1]),
                "oom_killed": line.split()[2] == "true",
            }
            for line in info
            if line.strip()
        ]
    with contextlib.suppress(Exception):
        logs = stack.compose("logs", "--no-color", "api", "worker")
        record["error_log_lines"] = len(re.findall(r'"level":\s*"(error|critical)"', logs))
        del logs
    stack.down()
    record["leftovers_after_down"] = stack.leftovers()
    record["ended"] = now_iso()

    # Post-run validity (procedure section 8).
    power_end = power_state()
    counts_end = process_counts()
    invalid: list[str] = []
    if failure:
        invalid.append(f"procedure failure: {failure}")
    if (
        not power_end["on_mains"]
        or power_end["plan_guid"] != power["plan_guid"]
        or (power_end["power_mode_overlay_guid"] != power["power_mode_overlay_guid"])
    ):
        invalid.append("power state changed")
    idle_input_s = seconds_since_input()
    if idle_input_s < time.monotonic() - run_began_mono:
        invalid.append("keyboard or mouse input during the run")
    if counts_end["browser"]:
        invalid.append(f"{counts_end['browser']} browser processes at the end of the run")
    if counts_end["windows_update"]:
        invalid.append("a Windows Update worker appeared")
    foreign = ollama_foreign_requests(run_began, datetime.now(), mine_generate=bool(model))
    record["ollama_foreign_requests"] = foreign
    if foreign:
        invalid.append(f"another client used Ollama during the run: {foreign}")
    ps_end = record.get("ollama_ps_at_end", []) if model else ollama_ps()
    strangers = [m for m in ps_end if m["name"] != model or m["context_length"] != NUM_CTX]
    if strangers:
        invalid.append(f"{len(strangers)} model(s) loaded by another client at the end of the run")
    av_cpu_s = sum((r.get("antivirus_cpu_pct") or 0) / 100 for r in samplers.host)
    if av_cpu_s > ANTIVIRUS_INVALID_CPU_S:
        invalid.append(f"antivirus used {av_cpu_s:.0f} CPU-seconds")
    passive = [v for r in samplers.host for v in r.get("thermal_passive_limit_pct", {}).values()]
    cpu_throttled = bool(passive) and min(passive) < 100
    gpu_throttled = any(
        str(r.get("hw_thermal_slowdown", "")).startswith("Active")
        or str(r.get("sw_thermal_slowdown", "")).startswith("Active")
        for r in samplers.gpu
    )
    if cpu_throttled or gpu_throttled:
        invalid.append("throttling detected")
    record["seconds_since_last_input_at_end"] = round(idle_input_s, 1)
    record["resource_exhaustion_events"] = resource_exhaustion_events(run_began)
    record["post_run"] = {
        "power": power_end,
        "process_counts": counts_end,
        "antivirus_cpu_seconds": round(av_cpu_s, 1),
    }
    record["throttling"] = {
        "cpu": "not detectable by this method" if not passive else cpu_throttled,
        "gpu": gpu_throttled,
    }
    record["aborted"] = bool(reasons)
    record["abort_reasons"] = reasons
    record["valid"] = not invalid and not reasons
    record["invalid_reasons"] = invalid
    record["phases_s"] = phases

    # Raw series.
    stem = out_dir / f"run-{number:02d}{'r' if repeat else ''}-{condition}"
    header = {
        "evidence_kind": kind,
        "machine": "home",
        "run": number,
        "condition": condition,
        "note": record["note"],
        "repeat_of_invalid_run": record["repeat_of_invalid_run"],
    }
    write_jsonl(stem.with_name(stem.name + "-host.jsonl"), header, samplers.host)
    write_jsonl(
        stem.with_name(stem.name + "-guard.jsonl"),
        header,
        [{"t": t, "available_mb": v} for t, v in samplers.guard],
    )
    write_jsonl(stem.with_name(stem.name + "-gpu.jsonl"), header, samplers.gpu)
    write_jsonl(stem.with_name(stem.name + "-vm.jsonl"), header, samplers.vm)
    write_jsonl(stem.with_name(stem.name + "-docker.jsonl"), header, samplers.docker)
    write_jsonl(stem.with_name(stem.name + "-readyz.jsonl"), header, samplers.readyz)
    if generator:
        write_jsonl(stem.with_name(stem.name + "-gen.jsonl"), header, generator.records)
    # A first copy of the record, so a fault in the summary below cannot lose the run.
    record["started_run"] = True
    stem.with_suffix(".json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    # Figures (procedure section 6).
    lo, hi = phases.get("stack_up_begin", 0), phases.get("drained", samplers.t())
    s_lo, s_hi = phases.get("idle_end", 0) - 60, phases.get("idle_end", 0)
    h = samplers.host
    if senders:
        record["ingestion"] = {
            "accepted": senders.accepted,
            "rejected": senders.rejected,
            "failed_batches": senders.failed_batches,
            "accepted_events_per_s": round(events_n / record["accept_seconds"], 1)
            if record.get("accept_seconds")
            else None,
            "batch_latency_ms": percentiles(senders.latencies_ms),
            "batches": senders.batches,
            "http_status_counts": senders.statuses,
            "retries": senders.retries,
            "status_5xx": sum(n for k, n in senders.statuses.items() if k.startswith("5")),
            "status_429": senders.statuses.get("429", 0),
        }
    ready_window = [r for r in samplers.readyz if phases.get("stack_up_done", 1e9) <= r["t"] <= hi]
    record["readiness"] = {
        "samples": len(ready_window),
        "not_ready_samples": sum(
            1 for r in ready_window if r["state"] != "ready" or r["ms"] > 5000
        ),
        "states_seen": sorted({str(r["state"]) for r in ready_window}),
    }
    commit_pct = [
        100 * r["committed_bytes"] / r["commit_limit_bytes"]
        for r in h
        if r.get("committed_bytes") and r.get("commit_limit_bytes") and lo <= r["t"] <= hi
    ]
    record["host"] = {
        "available_mb_guard": series_stats([v for t, v in samplers.guard if lo <= t <= hi]),
        "available_mb_steady": series_stats(window(h, "available_mb", s_lo, s_hi))["median"],
        "available_mb_lowest": series_stats(window(h, "available_mb", lo, hi))["min"],
        "free_mb_steady": series_stats(
            [v / 2**20 for v in window(h, "free_zero_bytes", s_lo, s_hi)]
        )["median"],
        "free_mb_lowest": series_stats([v / 2**20 for v in window(h, "free_zero_bytes", lo, hi)])[
            "min"
        ],
        "commit_pct_peak": round(max(commit_pct), 1) if commit_pct else None,
        "commit_gb_peak": round(max(window(h, "committed_bytes", lo, hi), default=0) / 2**30, 2),
        "commit_limit_gb": round(
            max(window(h, "commit_limit_bytes", lo, hi), default=0) / 2**30, 2
        ),
        "pages_per_s": series_stats(window(h, "pages_per_s", lo, hi)),
        "pagefile_usage_pct_peak": series_stats(window(h, "pagefile_usage_pct", lo, hi))["max"],
        "cpu_pct_steady": series_stats(window(h, "cpu_pct", s_lo, s_hi))["median"],
        "cpu_pct_load": series_stats(window(h, "cpu_pct", phases.get("load_begin", 0), hi)),
        "cpu_performance_pct": series_stats(window(h, "cpu_performance_pct", lo, hi)),
        "thermal_passive_limit_pct_lowest": min(passive) if passive else None,
        "heartbeat_max_late_s": round(samplers.heartbeat_max_late_s, 2),
    }
    vm = samplers.vm
    record["wsl_vm"] = {
        "vmmem_working_set_mb_steady": series_stats(
            [v / 2**20 for v in window(h, "vmmem_working_set", s_lo, s_hi)]
        )["median"],
        "vmmem_working_set_mb_peak": series_stats(
            [v / 2**20 for v in window(h, "vmmem_working_set", lo, hi)]
        )["max"],
        "vmmem_private_mb_peak": series_stats(
            [v / 2**20 for v in window(h, "vmmem_private", lo, hi)]
        )["max"],
        "mem_total_mib": round(vm[0]["mem_total_kib"] / 1024) if vm else None,
        "mem_available_mib_steady": series_stats(
            [v / 1024 for v in window(vm, "mem_available_kib", s_lo, s_hi)]
        )["median"],
        "mem_available_mib_lowest": series_stats(
            [v / 1024 for v in window(vm, "mem_available_kib", lo, hi)]
        )["min"],
        "swap_used_mib_peak": series_stats([v / 1024 for v in window(vm, "swap_used_kib", lo, hi)])[
            "max"
        ],
        "oom_kill_delta": (vm[-1]["oom_kill"] - vm[0]["oom_kill"]) if vm else None,
    }
    record["containers_memory"] = {
        svc: {
            "mem_mib_steady": series_stats(
                [
                    d["mem_mib"]
                    for d in samplers.docker
                    if d["service"] == svc and s_lo <= d["t"] <= s_hi
                ]
            )["median"],
            "mem_mib_peak": series_stats(
                [d["mem_mib"] for d in samplers.docker if d["service"] == svc]
            )["max"],
            "cpu_pct_peak": series_stats(
                [d["cpu_pct"] for d in samplers.docker if d["service"] == svc]
            )["max"],
        }
        for svc in sorted({d["service"] for d in samplers.docker})
    }
    ollama_ws = summed(h, "ollama_working_set")
    ollama_pv = summed(h, "ollama_private")
    record["model_resources"] = {
        "ollama_working_set_mb_steady": series_stats(
            window(ollama_ws, "ollama_working_set", s_lo, s_hi)
        )["median"],
        "ollama_working_set_mb_peak": series_stats(window(ollama_ws, "ollama_working_set", lo, hi))[
            "max"
        ],
        "ollama_private_mb_peak": series_stats(window(ollama_pv, "ollama_private", lo, hi))["max"],
        "vram_mib_steady": series_stats(window(samplers.gpu, "vram_mib", s_lo, s_hi))["median"],
        "vram_mib_peak": series_stats(window(samplers.gpu, "vram_mib", lo, hi))["max"],
        "gpu_util_pct_load": series_stats(
            window(samplers.gpu, "util_pct", phases.get("load_begin", 0), hi)
        ),
        "gpu_temperature_c_peak": series_stats(window(samplers.gpu, "temp_c", lo, hi))["max"],
    }
    if generator:
        ok = [r for r in generator.records if r["status"] == 200]
        record["generation"] = {
            "requests": len(generator.records),
            "failed": len(generator.records) - len(ok),
            "tokens_generated": sum(r["eval_count"] or 0 for r in ok),
            "tokens_per_s_median": series_stats([r["tokens_per_s"] for r in ok])["median"],
            "max_load_duration_s_after_first": max(
                (r["load_duration_s"] for r in ok[1:]), default=None
            ),
        }

    record["started_run"] = True
    (stem.with_suffix(".json")).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(
        f"run {number} {condition}: valid={record['valid']} aborted={record['aborted']} "
        f"accepted={record.get('ingestion', {}).get('accepted')} rows={record.get('rows')} "
        f"eps={record.get('ingestion', {}).get('accepted_events_per_s')} "
        f"drain={record.get('drain_seconds')} "
        f"avail_low={record['host']['available_mb_lowest']} invalid={invalid} abort={reasons}",
        flush=True,
    )
    return record


def write_jsonl(path: Path, header: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps({"header": header}) + "\n")
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def cool_down(start_temp: float | None) -> float:
    began = time.monotonic()
    time.sleep(COOL_DOWN_S)
    while time.monotonic() - began < COOL_DOWN_MAX_S:
        temp = gpu_temperature()
        if start_temp is None or temp is None or temp <= start_temp + 5:
            break
        time.sleep(10)
    return round(time.monotonic() - began, 1)


def sequence_record(out_dir: Path, stage: str) -> dict[str, Any]:
    info = run(["docker", "info", "--format", "{{.NCPU}} {{.MemTotal}} {{.ServerVersion}}"]).split()
    record: dict[str, Any] = {
        "stage": stage,
        "time": now_iso(),
        "docker_version": run(
            ["docker", "version", "--format", "{{.Client.Version}} / {{.Server.Version}}"]
        ).strip(),
        "compose_version": run(["docker", "compose", "version", "--short"]).strip(),
        "docker_info": {"cpus": int(info[0]), "memory_bytes": int(info[1]), "server": info[2]},
        "docker_system_df": run(["docker", "system", "df", "--format", "{{json .}}"]).splitlines(),
        "ollama_version": http_json(OLLAMA + "/api/version", timeout=10)[1],
        "models": [
            {
                "name": m["name"],
                "size_bytes": m["size"],
                "digest": m["digest"],
                "quantization": m["details"].get("quantization_level"),
            }
            for m in http_json(OLLAMA + "/api/tags", timeout=10)[1]["models"]
        ],
        "power": power_state(),
        "gpu_temperature_c": gpu_temperature(),
    }
    if stage == "start":
        probe = (
            "import urllib.request as u;"
            "r=u.urlopen('http://host.docker.internal:11434/api/version',timeout=10);"
            "print(r.status)"
        )
        with contextlib.suppress(Exception):
            record["docker_to_host_ollama_http"] = run(
                ["docker", "run", "--rm", "driftwatch-app:local", "python", "-c", probe]
            ).strip()
    target = out_dir / f"sequence-{stage}.json"
    if target.exists():  # a resumed sequence keeps the earlier record
        target = out_dir / f"sequence-{stage}-{datetime.now():%H%M%S}.json"
    target.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="one short condition-A run")
    parser.add_argument("--runs", type=int, nargs="*", help="run numbers from the sequence")
    parser.add_argument("--repeat", type=int, nargs="*", default=[], help="repeat invalid runs")
    parser.add_argument(
        "--record-sequence", choices=["both", "start", "end", "none"], default="both"
    )
    parser.add_argument("--no-cool-down", action="store_true", help="the caller cools down")
    args = parser.parse_args()

    if args.dry_run:
        out_dir = OUT / "dry-run"
        out_dir.mkdir(parents=True, exist_ok=True)
        sequence_record(out_dir, "start")
        record = run_once(99, "A", "", 1_000, 10, out_dir, dry=True)
        return 0 if record.get("started_run") else 1

    OUT.mkdir(parents=True, exist_ok=True)
    plan = [(n, c, note, False) for n, c, note in SEQUENCE if args.runs is None or n in args.runs]
    if args.runs is not None and not args.runs:
        plan = []
    plan += [(n, c, "repeat of an invalid run", True) for n, c, _ in SEQUENCE if n in args.repeat]
    start: dict[str, Any] = {}
    if args.record_sequence in ("both", "start"):
        start = sequence_record(OUT, "start")
    for index, (number, condition, note, repeat) in enumerate(plan):
        record = run_once(number, condition, note, 10_000, 120, OUT, dry=False, repeat=repeat)
        if not record.get("started_run"):
            print("sequence paused: a pre-run check failed; the owner decides", flush=True)
            return 3
        if index < len(plan) - 1 and not args.no_cool_down:
            seconds = cool_down(start.get("gpu_temperature_c"))
            print(f"cool-down {seconds} s", flush=True)
    if args.record_sequence in ("both", "end"):
        sequence_record(OUT, "end")
    return 0


if __name__ == "__main__":
    sys.exit(main())
