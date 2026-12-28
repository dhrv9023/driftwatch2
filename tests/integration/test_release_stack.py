"""The release gate against PostgreSQL and the API (gates P6-1, P6-4, P6-8, P6-9, P6-14)."""

import hashlib
import json
import secrets
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import register_release
from driftwatch_cli import main, release
from driftwatch_core.settings import load_settings
from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.decisions import DecisionStore
from proof import until
from stack import PROJECT_ID, ROOT, Stack
from test_release_check import PromptedStub

pytestmark = pytest.mark.integration

OTHER = "other-project"
OTHER_TOKEN = secrets.token_urlsafe(32)
DATASET = str(ROOT / "datasets" / "rag")
POLICY = str(ROOT / "release" / "policies" / "sample-rag-1.json")
BASELINE, CANDIDATE = "--baseline", "--candidate"


@pytest.fixture(scope="module")
def served() -> Iterator[Stack]:
    stack = Stack(extra={"DW_QUERY_RATE_LIMIT_PER_SECOND": "1000"})
    hashes = {
        PROJECT_ID: hashlib.sha256(stack.token.encode()).hexdigest(),
        OTHER: hashlib.sha256(OTHER_TOKEN.encode()).hexdigest(),
    }
    stack.extra["DRIFTWATCH_PROJECT_TOKEN_HASHES"] = json.dumps(hashes)
    with stack:
        yield stack


@pytest.fixture(autouse=True)
def connected(served: Stack, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DRIFTWATCH_MODEL_PROVIDER", "stub")
    for name, value in served.settings_env().items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(release, "make_provider", lambda settings: PromptedStub())


@pytest.fixture
def name() -> str:
    """Versions cannot be removed, so every test has a release name of its own."""
    return f"app-{secrets.token_hex(6)}"


def _register(name: str, prompt: str, *more: str) -> int:
    path = str(ROOT / "release" / "prompts" / f"{prompt}.json")
    return register_release.main(["--prompt", path, "--name", name, *more])


def _check(*arguments: str) -> int:
    return main.main(["release", "check", "--dataset", DATASET, "--policy", POLICY, *arguments])


def _artifact(folder: str = "release-check") -> dict[str, Any]:
    found: dict[str, Any] = json.loads(Path(folder, "decision.json").read_text(encoding="utf-8"))
    return found


def _get(stack: Stack, decision: str, token: str | None = None) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token or stack.token}"}
    return httpx.get(f"{stack.api}/v1/comparisons/{decision}", headers=headers, timeout=20)


def test_command_and_api_say_the_same(
    served: Stack, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert [_register(name, prompt) for prompt in ("baseline", "reworded", "degraded")] == [0, 0, 0]
    assert f"release {name}@3" in capsys.readouterr().out
    assert _register(name, "baseline") == 0
    assert f"release {name}@1" in capsys.readouterr().out
    good = _check(BASELINE, f"{name}@1", CANDIDATE, f"{name}@2", "--output", "good")
    bad = _check(BASELINE, f"{name}@1", CANDIDATE, f"{name}@3", "--output", "bad")
    assert (good, bad) == (main.Exit.GOOD, main.Exit.REGRESSION)
    for folder in ("good", "bad"):
        artifact = _artifact(folder)
        answer = _get(served, artifact["decision_id"])
        assert answer.status_code == 200
        assert answer.json()["comparison"] == artifact
    foreign = _get(served, artifact["decision_id"], OTHER_TOKEN)
    unknown = _get(served, "00000000-0000-4000-8000-000000000000", OTHER_TOKEN)
    assert (foreign.status_code, foreign.content) == (404, unknown.content)


def test_a_release_of_another_project_is_unknown(served: Stack, name: str) -> None:
    _register(name, "baseline", "--project", OTHER)
    arguments = (BASELINE, f"{name}@1", CANDIDATE, f"{name}@1")
    assert _check(*arguments) == main.Exit.INVALID
    assert _artifact()["reasons"][0]["code"] == "unknown_baseline"
    assert _get(served, _artifact()["decision_id"]).status_code == 200  # Invalid is kept as well.


def test_a_decision_is_made_again_after_a_kill_before_it_was_stored(
    served: Stack, name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(name, "baseline")

    class Killed(BaseException):
        pass

    def kill(self: DecisionStore, artifact: str) -> bool:
        raise Killed

    with monkeypatch.context() as patch, pytest.raises(Killed):
        patch.setattr(DecisionStore, "add", kill)
        _check(BASELINE, f"{name}@1", CANDIDATE, f"{name}@1")
    assert not Path("release-check/decision.json").exists()
    assert _check("--saved-run", "release-check/saved-run.json", "--store") == main.Exit.GOOD
    assert _get(served, _artifact()["decision_id"]).json()["comparison"] == _artifact()


def test_a_kill_after_storing_and_before_writing_gives_the_same_bytes(
    served: Stack, name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(name, "baseline")

    class Killed(BaseException):
        pass

    write = release._write

    def kill(path: Path, text: str) -> None:
        if path.name == release.JSON_FILE:
            raise Killed
        write(path, text)

    with monkeypatch.context() as patch, pytest.raises(Killed):
        patch.setattr(release, "_write", kill)
        _check(BASELINE, f"{name}@1", CANDIDATE, f"{name}@1")
    stored = served.psql(
        "SELECT encode(sha256(convert_to(artifact, 'UTF8')), 'hex') FROM release_decisions"
        " ORDER BY created_at DESC LIMIT 1"
    )
    assert _check("--saved-run", "release-check/saved-run.json", "--store") == main.Exit.GOOD
    raw = Path("release-check/decision.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == stored


def test_the_database_stops_between_run_and_decision(
    served: Stack, name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(name, "baseline")
    add = DecisionStore.add

    def stop_first(self: DecisionStore, artifact: str) -> bool:
        served.compose("stop", "postgres")
        return add(self, artifact)

    try:
        with monkeypatch.context() as patch:
            patch.setattr(DecisionStore, "add", stop_first)
            code = _check(BASELINE, f"{name}@1", CANDIDATE, f"{name}@1")
        assert code == main.Exit.NOT_READY
    finally:
        served.compose("start", "postgres")
    again = ("--saved-run", "release-check/saved-run.json", "--store")
    until(lambda: _check(*again) == main.Exit.GOOD, timeout=60, what="PostgreSQL")
    decision = _artifact()["decision_id"]
    until(lambda: _get(served, decision).status_code == 200, timeout=60, what="the API")
    engine = make_engine(load_settings(env_file=None))
    try:
        assert DecisionStore(engine).check()[1] == []
    finally:
        engine.dispose()
