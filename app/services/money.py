"""Money helpers. Prices are integer cents everywhere to avoid float errors."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

MAX_PRICE_CENTS = 5_000_000_000  # 50,000,000.00: room for whole-unit currencies such as Uzbek so'm

NBSP = "\u00a0"


@dataclass(frozen=True)
class Currency:
    """How prices are shown: "$12.50" (symbol first, 2 decimals) or "45 000 so'm" (symbol after, 0 decimals)."""

    symbol: str = "$"
    decimals: int = 2
    after: bool = False


def format_money(cents: int, currency: str | Currency = "$") -> str:
    cur = currency if isinstance(currency, Currency) else Currency(currency)
    sign = "-" if cents < 0 else ""
    units, rest = divmod(abs(cents), 100)
    if cur.decimals == 0:
        units += rest >= 50
        amount = f"{units:,}".replace(",", NBSP)
    else:
        amount = f"{units}.{rest:02d}"
    return f"{sign}{amount}{NBSP}{cur.symbol}" if cur.after else f"{sign}{cur.symbol}{amount}"


def parse_price(text: str) -> int | None:
    """Parse '12.5' / '12,50' into cents. Returns None when invalid, zero or absurd."""
    cleaned = text.strip().replace(",", ".").replace(" ", "").replace(NBSP, "")
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not value.is_finite() or value <= 0:
        return None
    cents = int((value * 100).to_integral_value())
    if cents <= 0 or cents > MAX_PRICE_CENTS:
        return None
    return cents
