"""docs/CONTRACT.md must say what the schema and the error registry say."""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from driftwatch_core.errors import error_registry
from driftwatch_core.validation import load_event_schema

TEXT = (Path(__file__).parents[2] / "docs" / "CONTRACT.md").read_text(encoding="utf-8")
SCHEMA = load_event_schema("1.0")
SCHEMA_1_1 = load_event_schema("1.1")


def _table(heading: str, columns: list[str]) -> dict[str, dict[str, str]]:
    """Read the first table under a heading, keyed by its first column."""
    section = TEXT.split(f"\n## {heading}\n")[1].split("\n## ")[0]
    lines = section.split("\n\n| ")[1].split("\n\n")[0].splitlines()
    # A vertical bar inside a cell is written with a backslash.
    header, _, *body = [
        [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line.strip("| "))]
        for line in lines
    ]
    assert header == columns
    rows = {}
    for cells in body:
        assert len(cells) == len(columns), cells
        name = cells[0].strip("`")
        assert name not in rows, f"duplicate row: {name}"
        rows[name] = dict(zip(columns, cells, strict=True))
    return rows


FIELDS = _table("Fields", ["Field", "Type", "Required", "Nullable", "Rule"])
ADDED = _table("Fields added in 1.1", ["Field", "Type", "Required", "Nullable", "Rule"])
CODES = _table(
    "Error codes",
    ["Code", "HTTP status", "Retryable", "Surface", "Status", "First phase", "Meaning"],
)


def _resolve(node: dict[str, Any]) -> dict[str, Any]:
    if "$ref" in node:
        resolved: dict[str, Any] = SCHEMA["$defs"][node["$ref"].removeprefix("#/$defs/")]
        return resolved
    return node


def _schema_fields(node: dict[str, Any], prefix: str) -> Iterator[tuple[str, dict[str, Any], bool]]:
    """Yield every property at every level with its path, definition and required flag."""
    for name, reference in node.get("properties", {}).items():
        definition = _resolve(reference)
        path = f"{prefix}{name}"
        yield path, definition, name in node.get("required", [])
        yield from _schema_fields(definition, f"{path}.")
        yield from _schema_fields(_resolve(definition.get("items", {})), f"{path}[].")


def test_error_table_matches_the_registry() -> None:
    documented = {
        name: (
            row["HTTP status"],
            row["Retryable"],
            row["Surface"],
            row["Status"],
            row["First phase"],
        )
        for name, row in CODES.items()
    }
    assert documented == {
        code.value: (
            "none (dead-letter)" if entry.http_status is None else str(entry.http_status),
            "yes" if entry.retryable else "no",
            entry.surface,
            entry.status,
            str(entry.first_phase),
        )
        for code, entry in error_registry().items()
    }
    assert all(row["Meaning"] for row in CODES.values())


def test_field_table_matches_the_schema() -> None:
    conditional = {"error_type", "trace_id", "span_id"}  # Named by dependentRequired or if/then.
    expected = {}
    for path, definition, required in _schema_fields(SCHEMA, ""):
        types = definition["type"] if isinstance(definition["type"], list) else [definition["type"]]
        expected[path] = (
            types[0],
            "yes" if required else "conditional" if path in conditional else "no",
            "yes" if "null" in types else "no",
        )
    documented = {
        name: (row["Type"], row["Required"], row["Nullable"]) for name, row in FIELDS.items()
    }
    assert documented == expected


def test_field_rules_state_the_values_and_lengths_of_the_schema() -> None:
    for path, definition, _ in _schema_fields(SCHEMA, ""):
        rule = FIELDS[path]["Rule"]
        if "enum" in definition:
            assert re.findall(r"`([^`]+)`", rule) == definition["enum"], path
        if "maxLength" in definition:
            limits = f"{definition['minLength']} to {definition['maxLength']} characters"
            assert limits in rule, path
    for name in ("project_id", "request_id", "operation"):
        pattern = _resolve(SCHEMA["properties"][name])["pattern"]
        assert FIELDS[name]["Rule"] == f"`{pattern}`"


def test_attribute_limits_match_the_schema() -> None:
    attributes = SCHEMA["$defs"]["attributes"]
    section = TEXT.split("\n### Attributes\n")[1].split("\n### ")[0]
    assert f"At most {attributes['maxProperties']} entries." in section
    assert f"At most {attributes['maxProperties']} entries." in FIELDS["attributes"]["Rule"]
    assert f"`{attributes['propertyNames']['pattern']}`" in section
    assert f"at most {attributes['propertyNames']['maxLength']} characters" in section
    value_limit = attributes["additionalProperties"]["maxLength"]
    assert f"a string of at most {value_limit} characters" in section


def test_identifier_limits_match_the_schema() -> None:
    maximum = SCHEMA["$defs"]["content"]["properties"]["citations"]["maxItems"]
    section = TEXT.split("\n### Identifier limits\n")[1].split("\n### ")[0]
    assert f"at most {maximum} entries" in section
    assert f"At most {maximum} entries." in FIELDS["content.citations"]["Rule"]
    source_id = SCHEMA["$defs"]["source_id"]
    assert "pattern" in source_id
    for path, definition, _ in _schema_fields(SCHEMA, ""):
        if path.endswith(".source_id"):
            assert definition == source_id, path
            assert "no whitespace or control characters" in FIELDS[path]["Rule"], path


def test_the_listed_characters_are_the_ones_refused() -> None:
    """The bullet list is the pattern's exclusions plus the boundary-only tag characters."""
    section = TEXT.split("\n### Identifier limits\n")[1].split("\n### ")[0]
    bullets = "\n".join(line for line in section.splitlines() if line.startswith("  - "))
    listed: set[int] = set()
    for first, last in re.findall(r"U\+([0-9A-F]{4,5})(?: to U\+([0-9A-F]{4,5}))?", bullets):
        listed.update(range(int(first, 16), int(last or first, 16) + 1))
    pattern = re.compile(SCHEMA["$defs"]["source_id"]["pattern"])
    refused = {n for n in range(0x10000) if not pattern.fullmatch(chr(n))}
    assert listed == refused | set(range(0xE0000, 0xE0080))


def test_failure_table_names_every_active_code_and_no_other() -> None:
    section = TEXT.split("\n### Which failure gives which code\n")[1].split("\n### ")[0]
    named = set(re.findall(r"\| `([a-z_]+)` \|$", section, re.MULTILINE))
    assert named == {c.value for c, entry in error_registry().items() if entry.status == "active"}


def test_the_table_of_1_1_names_the_added_fields_and_no_other() -> None:
    expected = {}
    for name in SCHEMA_1_1["properties"].keys() - SCHEMA["properties"].keys():
        reference = SCHEMA_1_1["properties"][name]["$ref"].removeprefix("#/$defs/")
        types = SCHEMA_1_1["$defs"][reference]["type"]
        types = types if isinstance(types, list) else [types]
        required = "conditional" if name in SCHEMA_1_1["dependentRequired"] else "no"
        expected[name] = (types[0], required, "yes" if "null" in types else "no")
    assert expected == {
        name: (row["Type"], row["Required"], row["Nullable"]) for name, row in ADDED.items()
    }
    for name, definition in (
        ("billed_cost_amount", "money_amount"),
        ("billed_cost_currency", "currency"),
    ):
        assert f"`{SCHEMA_1_1['$defs'][definition]['pattern']}`" in ADDED[name]["Rule"]
