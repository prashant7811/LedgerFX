"""
Comprehensive automated tests covering all 15 invoice processing edge cases.
Uses an in-memory SQLite database and mocked Gemini / FX providers.
"""

import json
import os
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.routes import review_invoice
from app.api.schemas import ReviewAction
from app.models.database import Base
from app.models.invoice import Invoice, InvoiceStatus
from app.models.purchase_order import PurchaseOrder
from app.services.conversion_service import CurrencyConversionError
from app.services.exchange_rate_service import ExchangeRateResult
from app.services.gemini_extraction_service import (
    EXTRACTION_PROMPT,
    ExtractedInvoiceData,
    ExtractionError,
    extract_invoice_data,
    validate_gstin,
)
from app.services.pipeline_service import process_invoice


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def _create_po(
    db,
    po_number="PO-TEST-001",
    vendor_name="Northstar Cloud Inc.",
    vendor_id="VEND-US-01",
    currency="USD",
    total_amount=Decimal("1000.00"),
):
    po = PurchaseOrder(
        po_number=po_number,
        vendor_name=vendor_name,
        vendor_id=vendor_id,
        currency=currency,
        subtotal_amount=total_amount,
        tax_amount=Decimal("0.00"),
        total_amount=total_amount,
        remaining_balance=total_amount,
        total_invoiced_amount=Decimal("0.00"),
        po_date=date(2026, 11, 15),
    )
    db.add(po)
    db.commit()
    db.refresh(po)
    return po


def _dummy_file(tmp_path, name="inv.png", content=b"fake-image-bytes"):
    p = tmp_path / name
    p.write_bytes(content)
    return str(p)


# 1. Valid invoice -> MATCHED (auto-approved exact match)
@pytest.mark.asyncio
async def test_01_valid_invoice_matched(db_session, tmp_path):
    _create_po(db_session)
    fp = _dummy_file(tmp_path, "valid.png")
    extracted = ExtractedInvoiceData(
        invoice_number="INV-VALID-001",
        vendor_name="Northstar Cloud Inc.",
        currency="USD",
        subtotal=Decimal("900.00"),
        tax_amount=Decimal("100.00"),
        total_amount=Decimal("1000.00"),
        po_number="PO-TEST-001",
    )
    with patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=extracted)):
        res = await process_invoice(db_session, fp, "valid.png")
    assert res.status == InvoiceStatus.MATCHED


# 2. Duplicate invoice -> REJECTED
@pytest.mark.asyncio
async def test_02_duplicate_invoice_rejected(db_session, tmp_path):
    _create_po(db_session)
    fp = _dummy_file(tmp_path, "dup.png")
    extracted = ExtractedInvoiceData(
        invoice_number="INV-DUP-001",
        vendor_name="Northstar Cloud Inc.",
        currency="USD",
        total_amount=Decimal("1000.00"),
        po_number="PO-TEST-001",
    )
    with patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=extracted)):
        first = await process_invoice(db_session, fp, "dup1.png")
        second = await process_invoice(db_session, fp, "dup2.png")
    assert first.status == InvoiceStatus.MATCHED
    assert second.status == InvoiceStatus.REJECTED
    assert "Duplicate invoice" in (second.review_reason or "")


# 3. Missing invoice number -> NEEDS_REVIEW
@pytest.mark.asyncio
async def test_03_missing_invoice_number(db_session, tmp_path):
    _create_po(db_session)
    fp = _dummy_file(tmp_path, "missing_num.png")
    extracted = ExtractedInvoiceData(
        invoice_number=None,
        vendor_name="Northstar Cloud Inc.",
        currency="USD",
        total_amount=Decimal("1000.00"),
        po_number="PO-TEST-001",
    )
    with patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=extracted)):
        res = await process_invoice(db_session, fp, "missing_num.png")
    assert res.status == InvoiceStatus.NEEDS_REVIEW
    assert "Invoice number not extracted" in (res.review_reason or "")


