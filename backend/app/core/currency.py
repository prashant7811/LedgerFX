"""
Currency utilities: ISO 4217 decimal precision, formatting, and validation.
Deterministic decimal arithmetic — no floats for money.
"""

from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_DOWN, ROUND_HALF_EVEN, ROUND_CEILING, ROUND_FLOOR
from typing import Optional

from app.core.config import settings, RoundingMode


# ISO 4217 standard minor unit digits (exponent).
# Currencies not listed default to 2.
ISO_4217_DECIMALS: dict[str, int] = {
    # Zero-decimal currencies
    "BIF": 0, "CLP": 0, "DJF": 0, "GNF": 0, "ISK": 0, "JPY": 0,
    "KMF": 0, "KRW": 0, "PYG": 0, "RWF": 0, "UGX": 0, "VND": 0,
    "VUV": 0, "XAF": 0, "XOF": 0, "XPF": 0,
    # Three-decimal currencies
    "BHD": 3, "IQD": 3, "JOD": 3, "KWD": 3, "LYD": 3, "OMR": 3, "TND": 3,
    # Standard two-decimal (a sample — most currencies)
    "USD": 2, "EUR": 2, "GBP": 2, "INR": 2, "AUD": 2, "CAD": 2,
    "CHF": 2, "CNY": 2, "SGD": 2, "HKD": 2, "MXN": 2, "BRL": 2,
    "ZAR": 2, "SEK": 2, "NOK": 2, "DKK": 2, "NZD": 2, "THB": 2,
    "MYR": 2, "PHP": 2, "IDR": 2, "AED": 2, "SAR": 2, "TWD": 2,
    "PLN": 2, "TRY": 2, "RUB": 2, "CZK": 2, "HUF": 2, "ILS": 2,
    "ARS": 2, "COP": 2, "EGP": 2, "NGN": 2, "KES": 2, "PKR": 2,
    "BDT": 2, "LKR": 2, "NPR": 2, "MMK": 2,
}

# Map our RoundingMode enum to Python decimal rounding modes
_ROUNDING_MAP = {
    RoundingMode.HALF_UP: ROUND_HALF_UP,
    RoundingMode.HALF_DOWN: ROUND_HALF_DOWN,
    RoundingMode.HALF_EVEN: ROUND_HALF_EVEN,
    RoundingMode.CEILING: ROUND_CEILING,
    RoundingMode.FLOOR: ROUND_FLOOR,
}


def get_decimal_places(currency_code: str) -> int:
    """
    Get the number of decimal places for a currency.
    Checks config overrides first, then ISO 4217, defaults to 2.
    """
    code = currency_code.upper()
    # Config overrides take priority
    if code in settings.CURRENCY_DECIMAL_OVERRIDES:
        return settings.CURRENCY_DECIMAL_OVERRIDES[code]
    return ISO_4217_DECIMALS.get(code, 2)


def round_currency(
    amount: Decimal,
    currency_code: str,
    rounding_mode: Optional[RoundingMode] = None,
) -> Decimal:
    """
    Round a Decimal amount to the appropriate precision for the given currency.
    Uses the configured rounding mode unless overridden.
    """
    places = get_decimal_places(currency_code)
    mode = rounding_mode or settings.DEFAULT_ROUNDING_MODE
    quantize_str = Decimal(10) ** -places  # e.g., Decimal('0.01') for 2 places
    return amount.quantize(quantize_str, rounding=_ROUNDING_MAP[mode])


def validate_currency_code(code: str) -> bool:
    """Check if a string looks like a valid ISO 4217 currency code."""
    if not code or not isinstance(code, str):
        return False
    code = code.upper().strip()
    return len(code) == 3 and code.isalpha()


def format_currency(amount: Decimal, currency_code: str) -> str:
    """Format a decimal amount with the correct precision for display."""
    places = get_decimal_places(currency_code)
    fmt = f"{{:,.{places}f}}"
    return f"{currency_code} {fmt.format(amount)}"
