"""
Currency Conversion Engine — Deterministic backend calculations.

Requirement #4: Convert invoice amounts into PO currency before matching.
Requirement #8: Deterministic backend calculations — NEVER rely on Gemini for conversion.
Requirement #9: Currency-specific decimal precision and configurable rounding.
Requirement #7: Store original amounts, converted amounts, rate, date, and provider.
"""

import logging
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings, ExchangeRateDatePolicy, RoundingMode
from app.core.currency import round_currency, get_decimal_places
from app.models.invoice import Invoice
from app.models.currency_conversion import CurrencyConversionRecord
from app.services.exchange_rate_service import (
    ExchangeRateError,
    ExchangeRateResult,
    get_exchange_rate_provider,
    get_cached_rate,
)

logger = logging.getLogger(__name__)


class CurrencyConversionError(Exception):
    """Raised when currency conversion fails."""
    pass


class ConversionResult:
    """Result of converting invoice amounts to the PO currency."""
    def __init__(
        self,
        converted_subtotal: Decimal,
        converted_tax_amount: Decimal,
        converted_total_amount: Decimal,
        exchange_rate: Decimal,
        rate_date: date,
        provider: str,
        source_currency: str,
        target_currency: str,
        rounding_mode: str,
        decimal_places: int,
    ):
        self.converted_subtotal = converted_subtotal
        self.converted_tax_amount = converted_tax_amount
        self.converted_total_amount = converted_total_amount
        self.exchange_rate = exchange_rate
        self.rate_date = rate_date
        self.provider = provider
        self.source_currency = source_currency
        self.target_currency = target_currency
        self.rounding_mode = rounding_mode
        self.decimal_places = decimal_places


def _resolve_rate_date(
    invoice: Invoice,
    po_date: Optional[date] = None,
    custom_date: Optional[date] = None,
) -> date:
    """
    Determine which date to use for the exchange rate lookup
    based on the configured policy.
    """
    policy = settings.EXCHANGE_RATE_DATE_POLICY

    if policy == ExchangeRateDatePolicy.INVOICE_DATE:
        if invoice.invoice_date is None:
            raise CurrencyConversionError(
                "Invoice date is required for INVOICE_DATE rate policy"
            )
        return invoice.invoice_date

    elif policy == ExchangeRateDatePolicy.PROCESSING_DATE:
        return date.today()

    elif policy == ExchangeRateDatePolicy.PO_DATE:
        if po_date is None:
            raise CurrencyConversionError(
                "PO date is required for PO_DATE rate policy"
            )
        return po_date

    elif policy == ExchangeRateDatePolicy.CUSTOM:
        if custom_date is None:
            raise CurrencyConversionError(
                "Custom date must be provided for CUSTOM rate policy"
            )
        return custom_date

    else:
        raise CurrencyConversionError(f"Unknown rate date policy: {policy}")


def _convert_amount(
    amount: Decimal,
    rate: Decimal,
    target_currency: str,
    rounding_mode: Optional[RoundingMode] = None,
) -> Decimal:
    """
    Convert a single amount using the given exchange rate.
    Uses deterministic Decimal arithmetic — no floats.
    """
    if amount is None:
        return Decimal("0")
    converted = amount * rate
    return round_currency(converted, target_currency, rounding_mode)


