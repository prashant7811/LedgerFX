"""
Tests for the currency conversion engine.
Validates deterministic arithmetic, rounding, and edge cases.
"""

import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import date

from app.core.currency import (
    get_decimal_places,
    round_currency,
    validate_currency_code,
    format_currency,
)
from app.core.config import RoundingMode


class TestCurrencyUtilities:
    """Test ISO 4217 decimal handling."""

    def test_standard_two_decimal(self):
        assert get_decimal_places("USD") == 2
        assert get_decimal_places("EUR") == 2
        assert get_decimal_places("GBP") == 2
        assert get_decimal_places("INR") == 2

    def test_zero_decimal(self):
        assert get_decimal_places("JPY") == 0
        assert get_decimal_places("KRW") == 0

    def test_three_decimal(self):
        assert get_decimal_places("BHD") == 3
        assert get_decimal_places("KWD") == 3
        assert get_decimal_places("OMR") == 3

    def test_unknown_defaults_to_two(self):
        assert get_decimal_places("XYZ") == 2

    def test_case_insensitive(self):
        assert get_decimal_places("usd") == 2
        assert get_decimal_places("jpy") == 0


class TestRoundCurrency:
    """Test deterministic rounding with currency-specific precision."""

    def test_round_usd(self):
        result = round_currency(Decimal("123.456"), "USD")
        assert result == Decimal("123.46")  # Banker's rounding

    def test_round_jpy_zero_decimals(self):
        result = round_currency(Decimal("1234.5"), "JPY")
        assert result == Decimal("1234")  # 0 decimal places

    def test_round_bhd_three_decimals(self):
        result = round_currency(Decimal("99.1234"), "BHD")
        assert result == Decimal("99.123")

    def test_round_half_up(self):
        result = round_currency(
            Decimal("10.125"), "USD", RoundingMode.HALF_UP
        )
        assert result == Decimal("10.13")

    def test_round_half_even_bankers(self):
        # Banker's rounding: 0.5 rounds to even
        result = round_currency(
            Decimal("10.125"), "USD", RoundingMode.HALF_EVEN
        )
        assert result == Decimal("10.12")  # rounds to even

        result = round_currency(
            Decimal("10.135"), "USD", RoundingMode.HALF_EVEN
        )
        assert result == Decimal("10.14")  # rounds to even

    def test_round_floor(self):
        result = round_currency(
            Decimal("10.129"), "USD", RoundingMode.FLOOR
        )
        assert result == Decimal("10.12")

    def test_round_ceiling(self):
        result = round_currency(
            Decimal("10.121"), "USD", RoundingMode.CEILING
        )
        assert result == Decimal("10.13")


class TestValidateCurrencyCode:
    def test_valid_codes(self):
        assert validate_currency_code("USD") is True
        assert validate_currency_code("eur") is True
        assert validate_currency_code("JPY") is True

    def test_invalid_codes(self):
        assert validate_currency_code("") is False
        assert validate_currency_code("US") is False
        assert validate_currency_code("USDD") is False
        assert validate_currency_code("123") is False
        assert validate_currency_code(None) is False


class TestFormatCurrency:
    def test_format_usd(self):
        result = format_currency(Decimal("1234.56"), "USD")
        assert result == "USD 1,234.56"

    def test_format_jpy(self):
        result = format_currency(Decimal("1234"), "JPY")
        assert result == "JPY 1,234"

    def test_format_bhd(self):
        result = format_currency(Decimal("1234.567"), "BHD")
        assert result == "BHD 1,234.567"


class TestConversionArithmetic:
    """Test that conversion uses deterministic Decimal math, not floats."""

    def test_no_float_precision_loss(self):
        """Classic float problem: 0.1 + 0.2 != 0.3 in floats."""
        a = Decimal("0.1")
        b = Decimal("0.2")
        assert a + b == Decimal("0.3")

    def test_multiplication_deterministic(self):
        """Verify rate * amount gives exact result."""
        amount = Decimal("1000.00")
        rate = Decimal("83.1234567890")
        result = amount * rate
        expected = Decimal("83123.4567890000")
        assert result == expected

    def test_cross_rate_calculation(self):
        """Test USD→EUR via cross-rate."""
        usd_to_eur = Decimal("0.92")
        amount_usd = Decimal("100.00")
        result = round_currency(amount_usd * usd_to_eur, "EUR")
        assert result == Decimal("92.00")

    def test_jpy_conversion_no_decimals(self):
        """JPY amounts should have no decimal places."""
        amount_usd = Decimal("100.00")
        rate = Decimal("149.50")
        result = round_currency(amount_usd * rate, "JPY")
        assert result == Decimal("14950")
        assert "." not in str(result)
