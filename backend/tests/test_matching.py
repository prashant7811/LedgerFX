"""
Tests for PO matching and validation.
Verifies all comparisons use PO currency (Req #12).
"""

import pytest
from decimal import Decimal
from unittest.mock import MagicMock

from app.core.config import settings
from app.models.invoice import Invoice, InvoiceStatus
from app.models.purchase_order import PurchaseOrder
from app.services.matching_service import (
    validate_invoice_against_po,
    _check_tolerance,
    ValidationResult,
)


def _make_invoice(**kwargs) -> Invoice:
    """Create a mock Invoice with defaults."""
    defaults = {
        "id": "test-inv-001",
        "invoice_number": "INV-001",
        "original_currency": "USD",
        "original_total_amount": Decimal("1000.00"),
        "effective_currency": "USD",
        "effective_total_amount": Decimal("1000.00"),
        "effective_subtotal": Decimal("900.00"),
        "effective_tax_amount": Decimal("100.00"),
        "currency_conversion_needed": False,
        "exchange_rate": None,
        "exchange_rate_date_policy": None,
        "exchange_rate_provider": None,
        "status": InvoiceStatus.PENDING_MATCHING,
    }
    defaults.update(kwargs)
    inv = MagicMock(spec=Invoice)
    for k, v in defaults.items():
        setattr(inv, k, v)
    return inv


def _make_po(**kwargs) -> PurchaseOrder:
    """Create a mock PurchaseOrder with defaults."""
    defaults = {
        "id": "test-po-001",
        "po_number": "PO-001",
        "currency": "USD",
        "total_amount": Decimal("1000.00"),
        "remaining_balance": Decimal("1000.00"),
        "total_invoiced_amount": Decimal("0"),
    }
    defaults.update(kwargs)
    po = MagicMock(spec=PurchaseOrder)
    for k, v in defaults.items():
        setattr(po, k, v)
    return po


class TestPOMatching:
    """Test PO matching logic."""

    def test_exact_match(self):
        """Invoice total exactly matches PO total → PASS."""
        db = MagicMock()
        invoice = _make_invoice()
        po = _make_po()

        result = validate_invoice_against_po(db, invoice, po)
        assert result.result == ValidationResult.PASS
        assert result.comparison_currency == "USD"

    def test_cross_currency_match_after_conversion(self):
        """Invoice in EUR, converted to USD, matches PO in USD."""
        db = MagicMock()
        invoice = _make_invoice(
            original_currency="EUR",
            original_total_amount=Decimal("920.00"),
            effective_currency="USD",
            effective_total_amount=Decimal("1000.00"),
            currency_conversion_needed=True,
            exchange_rate=Decimal("1.0869565"),
        )
        po = _make_po(currency="USD", total_amount=Decimal("1000.00"))

        result = validate_invoice_against_po(db, invoice, po)
        assert result.result == ValidationResult.PASS
        assert result.comparison_currency == "USD"

    def test_currency_mismatch_before_conversion(self):
        """Effective currency doesn't match PO → FAIL."""
        db = MagicMock()
        invoice = _make_invoice(
            effective_currency="EUR",  # Not converted to PO currency yet
        )
        po = _make_po(currency="USD")

        result = validate_invoice_against_po(db, invoice, po)
        assert result.result == ValidationResult.FAIL_CURRENCY_CONVERSION_ERROR

    def test_exceeds_po_balance(self):
        """Invoice amount exceeds remaining PO balance."""
        db = MagicMock()
        invoice = _make_invoice(effective_total_amount=Decimal("1500.00"))
        po = _make_po(
            total_amount=Decimal("2000.00"),
            remaining_balance=Decimal("1000.00"),
            total_invoiced_amount=Decimal("1000.00"),
        )

        result = validate_invoice_against_po(db, invoice, po)
        assert result.result == ValidationResult.FAIL_EXCEEDS_PO_BALANCE

    def test_within_tolerance_needs_review(self):
        """
        Invoice within tolerance but auto-approve disabled → NEEDS_REVIEW.
        Requirement: Do NOT auto-approve solely because converted amount is within tolerance.
        """
        db = MagicMock()
        # 1% difference
        invoice = _make_invoice(effective_total_amount=Decimal("1010.00"))
        po = _make_po(total_amount=Decimal("1000.00"), remaining_balance=Decimal("1100.00"))

        # Ensure auto-approve is off (default)
        original = settings.AUTO_APPROVE_ON_MATCH
        settings.AUTO_APPROVE_ON_MATCH = False
        try:
            result = validate_invoice_against_po(db, invoice, po)
            assert result.result == ValidationResult.NEEDS_REVIEW
            assert result.within_tolerance is True
        finally:
            settings.AUTO_APPROVE_ON_MATCH = original

    def test_exceeds_tolerance(self):
        """Invoice amount differs more than tolerance → FAIL."""
        db = MagicMock()
        invoice = _make_invoice(effective_total_amount=Decimal("1050.00"))
        po = _make_po(total_amount=Decimal("1000.00"), remaining_balance=Decimal("1100.00"))

        result = validate_invoice_against_po(db, invoice, po)
        assert result.result == ValidationResult.FAIL_AMOUNT_MISMATCH

    def test_no_effective_currency_needs_review(self):
        """Missing effective currency → NEEDS_REVIEW."""
        db = MagicMock()
        invoice = _make_invoice(effective_currency=None)
        po = _make_po()

        result = validate_invoice_against_po(db, invoice, po)
        assert result.result == ValidationResult.NEEDS_REVIEW


