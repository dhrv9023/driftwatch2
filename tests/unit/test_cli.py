"""``driftwatch health`` and ``driftwatch eval run``: one test for each exit code (gate P5-12)."""

import json
import logging
import secrets
import shutil
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import build_dataset
import pytest
import structlog
from driftwatch_cli import evaluation, main
from driftwatch_cli.main import Exit
from driftwatch_providers import OllamaProvider, ProviderError, StubProvider

DATASET = str(build_dataset.FOLDER)
CLOSED = "http://127.0.0.1:9"  # The discard port: nothing listens there.


@contextmanager
def api(body: bytes, status: int = 200) -> Iterator[str]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(status if self.path == "/readyz" else 404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return None

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()


@pytest.fixture(autouse=True)
def _own_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.chdir(tmp_path)  # No .env of the developer, and outputs go here.
    handlers, level = logging.getLogger().handlers[:], logging.getLogger().level
    yield
    logging.getLogger().handlers[:] = handlers
    logging.getLogger().setLevel(level)
    structlog.reset_defaults()


def _record(name: str = "evaluation-run.json") -> dict[str, Any]:
    value: dict[str, Any] = json.loads(Path(name).read_text(encoding="utf-8"))
    return value


# ----- health


@pytest.mark.parametrize(
    ("state", "status", "code"),
    [("ready", 200, Exit.GOOD), ("degraded", 200, Exit.DEGRADED), ("not_ready", 503, 3)],
)
def test_health_follows_the_readiness_of_the_api(
    state: str, status: int, code: int, capsys: pytest.CaptureFixture[str]
) -> None:
    body = {"state": state, "redis": "up", "postgres": "down"}
    with api(json.dumps(body).encode(), status) as url:
        assert main.main(["health", "--api-url", url, "--json"]) == code
    assert json.loads(capsys.readouterr().out) == {
        "status": state,
        "dependencies": {"redis": "up", "postgres": "unavailable"},
    }


@pytest.mark.parametrize(
    "body", [b"", b"<html>", b"[]", b"null", b'{"state": "fine"}', b'{"state": ["ready"]}', b"\xff"]
)
def test_a_strange_answer_is_not_good_news(body: bytes, capsys: pytest.CaptureFixture[str]) -> None:
    with api(body) as url:
        assert main.main(["health", "--api-url", url]) == Exit.NOT_READY
    assert "ready\n" not in capsys.readouterr().out


@pytest.mark.parametrize("url", [CLOSED, "not a url", "http://[", "ftp://127.0.0.1"])
def test_an_api_that_cannot_be_reached_is_not_ready(url: str) -> None:
    assert main.main(["health", "--api-url", url]) == Exit.NOT_READY


# ----- wrong usage


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["eval"],
        ["eval", "run"],
        ["eval", "run", "--dataset", DATASET, "--split", "all"],
        ["eval", "run", "--dataset", DATASET, "--repeats", "0"],
        ["eval", "run", "--dataset", DATASET, "--repeats", "21"],
        ["eval", "run", "--dataset", DATASET, "--repeats", "²"],
        ["eval", "run", "--datas", DATASET],
        ["release", "check"],
    ],
)
def test_wrong_usage(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        main.main(arguments)
    assert stopped.value.code == Exit.USAGE


# ----- eval run


def test_a_complete_run_needs_no_service(capsys: pytest.CaptureFixture[str]) -> None:
    assert main.main(["eval", "run", "--dataset", DATASET, "--repeats", "2"]) == Exit.GOOD
    record = _record()
    assert (record["kind"], record["state"], record["judge"]) == (
        "stub",
        "completed",
        {"state": "off"},
    )
    assert record["expected_results"] == len(record["results"]) == 15 * 2 * 5
    assert record["target"]["parameters"]["seed"] == 42
    said = capsys.readouterr()
    assert "ADVISORY" not in said.out
    assert "index_built" in said.err
    assert "index_built" not in said.out  # The log is not part of the result.


def test_two_runs_of_one_configuration_agree() -> None:
    for name in ("a.json", "b.json"):
        assert main.main(["eval", "run", "--dataset", DATASET, "--output", name]) == Exit.GOOD
    first, second = _record("a.json"), _record("b.json")
    assert first["run_id"] != second["run_id"]
    assert first["configuration_sha256"] == second["configuration_sha256"]
    assert first["results_sha256"] == second["results_sha256"]


def test_a_judge_without_a_validation_is_advisory(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("DRIFTWATCH_JUDGE_MODEL", "any")
    assert main.main(["eval", "run", "--dataset", DATASET]) == Exit.GOOD
    record = _record()
    assert record["judge"]["status"] == "ADVISORY"
    flags = {line["name"]: line["advisory"] for line in record["summary"]}
    assert flags.pop("groundedness_judge") is True
    assert set(flags.values()) == {False}
    judged = [line for line in capsys.readouterr().out.splitlines() if "ADVISORY" in line]
    assert len(judged) == 1


def test_without_its_model_the_judge_costs_only_its_own_figure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert main.main(["eval", "run", "--dataset", DATASET, "--output", "off.json"]) == Exit.GOOD

    def gone(_: object) -> OllamaProvider:
        return OllamaProvider(
            CLOSED,
            chat_model="any",
            embedding_model="any",
            timeout_s=20,
            context_tokens=2048,
            max_output_tokens=16,
        )

    monkeypatch.setattr(evaluation, "judge_provider", gone)
    code = main.main(["eval", "run", "--dataset", DATASET, "--output", "on.json"])
    assert code == Exit.INCOMPLETE
    off, on = _record("off.json"), _record("on.json")
    assert on["judge"]["state"] == "unavailable"
    assert on["summary"][:5] == off["summary"]
    last = on["summary"][5]
    assert (last["advisory"], last["ok"], last["score"]) == (True, 0, 0.0)


def test_a_target_that_fails_gives_incomplete_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    failing = StubProvider(failure=ProviderError("timeout", "stub-chat", "constructed"))
    monkeypatch.setattr(evaluation, "make_provider", lambda _: failing)
    assert main.main(["eval", "run", "--dataset", DATASET]) == Exit.INCOMPLETE
    record = _record()
    assert len(record["results"]) == record["expected_results"]
    grounded = next(x for x in record["summary"] if x["name"] == "groundedness_lexical")
    assert (grounded["incomplete"], grounded["applicable"], grounded["score"]) == (15, 15, 0.0)


@pytest.mark.parametrize(
    ("environment", "arguments"),
    [
        ({}, ["--dataset", "missing"]),
        ({}, ["--dataset", DATASET, "--project", "a b"]),
        ({}, ["--dataset", DATASET, "--output", "."]),
        ({}, ["--dataset", DATASET, "--output", "folder"]),
        ({"DRIFTWATCH_CHUNK_MAX_CHARS": "1000"}, ["--dataset", DATASET]),
        ({"DRIFTWATCH_EVAL_MAX_CLAIMS": "0"}, ["--dataset", DATASET]),
    ],
)
def test_what_is_refused_is_refused_before_the_work(
    environment: dict[str, str],
    arguments: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    Path("folder").mkdir()
    for name, value in environment.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(StubProvider, "chat", lambda *_: pytest.fail("a model was asked"))
    assert main.main(["eval", "run", *arguments]) == Exit.REFUSED
    said = capsys.readouterr()
    assert said.out == ""
    assert "refused: " in said.err.splitlines()[-1]


@pytest.mark.parametrize("name", ["dataset.json", "judge-freeze.json", "new.json", "x/../a.json"])
def test_the_output_never_goes_into_the_dataset_folder(name: str) -> None:
    """It would replace a file of the dataset, or the record of a frozen judge."""
    shutil.copytree(DATASET, "own")
    before = {path.name: path.read_bytes() for path in Path("own").iterdir()}
    for output in (f"own/{name}", str(Path("own", name).absolute())):
        code = main.main(["eval", "run", "--dataset", "own", "--output", output])
        assert code == Exit.REFUSED
    assert {path.name: path.read_bytes() for path in Path("own").iterdir()} == before


def test_a_missing_service_is_not_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DRIFTWATCH_DATABASE_PORT", "9")
    monkeypatch.setenv("DRIFTWATCH_DATABASE_PASSWORD", secrets.token_urlsafe(16))
    assert main.main(["eval", "run", "--dataset", DATASET, "--store"]) == Exit.NOT_READY
    monkeypatch.setenv("DRIFTWATCH_MODEL_PROVIDER", "ollama")
    monkeypatch.setenv("DRIFTWATCH_OLLAMA_URL", CLOSED)
    assert main.main(["eval", "run", "--dataset", DATASET]) == Exit.NOT_READY


def test_an_unexpected_error_shows_its_name_only(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("a private text")

    monkeypatch.setattr(evaluation, "run", broken)
    monkeypatch.setattr("sys.argv", ["driftwatch", "eval", "run", "--dataset", DATASET])
    with pytest.raises(SystemExit) as stopped:
        main.run()
    assert stopped.value.code == Exit.UNEXPECTED
    assert capsys.readouterr().err == "unexpected error: RuntimeError\n"


def test_the_codes_are_fixed() -> None:
    assert [(code.name, int(code)) for code in Exit] == [
        ("GOOD", 0),
        ("UNEXPECTED", 1),
        ("USAGE", 2),
        ("NOT_READY", 3),
        ("REFUSED", 4),
        ("INCOMPLETE", 5),
        ("DEGRADED", 6),
        ("REGRESSION", 10),  # Later phases add theirs from 10 upwards (Phase 5, D17).
        ("INVALID", 11),
        ("INCONCLUSIVE", 12),
    ]


# ----- where a file may be written (audit P5-F6, AR-18)


def _eval(output: str) -> int:
    return main.main(["eval", "run", "--dataset", DATASET, "--output", output])


@pytest.mark.parametrize(
    "content",
    ["notes", "", '{"format": "driftwatch-dataset/1"}', '{"kind": "held_out"}\n{"a": 1}\n', "[1]"],
)
def test_a_file_that_is_not_a_run_is_never_replaced(content: str) -> None:
    Path("mine.txt").write_text(content, encoding="utf-8")
    assert _eval("mine.txt") == Exit.REFUSED
    assert Path("mine.txt").read_text(encoding="utf-8") == content


def test_evidence_is_never_replaced_not_even_a_run() -> None:
    Path("evidence/outputs").mkdir(parents=True)
    Path("evidence/MANIFEST.md").write_text("# files\n", encoding="utf-8")
    assert _eval("evidence/outputs/new.json") == Exit.GOOD
    before = Path("evidence/outputs/new.json").read_bytes()
    assert _eval("evidence/outputs/new.json") == Exit.REFUSED
    assert Path("evidence/outputs/new.json").read_bytes() == before


def test_an_earlier_run_is_replaced() -> None:
    assert _eval("run.json") == Exit.GOOD
    first = _record_of("run.json")["run_id"]
    assert _eval("run.json") == Exit.GOOD
    assert _record_of("run.json")["run_id"] != first


def _record_of(name: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(Path(name).read_text(encoding="utf-8"))
    return found
