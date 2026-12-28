"""Token and cost figures and their state (gates P4-3 and P4-4; ADR-0020 D6 to D9)."""

import hashlib
import json
from decimal import Decimal
from importlib.resources import files
from typing import Any

import pytest
from driftwatch_ingest.pricing import (
    CURRENT_CATALOG,
    Catalog,
    Cost,
    add_costs,
    billed,
    load_catalog,
    reported,
    total_tokens,
)

# A released catalog never changes. A price change is a new file, and a new line here.
RELEASED = {"2026-12-26.1": "63df3139426ec41bc557d93457e266fc1df521e486fe59fe71842e4b1cdea01a"}


def _catalog(*entries: dict[str, Any]) -> Catalog:
    return Catalog.from_json(
        json.dumps({"catalog_version": "test", "currency": "USD", "entries": list(entries)})
    )


def _metered(**changes: Any) -> dict[str, Any]:
    entry = {"provider": "paid", "model": "m", "kind": "metered"}
    return entry | {"input_per_million": "0.10", "output_per_million": "0.40"} | changes


def test_released_catalogs_are_unchanged() -> None:
    folder = files("driftwatch_ingest") / "pricing_catalogs"
    found = {
        file.name.removesuffix(".json"): hashlib.sha256(
            file.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for file in folder.iterdir()
    }
    assert found == RELEASED
    assert load_catalog().version == CURRENT_CATALOG


def test_a_count_is_measured_or_unknown_and_never_invented() -> None:
    assert reported(5).as_dict() == {"value": 5, "state": "measured"}
    assert reported(0).as_dict() == {"value": 0, "state": "measured"}
    assert reported(None).as_dict() == {"value": None, "state": "unknown"}


@pytest.mark.parametrize(
    ("total", "parts", "value", "state"),
    [
        (9, (4, 5), 9, "measured"),
        (9, (None, None), 9, "measured"),
        (None, (4, 5), 9, "estimated"),
        (None, (4, None), None, "unknown"),
        (None, (None, 5), None, "unknown"),
        (None, (None, None), None, "unknown"),
    ],
)
def test_a_total(
    total: int | None, parts: tuple[int | None, int | None], value: int | None, state: str
) -> None:
    assert total_tokens(total, *parts).as_dict() == {"value": value, "state": state}


@pytest.mark.parametrize("provider", ["ollama", "stub"])
@pytest.mark.parametrize("tokens", [(None, None), (10, 20)])
def test_a_local_call_has_no_provider_charge(
    provider: str, tokens: tuple[int | None, int | None]
) -> None:
    cost = load_catalog().cost(provider, "any-model", *tokens)
    assert cost == Cost(Decimal(0), "estimated", "local_no_provider_charge")
    assert load_catalog().is_local(provider, None)


@pytest.mark.parametrize("provider", ["openai", "Ollama", "ollama ", "*", ""])
def test_a_provider_without_an_entry_has_an_unknown_cost(provider: str) -> None:
    assert load_catalog().cost(provider, "m", 1, 1) == Cost(None, "unknown", "no_price_entry")
    assert not load_catalog().is_local(provider, "m")


def test_no_provider_is_unknown() -> None:
    assert load_catalog().cost(None, None, 1, 1) == Cost(None, "unknown", "no_provider")


def test_a_priced_call_is_exact_and_reproducible() -> None:
    catalog = _catalog(_metered())
    cost = catalog.cost("paid", "m", 1_234_567, 89)
    # 1,234,567 x 0.10 / 1e6 + 89 x 0.40 / 1e6, by hand: 0.1234567 + 0.0000356.
    assert cost == Cost(Decimal("0.1234923"), "estimated", "catalog_price")
    assert catalog.cost("paid", "m", 1_234_567, 89) == cost
    # No rounding for the largest numbers that a column can hold.
    largest = 2**63 - 1
    expected = (largest * Decimal("0.10") + largest * Decimal("0.40")) / 10**6
    assert catalog.cost("paid", "m", largest, largest).amount == expected


@pytest.mark.parametrize("tokens", [(None, 1), (1, None), (None, None)])
def test_a_priced_call_without_usage_is_unknown(tokens: tuple[int | None, int | None]) -> None:
    cost = _catalog(_metered()).cost("paid", "m", *tokens)
    assert cost == Cost(None, "unknown", "tokens_unknown")


def test_the_exact_model_wins_over_any_model() -> None:
    catalog = _catalog(_metered(), _metered(model="*", input_per_million="9"))
    assert catalog.cost("paid", "m", 10**6, 0).amount == Decimal("0.10")
    assert catalog.cost("paid", "other", 10**6, 0).amount == Decimal(9)
    assert catalog.cost("paid", None, 10**6, 0).amount == Decimal(9)


def test_one_unknown_part_makes_a_sum_unknown() -> None:
    known = Cost(Decimal(1), "estimated", "catalog_price")
    local = Cost(Decimal(0), "estimated", "local_no_provider_charge")
    unknown = Cost(None, "unknown", "tokens_unknown")
    assert add_costs([known, known]) == Cost(Decimal(2), "estimated", "catalog_price")
    assert add_costs([local, local]) == local
    assert add_costs([local, known]).basis == "catalog_price"
    assert add_costs([known, unknown, known]) == unknown
    assert add_costs([]) == Cost(None, "unknown", "no_usage")


@pytest.mark.parametrize(
    "entry",
    [
        _metered(input_per_million=0.1),
        _metered(input_per_million=1),
        _metered(input_per_million="-1"),
        _metered(input_per_million="NaN"),
        _metered(extra="x"),
        {"provider": "p", "model": "m", "kind": "local", "input_per_million": "0"},
        {"provider": "p", "model": "m", "kind": "free"},
    ],
)
def test_a_faulty_catalog_is_refused(entry: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match=r"price|entry"):
        _catalog(entry)


def test_a_model_may_have_one_price_only() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        _catalog(_metered(), _metered())


def test_a_measured_count_wins_over_an_estimate() -> None:
    assert reported(5, None).as_dict() == {"value": 5, "state": "measured"}
    assert reported(None, 5).as_dict() == {"value": 5, "state": "estimated"}
    assert reported(None, 0).as_dict() == {"value": 0, "state": "estimated"}


@pytest.mark.parametrize(
    ("total", "parts", "estimates", "value", "state"),
    [
        (9, (4, 4), (None, None, 7), 9, "measured"),
        (None, (4, 4), (None, None, 7), 8, "estimated"),
        (None, (4, None), (None, None, 7), 7, "estimated"),
        (None, (4, None), (None, 3, None), 7, "estimated"),
        (None, (None, None), (1, 2, None), 3, "estimated"),
        (None, (4, None), (None, None, None), None, "unknown"),
        (None, (None, None), (1, None, None), None, "unknown"),
    ],
)
def test_a_total_with_estimates(
    total: int | None,
    parts: tuple[int | None, int | None],
    estimates: tuple[int | None, int | None, int | None],
    value: int | None,
    state: str,
) -> None:
    found = total_tokens(total, *parts, estimates=estimates)
    assert found.as_dict() == {"value": value, "state": state}


def test_adding_billed_and_calculated_costs() -> None:
    paid = billed(Decimal("0.3"), "USD")
    euro = billed(Decimal("0.3"), "EUR")
    priced = Cost(Decimal(1), "estimated", "catalog_price")
    local = Cost(Decimal(0), "estimated", "local_no_provider_charge")
    assert add_costs([paid, paid]) == Cost(Decimal("0.6"), "measured", "provider_billed")
    assert add_costs([paid, priced]) == Cost(
        Decimal("1.3"), "estimated", "provider_billed_and_catalog_price"
    )
    assert add_costs([local, euro]) == Cost(Decimal("0.3"), "estimated", "provider_billed", "EUR")
    for mixed in ([paid, euro], [priced, euro], [local, paid, euro]):
        assert add_costs(mixed) == Cost(None, "unknown", "mixed_currencies")
