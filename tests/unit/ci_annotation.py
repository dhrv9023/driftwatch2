"""GitHub Actions annotations for failed tests (used by tests/conftest.py)."""


def annotation(title: str, message: str) -> str:
    """A GitHub ``::error`` command. A property value must escape ``:`` and ``,`` as well:
    an unescaped ``::`` in a node id ends the command, and GitHub then drops the annotation."""

    def data(text: str) -> str:
        return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")

    def prop(text: str) -> str:
        return data(text).replace(":", "%3A").replace(",", "%2C")

    return f"::error title={prop(title)}::{data(message)}\n"
