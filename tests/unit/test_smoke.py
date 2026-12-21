import driftwatch_core


def test_package_imports_and_exposes_version() -> None:
    assert driftwatch_core.__version__ == "0.1.0"
