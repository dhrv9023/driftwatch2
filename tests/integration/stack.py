"""A throwaway Compose stack for one test session (ADR-0018 D23).

Standard library only. The project name is random, ports are free loopback ports, and the
passwords are made here and live only in this process's memory and the containers' environment.
``down -v`` removes the containers and volumes, whatever the outcome.
"""

import hashlib
import json
import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Self

ROOT = Path(__file__).parents[2]
PROJECT_ID = "sample-rag"
PROFILES = ("--profile", "sample", "--profile", "observe")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@dataclass
class Stack:
    services: tuple[str, ...] = ("redis", "postgres", "migrate", "api")
    appendfsync: str = "always"
    fsync_wait: str = "off"
    rate_limit: int = 500
    name: str = field(default_factory=lambda: f"dwtest{secrets.token_hex(4)}")
    redis_password: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    database_password: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    owner_password: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    api_port: int = field(default_factory=free_port)
    redis_port: int = field(default_factory=free_port)
    postgres_port: int = field(default_factory=free_port)
    worker_metrics_port: int = field(default_factory=free_port)
    detector_metrics_port: int = field(default_factory=free_port)
    sample_port: int = field(default_factory=free_port)
    jaeger_port: int = field(default_factory=free_port)
    otlp_port: int = field(default_factory=free_port)
    otel_health_port: int = field(default_factory=free_port)
    prometheus_port: int = field(default_factory=free_port)
    grafana_port: int = field(default_factory=free_port)
    # Project ids whose content may be captured, and DW_ names for the sample application.
    capture: tuple[str, ...] = ()
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def env(self) -> dict[str, str]:
        hashes = {PROJECT_ID: hashlib.sha256(self.token.encode()).hexdigest()}
        # Only what Compose and the client need; no DRIFTWATCH_ value from the caller leaks in.
        base = {k: v for k, v in os.environ.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
        return base | {
            "DRIFTWATCH_REDIS_PASSWORD": self.redis_password,
            "DRIFTWATCH_DATABASE_PASSWORD": self.database_password,
            "DRIFTWATCH_DATABASE_OWNER_PASSWORD": self.owner_password,
            "DRIFTWATCH_PROJECT_TOKEN_HASHES": json.dumps(hashes),
            "DW_REDIS_APPENDFSYNC": self.appendfsync,
            "DW_REDIS_FSYNC_WAIT": self.fsync_wait,
            "DW_RATE_LIMIT_EVENTS_PER_SECOND": str(self.rate_limit),
            "DW_API_PORT": str(self.api_port),
            "DW_REDIS_PORT": str(self.redis_port),
            "DW_POSTGRES_PORT": str(self.postgres_port),
            "DW_WORKER_METRICS_PORT": str(self.worker_metrics_port),
            "DW_DETECTOR_METRICS_PORT": str(self.detector_metrics_port),
            "DRIFTWATCH_SAMPLE_API_TOKEN": self.token,
            "DW_CAPTURE_ALLOWLIST": json.dumps(list(self.capture)),
            "DW_SAMPLE_PORT": str(self.sample_port),
            "DW_JAEGER_PORT": str(self.jaeger_port),
            "DW_OTLP_PORT": str(self.otlp_port),
            "DW_PROMETHEUS_PORT": str(self.prometheus_port),
            "DW_GRAFANA_PORT": str(self.grafana_port),
            "DW_OTEL_HEALTH_PORT": str(self.otel_health_port),
            **self.extra,
        }

    def settings_env(self) -> dict[str, str]:
        """Settings for code in this process that talks to the stack from the host."""
        return {
            "DRIFTWATCH_REDIS_HOST": "127.0.0.1",
            "DRIFTWATCH_REDIS_PORT": str(self.redis_port),
            "DRIFTWATCH_REDIS_PASSWORD": self.redis_password,
            "DRIFTWATCH_DATABASE_HOST": "127.0.0.1",
            "DRIFTWATCH_DATABASE_PORT": str(self.postgres_port),
            "DRIFTWATCH_DATABASE_PASSWORD": self.database_password,
        }

    def owner_env(self) -> dict[str, str]:
        """The same with the password of the role that owns the tables, as a migration has it."""
        return self.settings_env() | {"DRIFTWATCH_DATABASE_OWNER_PASSWORD": self.owner_password}

    def compose(self, *args: str, check: bool = True, timeout: float = 300) -> str:
        docker = shutil.which("docker")
        assert docker is not None, "docker is not on PATH"
        result = subprocess.run(  # noqa: S603 - fixed program, arguments from this module
            # A profile only makes its services known; ``up`` still names what to start.
            [docker, "compose", "--project-name", self.name, *PROFILES, *args],
            cwd=ROOT,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if check and result.returncode != 0:
            # stderr from Compose never holds the passwords: they are passed by environment.
            raise RuntimeError(f"compose {args[0]} failed: {result.stderr[-2000:]}")
        return result.stdout

    def up(self, *services: str) -> None:
        self.compose("up", "--detach", "--wait", "--no-build", *(services or self.services))

    def down(self) -> None:
        self.compose("down", "--volumes", "--remove-orphans", "--timeout", "5", check=False)

    def __enter__(self) -> Self:
        try:
            self.up()
        except BaseException:
            self.down()
            raise
        return self

    def __exit__(self, *exc: object) -> None:
        self.down()

    @property
    def api(self) -> str:
        return f"http://127.0.0.1:{self.api_port}"

    def get(self, path: str) -> tuple[int, Any]:
        try:
            with urllib.request.urlopen(self.api + path, timeout=5) as response:  # noqa: S310
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            with error:  # An HTTPError holds an open response; close it.
                return error.code, json.loads(error.read())

    def wait_for(self, path: str, state: str, timeout: float = 30) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if self.get(path)[1].get("state") == state:
                    return
            except OSError, ValueError:
                pass
            time.sleep(0.25)
        raise TimeoutError(f"{path} never reached {state}")

    def redis_cli(self, *args: str) -> str:
        """A Redis command in the container; the password goes by environment, not argument.

        The output is stripped, so a reply that ends in an empty value loses that value.
        """
        script = 'REDISCLI_AUTH="$DRIFTWATCH_REDIS_PASSWORD" exec redis-cli "$@"'
        return self.compose("exec", "-T", "redis", "sh", "-c", script, "redis-cli", *args).strip()

    def psql(self, sql: str) -> str:
        """As the owner of the tables, a superuser: an operator, not the application."""
        return self.compose(
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "driftwatch",
            "-d",
            "driftwatch",
            "-At",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            sql,
        ).strip()


class WorkerProcess:
    """A worker on the host, as a child process that a test can stop or that kills itself."""

    def __init__(self, stack: Stack, mode: str = "normal", **settings: str) -> None:
        env = (
            os.environ
            | stack.settings_env()
            | {f"DRIFTWATCH_{name}".upper(): value for name, value in settings.items()}
        )
        env = {k: v for k, v in env.items() if not k.startswith("DW_")}
        # sys.platform, not os.name: mypy checks each branch only on its own platform.
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.CREATE_NEW_PROCESS_GROUP
        # The worker's log (ids and codes only) goes to a temporary file, kept for diagnosis.
        self.log = tempfile.NamedTemporaryFile(  # noqa: SIM115 - closed in _closed()
            prefix="dw-worker-", suffix=".log", delete=False
        )
        self.process = subprocess.Popen(  # noqa: S603 - this interpreter, a file in this folder
            [sys.executable, str(Path(__file__).parent / "run_worker.py"), mode],
            env=env,
            stdout=self.log,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )

    def _closed(self, code: int) -> int:
        self.log.close()
        return code

    def output(self) -> str:
        return Path(self.log.name).read_text(encoding="utf-8", errors="replace")

    def wait(self, timeout: float = 60) -> int:
        return self._closed(self.process.wait(timeout))

    def stop(self, timeout: float = 30) -> int:
        """The graceful stop: SIGTERM (CTRL_BREAK on Windows), then wait."""
        if self.process.poll() is None:
            if sys.platform == "win32":
                self.process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                self.process.terminate()
        try:
            return self._closed(self.process.wait(timeout))
        except subprocess.TimeoutExpired:
            self.process.kill()
            self._closed(self.process.wait(10))
            raise

    def kill(self) -> None:
        if self.process.poll() is None:
            self.process.kill()
        self._closed(self.process.wait(10))
