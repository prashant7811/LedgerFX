"""
Invoice Processing Pipeline — Orchestrates the full flow:
  Upload → Gemini Extraction → Currency Conversion → PO Matching → Status Update

This is the main entry point for processing an invoice.
"""

import logging
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.invoice import Invoice, InvoiceLineItem, InvoiceStatus
from app.models.purchase_order import PurchaseOrder
from app.services.gemini_extraction_service import (
    extract_invoice_data,
    ExtractedInvoiceData,
    ExtractionError,
)
from app.services.conversion_service import (
    convert_invoice_amounts,
    apply_conversion_to_invoice,
    set_effective_amounts_no_conversion,
    CurrencyConversionError,
)
from app.services.matching_service import (
    validate_invoice_against_po,
    record_validation_run,
    update_po_balance,
    MatchResult,
    ValidationResult,
)

logger = logging.getLogger(__name__)


class PipelineResult:
    """Full result of the invoice processing pipeline."""
    def __init__(
        self,
        invoice: Invoice,
        extraction_data: Optional[ExtractedInvoiceData] = None,
        match_result: Optional[MatchResult] = None,
        status: InvoiceStatus = InvoiceStatus.ERROR,
        error: Optional[str] = None,
        review_reason: Optional[str] = None,
    ):
        self.invoice = invoice
        self.extraction_data = extraction_data
        self.match_result = match_result
        self.status = status
        self.error = error
        self.review_reason = review_reason


async def process_invoice(
    db: Session,
    file_path: str,
    filename: str,
    po_number: Optional[str] = None,
) -> PipelineResult:
    """
    Full invoice processing pipeline.

    Steps:
    1. Create invoice record
    2. Extract data using Gemini
    3. Look up referenced PO
    4. Currency conversion (if needed)
    5. PO matching and validation
    6. Status update and balance tracking
    """
    # Step 1: Create invoice record
    invoice = Invoice(
        source_filename=filename,
        source_file_path=file_path,
        status=InvoiceStatus.PENDING_EXTRACTION,
    )
    db.add(invoice)
    db.flush()

    # Step 2: Extract data using Gemini
    try:
        extraction = await extract_invoice_data(file_path)
    except ExtractionError as e:
        invoice.status = InvoiceStatus.ERROR
        invoice.review_reason = f"Extraction failed: {e}"
        db.commit()
        return PipelineResult(
            invoice=invoice,
            status=InvoiceStatus.ERROR,
            error=str(e),
        )

    # Validate extraction
    issues = extraction.validate()
    if issues:
        invoice.status = InvoiceStatus.NEEDS_REVIEW
        invoice.review_reason = f"Extraction issues: {'; '.join(issues)}"
        _apply_extraction_to_invoice(invoice, extraction)
        db.commit()
        return PipelineResult(
            invoice=invoice,
            extraction_data=extraction,
            status=InvoiceStatus.NEEDS_REVIEW,
            review_reason=invoice.review_reason,
        )

    # Apply extracted data
    _apply_extraction_to_invoice(invoice, extraction)
    invoice.status = InvoiceStatus.EXTRACTED

    # Step 2b: Duplicate invoice check (by normalized invoice_number)
    if extraction.invoice_number:
        normalized_inv_num = extraction.invoice_number.strip().lower()
        duplicate = (
            db.query(Invoice)
            .filter(
                Invoice.id != invoice.id,
                func.lower(func.trim(Invoice.invoice_number)) == normalized_inv_num,
                Invoice.status.notin_([InvoiceStatus.REJECTED, InvoiceStatus.ERROR]),
            )
            .first()
        )
        if duplicate is not None:
            invoice.status = InvoiceStatus.REJECTED
            invoice.review_reason = (
                f"Duplicate invoice detected: '{extraction.invoice_number}' "
                f"was already processed (Invoice ID: {duplicate.id})."
            )
            db.commit()
            return PipelineResult(
                invoice=invoice,
                extraction_data=extraction,
                status=InvoiceStatus.REJECTED,
                review_reason=invoice.review_reason,
            )

    # Use PO from extraction if not provided explicitly
    effective_po_number = po_number or extraction.po_number

    # Step 3: Look up PO (lock row to prevent concurrent overspending)
    po: Optional[PurchaseOrder] = None
    if effective_po_number:
        po = db.query(PurchaseOrder).filter(
            PurchaseOrder.po_number == effective_po_number
        ).with_for_update().first()

        if po is None:
            invoice.status = InvoiceStatus.NEEDS_REVIEW
            invoice.review_reason = f"PO not found: {effective_po_number}"
            db.commit()

            # Still record a validation run for the failed lookup
            match_result = MatchResult(
                result=ValidationResult.FAIL_PO_NOT_FOUND,
                details=f"Purchase Order '{effective_po_number}' not found in the system.",
                invoice_effective_total=invoice.original_total_amount or Decimal("0"),
                po_total=None,
                po_remaining_balance=None,
                discrepancy=None,
                discrepancy_percent=None,
                within_tolerance=False,
                comparison_currency=invoice.original_currency or "UNKNOWN",
            )
            record_validation_run(db, invoice, None, match_result)
            db.commit()
            return PipelineResult(
                invoice=invoice,
                extraction_data=extraction,
                match_result=match_result,
                status=InvoiceStatus.NEEDS_REVIEW,
                review_reason=invoice.review_reason,
            )

        invoice.po_number = po.po_number
        invoice.po_id = po.id
    else:
        # No PO reference — cannot match
        invoice.status = InvoiceStatus.NEEDS_REVIEW
        invoice.review_reason = "No PO reference found on invoice"
        # Set effective amounts even without PO
        set_effective_amounts_no_conversion(invoice)
        db.commit()
        return PipelineResult(
            invoice=invoice,
            extraction_data=extraction,
            status=InvoiceStatus.NEEDS_REVIEW,
            review_reason=invoice.review_reason,
        )

    # Step 4: Currency conversion (if needed)
    # Requirement #3: Same currency → no conversion
    # Requirement #4: Different currencies → convert BEFORE matching
    conversion_record_id = None

    invoice_currency = (invoice.original_currency or "").upper()
    po_currency = po.currency.upper()

    if invoice_currency == po_currency:
        # Same currency — no conversion needed
        set_effective_amounts_no_conversion(invoice)
        logger.info(
            f"Invoice {invoice.id}: Same currency ({invoice_currency}), no conversion needed"
        )
    else:
        # Different currencies — convert invoice amounts to PO currency
        invoice.status = InvoiceStatus.PENDING_CONVERSION
        try:
            conversion = await convert_invoice_amounts(
                invoice=invoice,
                target_currency=po_currency,
                po_date=po.po_date,
            )
            record = apply_conversion_to_invoice(db, invoice, conversion)
            conversion_record_id = record.id
            invoice.status = InvoiceStatus.CONVERTED
            logger.info(
                f"Invoice {invoice.id}: Converted {invoice_currency}→{po_currency} "
                f"@ {conversion.exchange_rate}"
            )
        except CurrencyConversionError as e:
            # Requirement #10: If rate unavailable → NEEDS_REVIEW
            invoice.status = InvoiceStatus.NEEDS_REVIEW
            invoice.review_reason = f"Currency conversion failed: {e}"
            db.commit()

            match_result = MatchResult(
                result=ValidationResult.FAIL_CURRENCY_CONVERSION_ERROR,
                details=f"Currency conversion failed ({invoice_currency}→{po_currency}): {e}",
                invoice_effective_total=invoice.original_total_amount or Decimal("0"),
                po_total=po.total_amount,
                po_remaining_balance=po.remaining_balance,
                discrepancy=None,
                discrepancy_percent=None,
                within_tolerance=False,
                comparison_currency=po_currency,
            )
            record_validation_run(db, invoice, po, match_result)
            db.commit()
            return PipelineResult(
                invoice=invoice,
                extraction_data=extraction,
                match_result=match_result,
                status=InvoiceStatus.NEEDS_REVIEW,
                review_reason=invoice.review_reason,
            )

    # Step 5: PO matching and validation
    invoice.status = InvoiceStatus.PENDING_MATCHING

    match_result = validate_invoice_against_po(db, invoice, po)
    validation = record_validation_run(db, invoice, po, match_result, conversion_record_id)

    # Step 6: Update status based on result
    if match_result.result == ValidationResult.PASS:
        invoice.status = InvoiceStatus.MATCHED
        # Update PO balance
        update_po_balance(db, po, invoice.effective_total_amount)
    elif match_result.result == ValidationResult.NEEDS_REVIEW:
        invoice.status = InvoiceStatus.NEEDS_REVIEW
        invoice.review_reason = match_result.details
    else:
        invoice.status = InvoiceStatus.NEEDS_REVIEW
        invoice.review_reason = match_result.details

    db.commit()

    return PipelineResult(
        invoice=invoice,
        extraction_data=extraction,
        match_result=match_result,
        status=invoice.status,
        review_reason=invoice.review_reason,
    )