async def convert_invoice_amounts(
    invoice: Invoice,
    target_currency: str,
    po_date: Optional[date] = None,
    custom_rate_date: Optional[date] = None,
    rounding_mode: Optional[RoundingMode] = None,
) -> ConversionResult:
    """
    Convert all invoice financial amounts from invoice currency to target (PO) currency.

    This is the ONLY place where currency conversion happens.
    - Uses deterministic Decimal arithmetic (Req #8)
    - Applies currency-specific precision (Req #9)
    - Never overwrites original amounts (validation rule)
    - Fetches rate from configured provider (Req #5)
    - Uses configured date policy (Req #6)

    Raises CurrencyConversionError if conversion cannot be performed.
    """
    source_currency = invoice.original_currency
    if not source_currency:
        raise CurrencyConversionError("Invoice has no currency set")

    if source_currency.upper() == target_currency.upper():
        raise CurrencyConversionError(
            "Source and target currencies are the same — no conversion needed"
        )

    # Resolve rate date per policy
    rate_date = _resolve_rate_date(invoice, po_date, custom_rate_date)

    # Fetch exchange rate from provider
    provider = get_exchange_rate_provider()
    try:
        rate_result: ExchangeRateResult = await get_cached_rate(
            provider, source_currency, target_currency, rate_date
        )
    except ExchangeRateError as e:
        raise CurrencyConversionError(
            f"Exchange rate unavailable for {source_currency}→{target_currency} "
            f"on {rate_date}: {e}"
        )

    # Validate rate
    if not rate_result.validate():
        raise CurrencyConversionError(
            f"Exchange rate validation failed: {rate_result}"
        )

    rate = rate_result.rate
    mode = rounding_mode or settings.DEFAULT_ROUNDING_MODE

    # --- Deterministic conversion ---
    converted_subtotal = _convert_amount(
        invoice.original_subtotal or Decimal("0"), rate, target_currency, mode
    )

    # Tax: Apply conversion per accounting policy
    if settings.CONVERT_TAX_AMOUNTS:
        converted_tax = _convert_amount(
            invoice.original_tax_amount or Decimal("0"), rate, target_currency, mode
        )
    else:
        # Keep tax in original currency (some policies require this)
        converted_tax = invoice.original_tax_amount or Decimal("0")

    converted_total = _convert_amount(
        invoice.original_total_amount or Decimal("0"), rate, target_currency, mode
    )

    logger.info(
        f"Converted invoice {invoice.id}: "
        f"{source_currency} {invoice.original_total_amount} → "
        f"{target_currency} {converted_total} "
        f"(rate={rate}, date={rate_date}, provider={rate_result.provider})"
    )

    return ConversionResult(
        converted_subtotal=converted_subtotal,
        converted_tax_amount=converted_tax,
        converted_total_amount=converted_total,
        exchange_rate=rate,
        rate_date=rate_date,
        provider=rate_result.provider,
        source_currency=source_currency,
        target_currency=target_currency,
        rounding_mode=mode.value,
        decimal_places=get_decimal_places(target_currency),
    )


def apply_conversion_to_invoice(
    db: Session,
    invoice: Invoice,
    conversion: ConversionResult,
) -> CurrencyConversionRecord:
    """
    Apply conversion results to the invoice and create an audit record.

    IMPORTANT: Original amounts are NEVER overwritten.
    Converted amounts are stored in separate fields.
    Effective amounts (used for PO matching) are set to the converted values.
    """
    # Store converted amounts (original fields remain untouched)
    invoice.target_currency = conversion.target_currency
    invoice.converted_subtotal = conversion.converted_subtotal
    invoice.converted_tax_amount = conversion.converted_tax_amount
    invoice.converted_total_amount = conversion.converted_total_amount

    # Store exchange rate details
    invoice.exchange_rate = conversion.exchange_rate
    invoice.exchange_rate_date = conversion.rate_date
    invoice.exchange_rate_provider = conversion.provider
    invoice.exchange_rate_date_policy = settings.EXCHANGE_RATE_DATE_POLICY.value
    invoice.currency_conversion_needed = True

    # Set effective amounts to converted values (these are used for PO matching)
    invoice.effective_subtotal = conversion.converted_subtotal
    invoice.effective_tax_amount = conversion.converted_tax_amount
    invoice.effective_total_amount = conversion.converted_total_amount
    invoice.effective_currency = conversion.target_currency

    # Create immutable audit record
    record = CurrencyConversionRecord(
        invoice_id=invoice.id,
        source_currency=conversion.source_currency,
        source_subtotal=invoice.original_subtotal or Decimal("0"),
        source_tax_amount=invoice.original_tax_amount or Decimal("0"),
        source_total_amount=invoice.original_total_amount or Decimal("0"),
        target_currency=conversion.target_currency,
        converted_subtotal=conversion.converted_subtotal,
        converted_tax_amount=conversion.converted_tax_amount,
        converted_total_amount=conversion.converted_total_amount,
        exchange_rate=conversion.exchange_rate,
        exchange_rate_date=conversion.rate_date,
        exchange_rate_provider=conversion.provider,
        exchange_rate_date_policy=settings.EXCHANGE_RATE_DATE_POLICY.value,
        rounding_mode=conversion.rounding_mode,
        target_decimal_places=conversion.decimal_places,
    )

    db.add(record)
    return record


def set_effective_amounts_no_conversion(invoice: Invoice) -> None:
    """
    When invoice currency matches PO currency, set effective amounts
    directly from original values. No conversion needed.
    """
    invoice.currency_conversion_needed = False
    invoice.target_currency = invoice.original_currency
    invoice.effective_subtotal = invoice.original_subtotal
    invoice.effective_tax_amount = invoice.original_tax_amount
    invoice.effective_total_amount = invoice.original_total_amount
    invoice.effective_currency = invoice.original_currency
