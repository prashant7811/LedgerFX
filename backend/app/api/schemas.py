"""
Pydantic schemas for API request/response serialization.
Displays both original and converted amounts (Req #11).
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


# --- Purchase Order Schemas ---

class PurchaseOrderLineItemCreate(BaseModel):
    line_number: int
    description: str
    quantity: Decimal
    unit_price: Decimal
    total_price: Decimal


class PurchaseOrderCreate(BaseModel):
    po_number: str
    vendor_name: str
    vendor_id: Optional[str] = None
    currency: str = Field(..., min_length=3, max_length=3, description="ISO 4217 currency code")
    total_amount: Decimal
    tax_amount: Decimal = Decimal("0")
    subtotal_amount: Decimal
    po_date: date
    delivery_date: Optional[date] = None
    description: Optional[str] = None
    line_items: list[PurchaseOrderLineItemCreate] = []


class PurchaseOrderLineItemResponse(BaseModel):
    id: str
    line_number: int
    description: str
    quantity: Decimal
    unit_price: Decimal
    total_price: Decimal

    model_config = {"from_attributes": True}


class PurchaseOrderResponse(BaseModel):
    id: str
    po_number: str
    vendor_name: str
    vendor_id: Optional[str]
    currency: str
    total_amount: Decimal
    tax_amount: Decimal
    subtotal_amount: Decimal
    total_invoiced_amount: Decimal
    remaining_balance: Decimal
    po_date: date
    delivery_date: Optional[date]
    description: Optional[str]
    status: str
    line_items: list[PurchaseOrderLineItemResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PurchaseOrderBulkError(BaseModel):
    po_number: str
    reason: str


class PurchaseOrderBulkCreateResponse(BaseModel):
    created_count: int
    skipped_count: int
    created: list[PurchaseOrderResponse]
    errors: list[PurchaseOrderBulkError]


# --- Invoice Schemas ---

class InvoiceLineItemResponse(BaseModel):
    id: str
    line_number: int
    description: Optional[str]
    quantity: Optional[Decimal]
    unit_price: Optional[Decimal]
    total_price: Optional[Decimal]
    hsn_sac_code: Optional[str]
    original_currency: Optional[str]
    original_unit_price: Optional[Decimal]
    original_total_price: Optional[Decimal]

    model_config = {"from_attributes": True}


class CurrencyConversionInfo(BaseModel):
    """Conversion details shown in invoice response (Req #11)."""
    conversion_needed: bool
    source_currency: Optional[str] = None
    target_currency: Optional[str] = None
    exchange_rate: Optional[Decimal] = None
    exchange_rate_date: Optional[date] = None
    exchange_rate_provider: Optional[str] = None
    exchange_rate_date_policy: Optional[str] = None


class OriginalAmounts(BaseModel):
    """Original extracted amounts — never overwritten."""
    currency: Optional[str]
    subtotal: Optional[Decimal]
    tax_amount: Optional[Decimal]
    total_amount: Optional[Decimal]
    gst_rate: Optional[Decimal]


class ConvertedAmounts(BaseModel):
    """Converted amounts in PO currency (if conversion was needed)."""
    currency: Optional[str]
    subtotal: Optional[Decimal]
    tax_amount: Optional[Decimal]
    total_amount: Optional[Decimal]


class EffectiveAmounts(BaseModel):
    """Amounts used for PO matching (always in PO currency)."""
    currency: Optional[str]
    subtotal: Optional[Decimal]
    tax_amount: Optional[Decimal]
    total_amount: Optional[Decimal]


class InvoiceResponse(BaseModel):
    """
    Full invoice response showing original AND converted amounts (Req #11).
    """
    id: str
    invoice_number: Optional[str]
    vendor_name: Optional[str]
    vendor_id: Optional[str]

    # Original, converted, and effective amounts
    original_amounts: OriginalAmounts
    converted_amounts: Optional[ConvertedAmounts]
    effective_amounts: EffectiveAmounts
    conversion_info: CurrencyConversionInfo

    # Dates
    invoice_date: Optional[date]
    due_date: Optional[date]

    # PO reference
    po_number: Optional[str]
    po_id: Optional[str]

    # Status
    status: str
    review_reason: Optional[str]
    reviewer_notes: Optional[str]

    # Source
    source_filename: Optional[str]
    extraction_confidence: Optional[Decimal]

    # Line items
    line_items: list[InvoiceLineItemResponse] = []

    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_invoice(cls, invoice) -> "InvoiceResponse":
        """Build response from an Invoice model, structuring amounts clearly."""
        return cls(
            id=invoice.id,
            invoice_number=invoice.invoice_number,
            vendor_name=invoice.vendor_name,
            vendor_id=invoice.vendor_id,
            original_amounts=OriginalAmounts(
                currency=invoice.original_currency,
                subtotal=invoice.original_subtotal,
                tax_amount=invoice.original_tax_amount,
                total_amount=invoice.original_total_amount,
                gst_rate=invoice.original_gst_rate,
            ),
            converted_amounts=ConvertedAmounts(
                currency=invoice.target_currency,
                subtotal=invoice.converted_subtotal,
                tax_amount=invoice.converted_tax_amount,
                total_amount=invoice.converted_total_amount,
            ) if invoice.currency_conversion_needed else None,
            effective_amounts=EffectiveAmounts(
                currency=invoice.effective_currency,
                subtotal=invoice.effective_subtotal,
                tax_amount=invoice.effective_tax_amount,
                total_amount=invoice.effective_total_amount,
            ),
            conversion_info=CurrencyConversionInfo(
                conversion_needed=invoice.currency_conversion_needed,
                source_currency=invoice.original_currency if invoice.currency_conversion_needed else None,
                target_currency=invoice.target_currency if invoice.currency_conversion_needed else None,
                exchange_rate=invoice.exchange_rate,
                exchange_rate_date=invoice.exchange_rate_date,
                exchange_rate_provider=invoice.exchange_rate_provider,
                exchange_rate_date_policy=invoice.exchange_rate_date_policy,
            ),
            invoice_date=invoice.invoice_date,
            due_date=invoice.due_date,
            po_number=invoice.po_number,
            po_id=invoice.po_id,
            status=invoice.status.value if hasattr(invoice.status, 'value') else invoice.status,
            review_reason=invoice.review_reason,
            reviewer_notes=invoice.reviewer_notes,
            source_filename=invoice.source_filename,
            extraction_confidence=invoice.extraction_confidence,
            line_items=[
                InvoiceLineItemResponse.model_validate(li) for li in invoice.line_items
            ],
            created_at=invoice.created_at,
            updated_at=invoice.updated_at,
        )


# --- Validation Schemas ---

class ValidationRunResponse(BaseModel):
    id: str
    invoice_id: str
    po_id: Optional[str]
    result: str
    result_details: Optional[str]
    comparison_currency: str
    invoice_effective_total: Decimal
    po_total_amount: Optional[Decimal]
    po_remaining_balance: Optional[Decimal]
    amount_discrepancy: Optional[Decimal]
    discrepancy_percent: Optional[Decimal]
    within_tolerance: bool
    exchange_rate_used: Optional[Decimal]
    exchange_rate_date_policy: Optional[str]
    exchange_rate_provider: Optional[str]
    auto_approved: bool
    validation_context: Optional[dict]
    created_at: datetime

    model_config = {"from_attributes": True}


class CurrencyConversionRecordResponse(BaseModel):
    id: str
    invoice_id: str
    source_currency: str
    source_subtotal: Decimal
    source_tax_amount: Decimal
    source_total_amount: Decimal
    target_currency: str
    converted_subtotal: Decimal
    converted_tax_amount: Decimal
    converted_total_amount: Decimal
    exchange_rate: Decimal
    exchange_rate_date: date
    exchange_rate_provider: str
    exchange_rate_date_policy: str
    rounding_mode: str
    target_decimal_places: int
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Review Schemas ---

class ReviewAction(BaseModel):
    action: str = Field(..., pattern="^(approve|reject)$")
    reviewer_notes: Optional[str] = None


# --- Upload Response ---

class InvoiceUploadResponse(BaseModel):
    invoice_id: str
    status: str
    review_reason: Optional[str] = None
    original_amounts: OriginalAmounts
    converted_amounts: Optional[ConvertedAmounts] = None
    effective_amounts: Optional[EffectiveAmounts] = None
    conversion_info: Optional[CurrencyConversionInfo] = None
    match_result: Optional[str] = None
    match_details: Optional[str] = None


class InvoiceBatchItemResult(BaseModel):
    filename: str
    invoice_id: Optional[str] = None
    status: str
    review_reason: Optional[str] = None
    original_amounts: Optional[OriginalAmounts] = None
    converted_amounts: Optional[ConvertedAmounts] = None
    effective_amounts: Optional[EffectiveAmounts] = None
    conversion_info: Optional[CurrencyConversionInfo] = None
    match_result: Optional[str] = None
    match_details: Optional[str] = None
    error: Optional[str] = None


class InvoiceBatchSkippedItem(BaseModel):
    filename: str
    reason: str


class InvoiceBatchUploadResponse(BaseModel):
    total_files: int
    processed_count: int
    matched_count: int
    needs_review_count: int
    error_count: int
    skipped_count: int
    results: list[InvoiceBatchItemResult]
    skipped: list[InvoiceBatchSkippedItem]


# --- Matching Policy Settings ---

class MatchingSettingsResponse(BaseModel):
    po_amount_tolerance_percent: Decimal
    po_amount_tolerance_absolute: Optional[Decimal] = None
    auto_approve_on_match: bool
    allow_over_balance_within_tolerance: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class MatchingSettingsUpdate(BaseModel):
    po_amount_tolerance_percent: Decimal = Field(..., ge=0, le=100)
    po_amount_tolerance_absolute: Optional[Decimal] = Field(None, ge=0)
    auto_approve_on_match: bool = False
    allow_over_balance_within_tolerance: bool = True