def _apply_extraction_to_invoice(invoice: Invoice, data: ExtractedInvoiceData) -> None:
    """
    Apply Gemini extraction data to invoice record.
    Sets ORIGINAL fields only — never touches converted/effective fields.
    """
    invoice.invoice_number = data.invoice_number
    invoice.vendor_name = data.vendor_name
    invoice.vendor_id = data.vendor_id

    # Original currency and amounts (Req: never overwrite originals)
    invoice.original_currency = data.currency
    invoice.original_subtotal = data.subtotal
    invoice.original_tax_amount = data.tax_amount
    invoice.original_total_amount = data.total_amount
    invoice.original_gst_rate = data.gst_rate

    # Dates
    if data.invoice_date:
        try:
            invoice.invoice_date = date.fromisoformat(data.invoice_date)
        except ValueError:
            pass
    if data.due_date:
        try:
            invoice.due_date = date.fromisoformat(data.due_date)
        except ValueError:
            pass

    # PO reference
    if data.po_number:
        invoice.po_number = data.po_number

    # Gemini metadata
    invoice.gemini_raw_response = data.raw_response
    invoice.extraction_confidence = (
        Decimal(str(data.confidence)) if data.confidence is not None else None
    )

    # Line items
    for item_data in data.line_items:
        line_item = InvoiceLineItem(
            invoice_id=invoice.id,
            line_number=item_data.get("line_number", 0),
            description=item_data.get("description"),
            quantity=item_data.get("quantity"),
            unit_price=item_data.get("unit_price"),
            total_price=item_data.get("total_price"),
            hsn_sac_code=item_data.get("hsn_sac_code"),
            original_currency=data.currency,
            original_unit_price=item_data.get("unit_price"),
            original_total_price=item_data.get("total_price"),
        )
        invoice.line_items.append(line_item)
