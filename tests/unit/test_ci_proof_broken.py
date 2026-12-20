"""Deliberate CI proof for gate P1-4. This branch is never merged."""


def test_ci_proof_this_test_must_fail() -> None:
    # Deliberate CI proof: a plain assertion that is false.
    assert sum([1, 1]) == 3
