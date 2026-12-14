"""Test/fixed-price implementation of the external share price function.

Isolated in its own module so it can be swapped out for a real market data
provider without touching backend logic.
"""

from __future__ import annotations


FIXED_PRICES: dict[str, float] = {
    "AAPL": 190.0,
    "TSLA": 250.0,
    "GOOGL": 140.0,
}


def get_share_price(symbol: str) -> float:
    """Return the current fixed price for *symbol*.

    Raises:
        ValueError: if the symbol is unknown to this test provider.
    """
    key = symbol.strip().upper()
    try:
        return FIXED_PRICES[key]
    except KeyError:
        raise ValueError(f"Unknown symbol: {symbol!r}") from None