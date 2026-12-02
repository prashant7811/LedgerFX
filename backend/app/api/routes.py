"""
API Endpoints — Invoice processing, PO management, review screens.

Requirement #11: Display original and converted amounts in invoice details and review screens.
"""

import asyncio
import io
import json
import logging
import os
import uuid
import zipfile
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.models.database import get_db, SessionLocal
from app.models.invoice import Invoice, InvoiceLineItem, InvoiceStatus
from app.models.purchase_order import PurchaseOrder, PurchaseOrderLineItem
from app.models.currency_conversion import CurrencyConversionRecord
from app.models.validation_run import ValidationRun
from app.api.schemas import (
    PurchaseOrderCreate,
    PurchaseOrderResponse,
    PurchaseOrderBulkCreateResponse,
    PurchaseOrderBulkError,
    InvoiceResponse,
    InvoiceUploadResponse,
    InvoiceBatchItemResult,
    InvoiceBatchSkippedItem,
    InvoiceBatchUploadResponse,
    OriginalAmounts,
    ConvertedAmounts,
    EffectiveAmounts,
    CurrencyConversionInfo,
    ValidationRunResponse,
    CurrencyConversionRecordResponse,
    ReviewAction,
    MatchingSettingsResponse,
    MatchingSettingsUpdate,
)
from app.services.pipeline_service import process_invoice
from app.services.matching_service import get_matching_settings, update_matching_settings

logger = logging.getLogger(__name__)

router = APIRouter()

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ==============================
#  Purchase Orders
# ==============================

def _build_purchase_order(po_data: PurchaseOrderCreate, db: Session) -> PurchaseOrder:
    """Validate and construct a PurchaseOrder (with optional line items) without committing."""
    currency = po_data.currency.upper().strip()
    if len(currency) != 3 or not currency.isalpha():
        raise ValueError(f"Invalid currency code: {po_data.currency}")

    existing = db.query(PurchaseOrder).filter(
        PurchaseOrder.po_number == po_data.po_number
    ).first()
    if existing:
        raise FileExistsError(f"PO {po_data.po_number} already exists")

    po = PurchaseOrder(
        po_number=po_data.po_number,
        vendor_name=po_data.vendor_name,
        vendor_id=po_data.vendor_id,
        currency=currency,
        total_amount=po_data.total_amount,
        tax_amount=po_data.tax_amount,
        subtotal_amount=po_data.subtotal_amount,
        remaining_balance=po_data.total_amount,  # Initially, full amount is remaining
        po_date=po_data.po_date,
        delivery_date=po_data.delivery_date,
        description=po_data.description,
    )
    for item in po_data.line_items:
        po.line_items.append(
            PurchaseOrderLineItem(
                line_number=item.line_number,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                total_price=item.total_price,
            )
        )
    return po


def _bulk_create_purchase_orders(
    po_list: list[PurchaseOrderCreate], db: Session
) -> PurchaseOrderBulkCreateResponse:
    """Create multiple purchase orders, skipping duplicates/invalid entries and reporting them."""
    created_pos: list[PurchaseOrder] = []
    errors: list[PurchaseOrderBulkError] = []
    seen_po_numbers: set[str] = set()

    for po_data in po_list:
        if po_data.po_number in seen_po_numbers:
            errors.append(
                PurchaseOrderBulkError(
                    po_number=po_data.po_number,
                    reason=f"Duplicate PO {po_data.po_number} in request payload",
                )
            )
            continue

        try:
            po = _build_purchase_order(po_data, db)
            db.add(po)
            created_pos.append(po)
            seen_po_numbers.add(po_data.po_number)
        except (ValueError, FileExistsError) as exc:
            errors.append(PurchaseOrderBulkError(po_number=po_data.po_number, reason=str(exc)))

    if created_pos:
        db.commit()
        for po in created_pos:
            db.refresh(po)

    return PurchaseOrderBulkCreateResponse(
        created_count=len(created_pos),
        skipped_count=len(errors),
        created=[PurchaseOrderResponse.model_validate(po) for po in created_pos],
        errors=errors,
    )