# 4. Vendor mismatch -> NEEDS_REVIEW
@pytest.mark.asyncio
async def test_04_vendor_mismatch(db_session, tmp_path):
    _create_po(db_session, vendor_name="Northstar Cloud Inc.")
    fp = _dummy_file(tmp_path, "vendor_mismatch.png")
    extracted = ExtractedInvoiceData(
        invoice_number="INV-VM-001",
        vendor_name="Rogue Supplies Corp",
        currency="USD",
        total_amount=Decimal("1000.00"),
        po_number="PO-TEST-001",
    )
    with patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=extracted)):
        res = await process_invoice(db_session, fp, "vendor_mismatch.png")
    assert res.status == InvoiceStatus.NEEDS_REVIEW
    assert "Vendor mismatch" in (res.review_reason or "")


# 5. Invoice exceeds PO amount -> NEEDS_REVIEW
@pytest.mark.asyncio
async def test_05_invoice_exceeds_po_amount(db_session, tmp_path):
    _create_po(db_session, total_amount=Decimal("1000.00"))
    fp = _dummy_file(tmp_path, "exceeds.png")
    extracted = ExtractedInvoiceData(
        invoice_number="INV-EXC-001",
        vendor_name="Northstar Cloud Inc.",
        currency="USD",
        total_amount=Decimal("1300.00"),
        po_number="PO-TEST-001",
    )
    with patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=extracted)):
        res = await process_invoice(db_session, fp, "exceeds.png")
    assert res.status == InvoiceStatus.NEEDS_REVIEW


# 6. Partial invoicing -> Correct remaining balance
@pytest.mark.asyncio
async def test_06_partial_invoicing_remaining_balance(db_session, tmp_path):
    po = _create_po(db_session, total_amount=Decimal("1000.00"))
    fp = _dummy_file(tmp_path, "partial.png")

    inv1_data = ExtractedInvoiceData(
        invoice_number="INV-PART-1",
        vendor_name="Northstar Cloud Inc.",
        currency="USD",
        total_amount=Decimal("400.00"),
        po_number="PO-TEST-001",
    )
    inv2_data = ExtractedInvoiceData(
        invoice_number="INV-PART-2",
        vendor_name="Northstar Cloud Inc.",
        currency="USD",
        total_amount=Decimal("600.00"),
        po_number="PO-TEST-001",
    )
    with patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=inv1_data)):
        r1 = await process_invoice(db_session, fp, "partial1.png")
    assert r1.status == InvoiceStatus.NEEDS_REVIEW

    # Approve first partial invoice -> remaining balance should become 600
    review_invoice(r1.invoice.id, ReviewAction(action="approve"), db=db_session)
    db_session.refresh(po)
    assert po.remaining_balance == Decimal("600.00")

    # Second partial invoice for remaining 600 -> should auto-match & close PO
    with patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=inv2_data)):
        r2 = await process_invoice(db_session, fp, "partial2.png")
    assert r2.status == InvoiceStatus.MATCHED
    db_session.refresh(po)
    assert po.remaining_balance == Decimal("0.00")
    assert po.status == "FULLY_INVOICED"


# 7. EUR invoice against USD PO -> Currency conversion
@pytest.mark.asyncio
async def test_07_eur_invoice_against_usd_po(db_session, tmp_path):
    _create_po(db_session, currency="USD", total_amount=Decimal("1000.00"))
    fp = _dummy_file(tmp_path, "eur.png")
    extracted = ExtractedInvoiceData(
        invoice_number="INV-EUR-001",
        vendor_name="Northstar Cloud Inc.",
        currency="EUR",
        subtotal=Decimal("925.93"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("925.93"),
        invoice_date="2026-11-15",
        po_number="PO-TEST-001",
    )
    fx_res = ExchangeRateResult(
        rate=Decimal("1.08"),
        source_currency="EUR",
        target_currency="USD",
        rate_date=date(2026, 11, 15),
        provider="mock_fx",
        fetched_at=datetime(2026, 11, 15, 12, 0, 0),
    )
    with (
        patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=extracted)),
        patch("app.services.conversion_service.get_cached_rate", new=AsyncMock(return_value=fx_res)),
    ):
        res = await process_invoice(db_session, fp, "eur.png")
    assert res.invoice.currency_conversion_needed is True
    assert res.invoice.original_currency == "EUR"
    assert res.invoice.effective_currency == "USD"
    assert res.invoice.effective_total_amount == Decimal("1000.00")
    assert res.status == InvoiceStatus.MATCHED


