"""Install the built wheel into a clean environment and check it there (ADR-0017 G4, C6).

Run ``uv build --all-packages`` first. The script then runs itself inside the new environment, so
nothing is imported from the source tree.
"""

import importlib
import json
import os
import pkgutil
import subprocess
import sys
import tempfile
from importlib.resources import files
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "driftwatch_core"
EVENT_SCHEMA = "contracts/events/1.0/event.schema.json"
ERROR_REGISTRY = "contracts/errors/v1.json"
INSIDE = "--inside"


def main() -> None:
    wheels = sorted((ROOT / "dist").glob(f"{PACKAGE}-*.whl"))
    if len(wheels) != 1:
        sys.exit(f"verify-wheel: expected one {PACKAGE} wheel in dist/, found {len(wheels)}")

    with tempfile.TemporaryDirectory(prefix="driftwatch-wheel-") as temporary:
        constraints = Path(temporary) / "constraints.txt"
        environment = Path(temporary) / "venv"
        python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

        # The wheel names its direct dependencies; the lock file fixes the indirect ones as well.
        _run(
            *("uv", "export", "--quiet", "--locked", "--package", "driftwatch-core"),
            *("--no-dev", "--no-emit-workspace", "--output-file", str(constraints)),
        )
        _run("uv", "venv", "--quiet", "--python", sys.executable, str(environment))
        _run(
            *("uv", "pip", "install", "--quiet", "--python", str(python)),
            *("--constraints", str(constraints), str(wheels[0])),
        )
        # -I ignores the working directory and PYTHON* variables.
        _run(str(python), "-I", str(Path(__file__).resolve()), INSIDE)
    print(f"verify-wheel: {wheels[0].name} passed")


def _run(*command: str) -> None:
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode != 0:
        name = " ".join(Path(part).name for part in command[:3])
        sys.exit(f"verify-wheel: FAILED at: {name} (exit code {result.returncode})")


def check_installed_package() -> None:
    """Runs inside the temporary environment."""
    package = importlib.import_module(PACKAGE)
    if not Path(str(package.__file__)).resolve().is_relative_to(Path(sys.prefix).resolve()):
        sys.exit(f"{PACKAGE} was not imported from the installed wheel")

    for name in (EVENT_SCHEMA, ERROR_REGISTRY):
        source = files(PACKAGE).joinpath(name)
        if not source.is_file():
            sys.exit(f"contract file missing from the wheel: {name}")
        json.loads(source.read_text(encoding="utf-8"))

    modules = [
        module.name
        for module in pkgutil.walk_packages(package.__path__, prefix=f"{PACKAGE}.")
        if not module.name.rpartition(".")[2].startswith("_")
    ]
    for module in modules:
        importlib.import_module(module)

    from jsonschema import Draft202012Validator

    schema = json.loads(files(PACKAGE).joinpath(EVENT_SCHEMA).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)

    from driftwatch_core.errors import error_registry

    print(f"imported: {', '.join(modules)}")
    print(f"contract files: event schema valid, {len(error_registry())} error codes")


if __name__ == "__main__":
    if INSIDE in sys.argv:
        check_installed_package()
    else:
        main()