@router.post("/purchase-orders", response_model=PurchaseOrderResponse, status_code=201)
def create_purchase_order(po_data: PurchaseOrderCreate, db: Session = Depends(get_db)):
    """Create a new purchase order. Currency is set here and becomes the target for matching."""
    try:
        po = _build_purchase_order(po_data, db)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except FileExistsError as exc:
        raise HTTPException(409, str(exc))

    db.add(po)
    db.commit()
    db.refresh(po)
    return po


@router.post("/purchase-orders/bulk", response_model=PurchaseOrderBulkCreateResponse, status_code=201)
def bulk_create_purchase_orders(
    po_list: list[PurchaseOrderCreate], db: Session = Depends(get_db)
):
    """Create multiple purchase orders from a JSON array."""
    if not po_list:
        raise HTTPException(400, "Purchase order array cannot be empty")
    return _bulk_create_purchase_orders(po_list, db)


@router.post("/purchase-orders/upload", response_model=PurchaseOrderBulkCreateResponse, status_code=201)
async def upload_purchase_orders_json(
    file: UploadFile = File(..., description="JSON file containing an array of purchase orders"),
    db: Session = Depends(get_db),
):
    """Upload a .json file containing an array of purchase orders."""
    if not (file.filename or "").lower().endswith(".json") and file.content_type not in (
        "application/json",
        "text/json",
    ):
        raise HTTPException(400, "Only .json files are supported")

    raw_bytes = await file.read()
    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(400, f"Invalid JSON file: {exc}")

    if not isinstance(payload, list) or not payload:
        raise HTTPException(400, "JSON file must contain a non-empty array of purchase orders")

    try:
        po_list = TypeAdapter(list[PurchaseOrderCreate]).validate_python(payload)
    except ValidationError as exc:
        raise HTTPException(422, exc.errors())

    return _bulk_create_purchase_orders(po_list, db)