class TestToleranceCheck:
    def test_within_percent_tolerance(self):
        assert _check_tolerance(Decimal("15"), Decimal("1.5"), "USD") is True

    def test_exceeds_percent_tolerance(self):
        assert _check_tolerance(Decimal("50"), Decimal("5.0"), "USD") is False

    def test_zero_discrepancy(self):
        assert _check_tolerance(Decimal("0"), Decimal("0"), "USD") is True


class TestMultiCurrencyScenarios:
    """Integration-style tests for multi-currency scenarios."""

    def test_inr_invoice_against_usd_po(self):
        """INR invoice converted to USD for matching against USD PO."""
        db = MagicMock()
        invoice = _make_invoice(
            original_currency="INR",
            original_total_amount=Decimal("83000.00"),
            effective_currency="USD",
            effective_total_amount=Decimal("1000.00"),  # After conversion
            currency_conversion_needed=True,
            exchange_rate=Decimal("0.012048"),
        )
        po = _make_po(currency="USD", total_amount=Decimal("1000.00"))

        result = validate_invoice_against_po(db, invoice, po)
        assert result.result == ValidationResult.PASS

    def test_eur_invoice_against_gbp_po(self):
        """EUR invoice vs GBP PO — cross-rate conversion."""
        db = MagicMock()
        invoice = _make_invoice(
            original_currency="EUR",
            original_total_amount=Decimal("1000.00"),
            effective_currency="GBP",
            effective_total_amount=Decimal("860.00"),
            currency_conversion_needed=True,
            exchange_rate=Decimal("0.86"),
        )
        po = _make_po(
            currency="GBP",
            total_amount=Decimal("860.00"),
            remaining_balance=Decimal("860.00"),
        )

        result = validate_invoice_against_po(db, invoice, po)
        assert result.result == ValidationResult.PASS

    def test_jpy_invoice_zero_decimal_matching(self):
        """JPY invoice → USD PO. JPY has zero decimal places."""
        db = MagicMock()
        invoice = _make_invoice(
            original_currency="JPY",
            original_total_amount=Decimal("150000"),
            effective_currency="USD",
            effective_total_amount=Decimal("1003.34"),
            currency_conversion_needed=True,
            exchange_rate=Decimal("0.00668893"),
        )
        po = _make_po(currency="USD", total_amount=Decimal("1000.00"), remaining_balance=Decimal("1100.00"))

        result = validate_invoice_against_po(db, invoice, po)
        # 0.334% difference — within tolerance
        assert result.within_tolerance is True
