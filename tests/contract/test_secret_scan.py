"""The secret scan lets two public values through and nothing else (P7-D23)."""

import tomllib
from pathlib import Path

from driftwatch_detection.config import load_current

CONFIG = Path(__file__).parents[2] / ".gitleaks.toml"


def test_secret_scan_lets_only_the_hashes_of_two_configurations_through() -> None:
    found = tomllib.loads(CONFIG.read_text("utf-8"))
    assert set(found) == {"extend", "allowlists"}
    assert found["extend"] == {"useDefault": True}
    [only] = found["allowlists"]
    assert set(only) == {"description", "regexTarget", "regexes"}  # No path, no commit, no word.
    assert only["regexTarget"] == "secret"
    hashes = {c.sha256 for c in load_current() if c.detector_id.startswith("tokens-")}
    assert len(hashes) == 2
    # The scan can cut a value in two, so the first ten digits of the hash are what counts.
    assert set(only["regexes"]) == {f"^{sha256[:10]}[0-9a-f]{{0,54}}$" for sha256 in hashes}