@router.get("/purchase-orders", response_model=list[PurchaseOrderResponse])
def list_purchase_orders(
    currency: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List purchase orders with optional currency and status filters."""
    query = db.query(PurchaseOrder)
    if currency:
        query = query.filter(PurchaseOrder.currency == currency.upper())
    if status:
        query = query.filter(PurchaseOrder.status == status)
    return query.order_by(PurchaseOrder.created_at.desc()).all()


@router.get("/purchase-orders/{po_id}", response_model=PurchaseOrderResponse)
def get_purchase_order(po_id: str, db: Session = Depends(get_db)):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(404, "Purchase order not found")
    return po


# ==============================
#  Invoice Upload & Processing
# ==============================

SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp"}
SUPPORTED_CONTENT_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/tiff",
    "image/webp",
}


def _is_supported_invoice_file(filename: str, content_type: Optional[str] = None) -> bool:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in SUPPORTED_EXTENSIONS:
        return True
    if content_type and content_type in SUPPORTED_CONTENT_TYPES:
        return True
    return False


def _build_upload_response(result) -> InvoiceUploadResponse:
    invoice = result.invoice
    return InvoiceUploadResponse(
        invoice_id=invoice.id,
        status=invoice.status.value,
        review_reason=result.review_reason,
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
        ) if invoice.effective_currency else None,
        conversion_info=CurrencyConversionInfo(
            conversion_needed=invoice.currency_conversion_needed,
            source_currency=invoice.original_currency if invoice.currency_conversion_needed else None,
            target_currency=invoice.target_currency if invoice.currency_conversion_needed else None,
            exchange_rate=invoice.exchange_rate,
            exchange_rate_date=invoice.exchange_rate_date,
            exchange_rate_provider=invoice.exchange_rate_provider,
            exchange_rate_date_policy=invoice.exchange_rate_date_policy,
        ),
        match_result=result.match_result.result.value if result.match_result else None,
        match_details=result.match_result.details if result.match_result else None,
    )


@router.post("/invoices/upload", response_model=InvoiceUploadResponse, status_code=201)
async def upload_invoice(
    file: UploadFile = File(...),
    po_number: Optional[str] = Query(None, description="PO number to match against"),
    db: Session = Depends(get_db),
):
    """
    Upload an invoice file (PDF/image) for processing.
    The pipeline: Gemini extraction → Currency conversion → PO matching.
    """
    if not _is_supported_invoice_file(file.filename or "", file.content_type):
        raise HTTPException(400, f"Unsupported file type: {file.content_type}")

    file_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename or "invoice")[1] or ".pdf"
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}{ext}")

    contents = await file.read()
    with open(file_path, "wb") as f:
        f.write(contents)

    result = await process_invoice(
        db=db,
        file_path=file_path,
        filename=file.filename or "invoice",
        po_number=po_number,
    )
    return _build_upload_response(result)


@router.post("/invoices/upload-batch", response_model=InvoiceBatchUploadResponse, status_code=201)
async def upload_invoice_batch(
    files: list[UploadFile] = File(..., description="Multiple invoice files (folder) or .zip archives"),
    po_number: Optional[str] = Query(None, description="Optional PO number applied to all invoices in batch"),
    max_concurrency: int = Query(2, ge=1, le=10, description="Max concurrent invoices processed at once"),
):
    """
    Upload a folder of invoices (multiple files or .zip archive) and process all of them concurrently.
    Each invoice runs through: Gemini extraction → Currency conversion → PO matching.
    """
    if not files:
        raise HTTPException(400, "No files uploaded")

    queued_files: list[tuple[str, str]] = []  # (display_filename, saved_path)
    skipped: list[InvoiceBatchSkippedItem] = []

    for upload in files:
        fname = upload.filename or "invoice"
        raw_bytes = await upload.read()

        # Support .zip archives containing a folder of invoices
        if fname.lower().endswith(".zip") or upload.content_type in (
            "application/zip",
            "application/x-zip-compressed",
        ):
            try:
                with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        base_name = os.path.basename(info.filename)
                        if not base_name or base_name.startswith(".") or "__MACOSX" in info.filename:
                            continue
                        if not _is_supported_invoice_file(base_name):
                            skipped.append(
                                InvoiceBatchSkippedItem(
                                    filename=info.filename,
                                    reason="Unsupported file extension inside zip",
                                )
                            )
                            continue
                        ext = os.path.splitext(base_name)[1].lower()
                        saved_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4()}{ext}")
                        with open(saved_path, "wb") as out:
                            out.write(zf.read(info.filename))
                        queued_files.append((info.filename, saved_path))
            except zipfile.BadZipFile:
                skipped.append(InvoiceBatchSkippedItem(filename=fname, reason="Invalid or corrupted .zip file"))
            continue

        base_name = os.path.basename(fname)
        if base_name.startswith("."):
            continue
        if not _is_supported_invoice_file(base_name, upload.content_type):
            skipped.append(
                InvoiceBatchSkippedItem(
                    filename=fname,
                    reason=f"Unsupported file type ({upload.content_type or os.path.splitext(base_name)[1]})",
                )
            )
            continue

        ext = os.path.splitext(base_name)[1].lower() or ".pdf"
        saved_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4()}{ext}")
        with open(saved_path, "wb") as out:
            out.write(raw_bytes)
        queued_files.append((fname, saved_path))

    if not queued_files:
        raise HTTPException(400, "No supported invoice files (PDF, PNG, JPEG, TIFF, WEBP) found in upload")

    semaphore = asyncio.Semaphore(max_concurrency)

    async def _process_one(display_name: str, saved_path: str) -> InvoiceBatchItemResult:
        async with semaphore:
            local_db = SessionLocal()
            try:
                result = await process_invoice(
                    db=local_db,
                    file_path=saved_path,
                    filename=display_name,
                    po_number=po_number,
                )
                resp = _build_upload_response(result)
                return InvoiceBatchItemResult(
                    filename=display_name,
                    invoice_id=resp.invoice_id,
                    status=resp.status,
                    review_reason=resp.review_reason,
                    original_amounts=resp.original_amounts,
                    converted_amounts=resp.converted_amounts,
                    effective_amounts=resp.effective_amounts,
                    conversion_info=resp.conversion_info,
                    match_result=resp.match_result,
                    match_details=resp.match_details,
                    error=result.error,
                )
            except Exception as exc:
                logger.exception(f"Batch processing failed for {display_name}: {exc}")
                return InvoiceBatchItemResult(
                    filename=display_name,
                    status="ERROR",
                    error=str(exc),
                )
            finally:
                local_db.close()

    results = await asyncio.gather(*(_process_one(name, path) for name, path in queued_files))

    matched_count = sum(1 for r in results if r.status == "MATCHED")
    needs_review_count = sum(1 for r in results if r.status == "NEEDS_REVIEW")
    error_count = sum(1 for r in results if r.status == "ERROR")

    return InvoiceBatchUploadResponse(
        total_files=len(queued_files) + len(skipped),
        processed_count=len(results),
        matched_count=matched_count,
        needs_review_count=needs_review_count,
        error_count=error_count,
        skipped_count=len(skipped),
        results=list(results),
        skipped=skipped,
    )


# ==============================
#  Invoice Retrieval
# ==============================

@router.get("/invoices", response_model=list[InvoiceResponse])
def list_invoices(
    status: Optional[str] = None,
    currency: Optional[str] = None,
    needs_review: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    """List invoices with filters. Shows both original and converted amounts (Req #11)."""
    query = db.query(Invoice)
    if status:
        query = query.filter(Invoice.status == status)
    if currency:
        query = query.filter(Invoice.original_currency == currency.upper())
    if needs_review:
        query = query.filter(Invoice.status == InvoiceStatus.NEEDS_REVIEW)
    invoices = query.order_by(Invoice.created_at.desc()).all()
    return [InvoiceResponse.from_invoice(inv) for inv in invoices]


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(invoice_id: str, db: Session = Depends(get_db)):
    """Get invoice details with original and converted amounts (Req #11)."""
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    return InvoiceResponse.from_invoice(invoice)


# ==============================
#  Review & Approval
# ==============================

@router.get("/invoices/review/pending", response_model=list[InvoiceResponse])
def list_pending_reviews(db: Session = Depends(get_db)):
    """List all invoices that need manual review (Req #11)."""
    invoices = db.query(Invoice).filter(
        Invoice.status == InvoiceStatus.NEEDS_REVIEW
    ).order_by(Invoice.created_at.desc()).all()
    return [InvoiceResponse.from_invoice(inv) for inv in invoices]


@router.post("/invoices/{invoice_id}/review")
def review_invoice(
    invoice_id: str,
    action: ReviewAction,
    db: Session = Depends(get_db),
):
    """Approve or reject an invoice after manual review (row-locked to prevent PO overspending)."""
    invoice = (
        db.query(Invoice)
        .filter(Invoice.id == invoice_id)
        .with_for_update()
        .first()
    )
    if not invoice:
        raise HTTPException(404, "Invoice not found")

    if invoice.status != InvoiceStatus.NEEDS_REVIEW:
        raise HTTPException(
            409,
            f"Invoice is not in NEEDS_REVIEW status (current: {invoice.status.value})"
        )

    invoice.reviewer_notes = action.reviewer_notes

    if action.action == "approve":
        # Update PO balance with row-level lock to prevent simultaneous approvals from overspending PO
        if invoice.po_id and invoice.effective_total_amount:
            po = (
                db.query(PurchaseOrder)
                .filter(PurchaseOrder.id == invoice.po_id)
                .with_for_update()
                .first()
            )
            if po:
                if invoice.effective_total_amount > po.remaining_balance:
                    db.rollback()
                    raise HTTPException(
                        409,
                        f"Cannot approve: invoice amount ({invoice.effective_total_amount} {po.currency}) "
                        f"exceeds PO remaining balance ({po.remaining_balance} {po.currency}).",
                    )
                from app.services.matching_service import update_po_balance
                update_po_balance(db, po, invoice.effective_total_amount)
        invoice.status = InvoiceStatus.APPROVED
    elif action.action == "reject":
        invoice.status = InvoiceStatus.REJECTED

    db.commit()
    return {"status": invoice.status.value, "message": f"Invoice {action.action}d successfully"}


# ==============================
#  Validation & Conversion History
# ==============================

@router.get(
    "/invoices/{invoice_id}/validations",
    response_model=list[ValidationRunResponse],
)
def get_validation_history(invoice_id: str, db: Session = Depends(get_db)):
    """Get all validation runs for an invoice (shows exchange rate and policy used)."""
    runs = db.query(ValidationRun).filter(
        ValidationRun.invoice_id == invoice_id
    ).order_by(ValidationRun.created_at.desc()).all()
    return runs


@router.get(
    "/invoices/{invoice_id}/conversions",
    response_model=list[CurrencyConversionRecordResponse],
)
def get_conversion_history(invoice_id: str, db: Session = Depends(get_db)):
    """Get all currency conversion records for an invoice (full audit trail)."""
    records = db.query(CurrencyConversionRecord).filter(
        CurrencyConversionRecord.invoice_id == invoice_id
    ).order_by(CurrencyConversionRecord.created_at.desc()).all()
    return records


# ==============================
#  Matching Policy Settings
# ==============================

@router.get("/settings/matching", response_model=MatchingSettingsResponse)
def read_matching_settings(db: Session = Depends(get_db)):
    """Get the active PO matching & tolerance policy."""
    return get_matching_settings(db)


@router.put("/settings/matching", response_model=MatchingSettingsResponse)
def save_matching_settings(payload: MatchingSettingsUpdate, db: Session = Depends(get_db)):
    """Update the PO matching & tolerance policy."""
    return update_matching_settings(
        db,
        po_amount_tolerance_percent=payload.po_amount_tolerance_percent,
        po_amount_tolerance_absolute=payload.po_amount_tolerance_absolute,
        auto_approve_on_match=payload.auto_approve_on_match,
        allow_over_balance_within_tolerance=payload.allow_over_balance_within_tolerance,
    )


# ==============================
#  Demo / Data Reset
# ==============================

@router.post("/admin/reset-data")
def reset_demo_data(db: Session = Depends(get_db)):
    """
    Delete all invoices, purchase orders, validation runs, conversion records,
    and uploaded files so the application starts completely fresh for a demo.
    Preserves MatchingSettings configuration.
    """
    deleted_validations = db.query(ValidationRun).delete()
    deleted_conversions = db.query(CurrencyConversionRecord).delete()
    deleted_inv_lines = db.query(InvoiceLineItem).delete()
    deleted_invoices = db.query(Invoice).delete()
    deleted_po_lines = db.query(PurchaseOrderLineItem).delete()
    deleted_pos = db.query(PurchaseOrder).delete()
    db.commit()

    removed_files = 0
    if os.path.isdir(UPLOAD_DIR):
        for fname in os.listdir(UPLOAD_DIR):
            fpath = os.path.join(UPLOAD_DIR, fname)
            if os.path.isfile(fpath):
                try:
                    os.remove(fpath)
                    removed_files += 1
                except OSError:
                    pass

    return {
        "status": "reset",
        "deleted_invoices": deleted_invoices,
        "deleted_purchase_orders": deleted_pos,
        "deleted_validation_runs": deleted_validations,
        "deleted_conversion_records": deleted_conversions,
        "deleted_line_items": deleted_inv_lines + deleted_po_lines,
        "removed_files": removed_files,
    }