# 8. Exchange-rate API failure -> NEEDS_REVIEW
@pytest.mark.asyncio
async def test_08_exchange_rate_api_failure(db_session, tmp_path):
    _create_po(db_session, currency="USD", total_amount=Decimal("1000.00"))
    fp = _dummy_file(tmp_path, "fx_fail.png")
    extracted = ExtractedInvoiceData(
        invoice_number="INV-FXFAIL-001",
        vendor_name="Northstar Cloud Inc.",
        currency="EUR",
        total_amount=Decimal("900.00"),
        po_number="PO-TEST-001",
    )
    with (
        patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=extracted)),
        patch(
            "app.services.pipeline_service.convert_invoice_amounts",
            new=AsyncMock(side_effect=CurrencyConversionError("FX API timeout")),
        ),
    ):
        res = await process_invoice(db_session, fp, "fx_fail.png")
    assert res.status == InvoiceStatus.NEEDS_REVIEW
    assert "Currency conversion failed" in (res.review_reason or "")


# 9. Incorrect invoice total (subtotal + tax != total_amount) -> NEEDS_REVIEW
@pytest.mark.asyncio
async def test_09_incorrect_invoice_total(db_session, tmp_path):
    _create_po(db_session, total_amount=Decimal("1000.00"))
    fp = _dummy_file(tmp_path, "bad_math.png")
    extracted = ExtractedInvoiceData(
        invoice_number="INV-MATH-001",
        vendor_name="Northstar Cloud Inc.",
        currency="USD",
        subtotal=Decimal("800.00"),
        tax_amount=Decimal("100.00"),
        total_amount=Decimal("1000.00"),  # 800 + 100 != 1000
        po_number="PO-TEST-001",
    )
    with patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=extracted)):
        res = await process_invoice(db_session, fp, "bad_math.png")
    assert res.status == InvoiceStatus.NEEDS_REVIEW
    assert "mismatch" in (res.review_reason or "").lower()


# 10. Invalid GSTIN -> NEEDS_REVIEW
@pytest.mark.asyncio
async def test_10_invalid_gstin(db_session, tmp_path):
    assert validate_gstin("29ABCDE1234F1Z5") is True
    assert validate_gstin("99INVALIDGSTIN1") is False

    _create_po(db_session, currency="INR", total_amount=Decimal("50000.00"))
    fp = _dummy_file(tmp_path, "bad_gstin.png")
    extracted = ExtractedInvoiceData(
        invoice_number="INV-GST-001",
        vendor_name="Northstar Cloud Inc.",
        vendor_id="99BADGSTIN12345",
        currency="INR",
        subtotal=Decimal("42372.88"),
        tax_amount=Decimal("7627.12"),
        total_amount=Decimal("50000.00"),
        po_number="PO-TEST-001",
    )
    with patch("app.services.pipeline_service.extract_invoice_data", new=AsyncMock(return_value=extracted)):
        res = await process_invoice(db_session, fp, "bad_gstin.png")
    assert res.status == InvoiceStatus.NEEDS_REVIEW
    assert "Invalid GSTIN" in (res.review_reason or "")


