"""Install each built wheel into its own clean environment and check it there (ADR-0017 G4, C6).

Run ``uv build --all-packages`` first. The script then runs itself inside the new environment, so
nothing is imported from the source tree.
"""

import importlib
import json
import os
import pkgutil
import re
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from importlib.resources import files
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = "driftwatch_core"
SAMPLE = "driftwatch_sample_rag"
EVENT_SCHEMAS = tuple(f"contracts/events/{v}/event.schema.json" for v in ("1.0", "1.1"))
ERROR_REGISTRIES = ("contracts/errors/v1.json", "contracts/errors/v2.json")
INSIDE = "--inside"


def main() -> None:
    wheels = {path.name.split("-")[0]: path for path in sorted((ROOT / "dist").glob("*.whl"))}
    expected = {name.replace("-", "_") for name in _members()}
    if set(wheels) != expected or len(list((ROOT / "dist").glob("*.whl"))) != len(expected):
        sys.exit(f"verify-wheel: dist/ must hold one wheel each of {sorted(expected)}")
    for package in sorted(expected):
        _verify(package, wheels)


def _members() -> list[str]:
    """The names of all workspace packages."""
    projects = [*ROOT.glob("packages/*/pyproject.toml"), *ROOT.glob("apps/*/pyproject.toml")]
    return [tomllib.loads(path.read_text("utf-8"))["project"]["name"] for path in projects]


def _verify(package: str, wheels: dict[str, Path]) -> None:
    """Each wheel alone in its own environment: a dependency it forgot to name is then missing."""
    with tempfile.TemporaryDirectory(prefix="driftwatch-wheel-") as temporary:
        constraints = Path(temporary) / "constraints.txt"
        environment = Path(temporary) / "venv"
        python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

        # The wheel names its direct dependencies; the lock file fixes the indirect ones as well.
        _run(
            *("uv", "export", "--quiet", "--locked", "--package", package.replace("_", "-")),
            *("--no-dev", "--no-emit-workspace", "--output-file", str(constraints)),
        )
        _run("uv", "venv", "--quiet", "--python", sys.executable, str(environment))
        # Our own packages are given as files, so that none is ever looked up on an index.
        local = [str(wheels[name]) for name in sorted(_with_own_dependencies(package, wheels))]
        _run(
            *("uv", "pip", "install", "--quiet", "--python", str(python)),
            *("--constraints", str(constraints), *local),
        )
        # -I ignores the working directory and PYTHON* variables.
        _run(str(python), "-I", str(Path(__file__).resolve()), INSIDE, package)
    print(f"verify-wheel: {wheels[package].name} passed")


def _with_own_dependencies(package: str, wheels: dict[str, Path]) -> set[str]:
    found: set[str] = set()
    waiting = [package]
    while waiting:
        name = waiting.pop()
        if name in found:
            continue
        found.add(name)
        with zipfile.ZipFile(wheels[name]) as wheel:
            metadata = next(n for n in wheel.namelist() if n.endswith(".dist-info/METADATA"))
            text = wheel.read(metadata).decode("utf-8")
        needs = re.findall(r"^Requires-Dist: (driftwatch-[a-z-]+)", text, re.MULTILINE)
        waiting += [need.replace("-", "_") for need in needs]
    return found


def _run(*command: str) -> None:
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode != 0:
        name = " ".join(Path(part).name for part in command[:3])
        sys.exit(f"verify-wheel: FAILED at: {name} (exit code {result.returncode})")


def check_installed_package(name: str) -> None:
    """Runs inside the temporary environment."""
    package = importlib.import_module(name)
    if not Path(str(package.__file__)).resolve().is_relative_to(Path(sys.prefix).resolve()):
        sys.exit(f"{name} was not imported from the installed wheel")
    modules = [
        module.name
        for module in pkgutil.walk_packages(package.__path__, prefix=f"{name}.")
        if not module.name.rpartition(".")[2].startswith("_")
    ]
    for module in modules:
        importlib.import_module(module)
    print(f"imported: {', '.join([name, *modules])}")
    if name == CORE:
        _check_contract_files()
    if name == SAMPLE:
        _check_sample_data()


def _check_contract_files() -> None:
    for name in (*EVENT_SCHEMAS, *ERROR_REGISTRIES):
        source = files(CORE).joinpath(name)
        if not source.is_file():
            sys.exit(f"contract file missing from the wheel: {name}")
        json.loads(source.read_text(encoding="utf-8"))

    from jsonschema import Draft202012Validator

    for name in EVENT_SCHEMAS:
        schema = json.loads(files(CORE).joinpath(name).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)

    from driftwatch_core.errors import error_registry

    codes = len(error_registry())
    print(f"contract files: {len(EVENT_SCHEMAS)} event schemas valid, {codes} error codes")


def _check_sample_data() -> None:
    from driftwatch_sample_rag.chunkset import frozen_chunks, recorded, text_hash
    from driftwatch_sample_rag.corpus import load_documents, load_questions

    documents, questions = load_documents(), load_questions()  # Checks every checksum.
    if not files(SAMPLE).joinpath("data/corpus/LICENSE").is_file():
        sys.exit("the licence of the documents is missing from the wheel")
    if {c.source_id: text_hash(c.text) for c in frozen_chunks()} != recorded()["chunks"]:
        sys.exit("the chunks of the wheel are not the frozen ones")
    print(f"sample data: {len(documents)} documents, {len(questions)} questions")


if __name__ == "__main__":
    if INSIDE in sys.argv:
        check_installed_package(sys.argv[-1])
    else:
        main()
