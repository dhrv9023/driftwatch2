"""Token and cost figures with their state (gates P4-3, P4-4; ADR-0020 D6 to D9; ADR-0021).

``measured``: the event carried the number. ``estimated``: calculated here, or estimated by the
producer (contract 1.1). ``unknown``: missing, and the value is None, never zero. A cost is
``measured`` only if the event carries what the provider billed (ADR-0021 D4).

A catalog file is never edited after its release: a price change is a new file with a new version,
so that a cost can be calculated again from the version it names.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, localcontext
from importlib.resources import files
from typing import Any, Final, Literal

State = Literal["measured", "estimated", "unknown"]
CURRENT_CATALOG: Final = "2026-12-26.1"
ANY_MODEL: Final = "*"
LOCAL_BASIS: Final = "local_no_provider_charge"
PRICE_BASIS: Final = "catalog_price"
BILLED_BASIS: Final = "provider_billed"
MIXED_BASIS: Final = "provider_billed_and_catalog_price"
_PER_MILLION: Final = 6


@dataclass(frozen=True, slots=True)
class Tokens:
    value: int | None
    state: State

    def as_dict(self) -> dict[str, Any]:
        return {"value": self.value, "state": self.state}


@dataclass(frozen=True, slots=True)
class Cost:
    """What the provider would charge. ``basis`` says how it was found, or why it is unknown."""

    amount: Decimal | None
    state: State
    basis: str
    currency: str = "USD"


@dataclass(frozen=True, slots=True)
class Price:
    """One catalog entry. A local entry has no prices: the provider charges nothing."""

    local: bool
    input_per_million: Decimal = Decimal(0)
    output_per_million: Decimal = Decimal(0)


def reported(value: int | None, estimate: int | None = None) -> Tokens:
    """The measured count, else the producer's estimate, else unknown."""
    if value is not None:
        return Tokens(value, "measured")
    return Tokens(estimate, "unknown" if estimate is None else "estimated")


def total_tokens(
    total: int | None,
    input_tokens: int | None,
    output_tokens: int | None,
    *,
    estimates: tuple[int | None, int | None, int | None] = (None, None, None),
) -> Tokens:
    """The reported total, else the sum of both measured parts, else the producer's estimate of
    the total, else the sum of the parts that exist in either form, else unknown.

    ``estimates`` are those of the input, the output and the total. The summary query does the
    same in SQL.
    """
    if total is not None:
        return Tokens(total, "measured")
    estimated_input, estimated_output, estimated_total = estimates
    if input_tokens is not None and output_tokens is not None:
        return Tokens(input_tokens + output_tokens, "estimated")
    if estimated_total is not None:
        return Tokens(estimated_total, "estimated")
    parts = reported(input_tokens, estimated_input), reported(output_tokens, estimated_output)
    if parts[0].value is None or parts[1].value is None:
        return Tokens(None, "unknown")
    return Tokens(parts[0].value + parts[1].value, "estimated")


def billed(amount: Decimal, currency: str) -> Cost:
    """What the event says the provider charged. No catalog is asked."""
    return Cost(amount, "measured", BILLED_BASIS, currency)


class Catalog:
    def __init__(
        self, version: str, currency: str, prices: Mapping[tuple[str, str], Price]
    ) -> None:
        self.version = version
        self.currency = currency
        self._prices = dict(prices)

    @classmethod
    def from_json(cls, text: str) -> Catalog:
        data: dict[str, Any] = json.loads(text, parse_float=_no_floats)
        prices: dict[tuple[str, str], Price] = {}
        for entry in data["entries"]:
            key = (entry["provider"], entry["model"])
            if key in prices:
                raise ValueError("duplicate price entry")
            prices[key] = _price(entry)
        return cls(data["catalog_version"], data["currency"], prices)

    def price(self, provider: str | None, model: str | None) -> Price | None:
        """The entry of this model, else the provider's entry for any model."""
        if provider is None:
            return None
        exact = self._prices.get((provider, model)) if model is not None else None
        return exact or self._prices.get((provider, ANY_MODEL))

    def is_local(self, provider: str | None, model: str | None) -> bool:
        price = self.price(provider, model)
        return price is not None and price.local

    def cost(
        self,
        provider: str | None,
        model: str | None,
        input_tokens: int | None,
        output_tokens: int | None,
    ) -> Cost:
        if provider is None:
            return Cost(None, "unknown", "no_provider", self.currency)
        price = self.price(provider, model)
        if price is None:
            return Cost(None, "unknown", "no_price_entry", self.currency)
        if price.local:  # Nothing is charged, whatever the number of tokens.
            return Cost(Decimal(0), "estimated", LOCAL_BASIS, self.currency)
        if input_tokens is None or output_tokens is None:
            return Cost(None, "unknown", "tokens_unknown", self.currency)
        with localcontext(prec=80):  # Exact: no rounding for any token count of the contract.
            amount = (
                input_tokens * price.input_per_million + output_tokens * price.output_per_million
            ).scaleb(-_PER_MILLION)
        return Cost(amount, "estimated", PRICE_BASIS, self.currency)


def add_costs(costs: list[Cost]) -> Cost:
    """The sum. One unknown part makes the sum unknown; its reason is kept.

    Amounts of different currencies are never added. A local call adds nothing in any currency.
    """
    if not costs:
        return Cost(None, "unknown", "no_usage")
    for cost in costs:
        if cost.amount is None:
            return cost
    charged = [cost for cost in costs if cost.basis != LOCAL_BASIS]
    currencies = {cost.currency for cost in charged or costs}
    if len(currencies) > 1:
        return Cost(None, "unknown", "mixed_currencies")
    with localcontext(prec=80):
        amount = sum((cost.amount for cost in costs if cost.amount is not None), Decimal(0))
    bases = {cost.basis for cost in charged} or {LOCAL_BASIS}
    return Cost(
        amount,
        "measured" if all(cost.state == "measured" for cost in costs) else "estimated",
        bases.pop() if len(bases) == 1 else MIXED_BASIS,
        currencies.pop(),
    )


def load_catalog(version: str = CURRENT_CATALOG) -> Catalog:
    """A catalog shipped with this package. The version is chosen in code, never by a caller."""
    source = files("driftwatch_ingest") / "pricing_catalogs" / f"{version}.json"
    catalog = Catalog.from_json(source.read_text(encoding="utf-8"))
    if catalog.version != version:
        raise ValueError("the catalog file holds another version")
    return catalog


def _price(entry: Mapping[str, Any]) -> Price:
    if entry["kind"] == "local":
        if set(entry) != {"provider", "model", "kind"}:
            raise ValueError("a local entry has no prices")
        return Price(local=True)
    if entry["kind"] != "metered" or set(entry) != {
        "provider",
        "model",
        "kind",
        "input_per_million",
        "output_per_million",
    }:
        raise ValueError("unknown form of a price entry")
    prices = [entry[name] for name in ("input_per_million", "output_per_million")]
    if not all(isinstance(price, str) for price in prices):
        raise ValueError("a price is written as text")
    amounts = [Decimal(price) for price in prices]
    if not all(amount.is_finite() and amount >= 0 for amount in amounts):
        raise ValueError("a price is zero or more")
    return Price(False, *amounts)


def _no_floats(_: str) -> float:
    raise ValueError("a price is written as text, because a float is not exact")