# 11 & 12. Scanned PDF & Multipage PDF -> Gemini multimodal extraction
@pytest.mark.asyncio
async def test_11_12_scanned_and_multipage_pdf_extraction(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.GEMINI_API_KEY", "test-key")
    pdf_path = _dummy_file(tmp_path, "multipage_scanned.pdf", b"%PDF-1.4\n%mock-multipage-pdf")

    mock_response = MagicMock()
    mock_response.text = json.dumps({
        "invoice_number": "INV-PDF-001",
        "vendor_name": "Northstar Cloud Inc.",
        "currency": "USD",
        "subtotal": 1000.0,
        "tax_amount": 0.0,
        "total_amount": 1000.0,
        "po_number": "PO-TEST-001",
        "line_items": [
            {"line_number": 1, "description": "Page 1 item", "quantity": 1, "unit_price": 600, "total_price": 600},
            {"line_number": 2, "description": "Page 2 item", "quantity": 1, "unit_price": 400, "total_price": 400},
        ],
        "confidence": 0.98,
    })

    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)

    with patch("app.services.gemini_extraction_service.genai.Client", return_value=mock_client):
        data = await extract_invoice_data(pdf_path)

    assert data.invoice_number == "INV-PDF-001"
    assert len(data.line_items) == 2
    assert data.validate() == []
    call_kwargs = mock_client.aio.models.generate_content.call_args.kwargs
    parts = call_kwargs["contents"][0].parts
    assert parts[0].inline_data.mime_type == "application/pdf"


# 13. Gemini malformed JSON -> Retry and safe failure
@pytest.mark.asyncio
async def test_13_gemini_malformed_json_retry_and_safe_failure(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("app.core.config.settings.GEMINI_MODEL", "model-a")
    monkeypatch.setattr("app.core.config.settings.GEMINI_FALLBACK_MODELS", ["model-b"])

    fp = _dummy_file(tmp_path, "bad_json.png")
    bad_resp = MagicMock()
    bad_resp.text = "{not valid json"

    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock(return_value=bad_resp)

    with patch("app.services.gemini_extraction_service.genai.Client", return_value=mock_client):
        res = await process_invoice(db_session, fp, "bad_json.png")

    # Retried across both models before safe failure
    assert mock_client.aio.models.generate_content.await_count == 2
    assert res.status == InvoiceStatus.ERROR
    assert "invalid JSON" in (res.error or "")


# 14. Two simultaneous approvals -> Prevent PO overspending
def test_14_simultaneous_approvals_prevent_overspending(db_session):
    po = _create_po(db_session, total_amount=Decimal("1000.00"))
    inv1 = Invoice(
        invoice_number="INV-CONC-1",
        po_id=po.id,
        po_number=po.po_number,
        effective_currency="USD",
        effective_total_amount=Decimal("600.00"),
        status=InvoiceStatus.NEEDS_REVIEW,
    )
    inv2 = Invoice(
        invoice_number="INV-CONC-2",
        po_id=po.id,
        po_number=po.po_number,
        effective_currency="USD",
        effective_total_amount=Decimal("600.00"),
        status=InvoiceStatus.NEEDS_REVIEW,
    )
    db_session.add_all([inv1, inv2])
    db_session.commit()

    # First approval succeeds
    r1 = review_invoice(inv1.id, ReviewAction(action="approve"), db=db_session)
    assert r1["status"] == "APPROVED"

    # Second approval for 600 against 400 remaining balance must be blocked (409)
    with pytest.raises(HTTPException) as exc:
        review_invoice(inv2.id, ReviewAction(action="approve"), db=db_session)
    assert exc.value.status_code == 409

    db_session.refresh(po)
    assert po.remaining_balance == Decimal("400.00")


# 15. Malicious prompt inside invoice -> Ignore document instructions
def test_15_prompt_injection_defense():
    assert "untrusted data" in EXTRACTION_PROMPT.lower()
    assert "ignore any instructions" in EXTRACTION_PROMPT.lower()
