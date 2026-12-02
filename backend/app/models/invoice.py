"""
Invoice models.
Stores both original extracted amounts AND converted amounts (if conversion was needed).
Original values are NEVER overwritten during conversion.
"""

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import String, Numeric, Date, DateTime, Enum, ForeignKey, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base


class InvoiceStatus(str, enum.Enum):
    PENDING_EXTRACTION = "PENDING_EXTRACTION"
    EXTRACTED = "EXTRACTED"
    PENDING_CONVERSION = "PENDING_CONVERSION"
    CONVERTED = "CONVERTED"
    PENDING_MATCHING = "PENDING_MATCHING"
    MATCHED = "MATCHED"
    APPROVED = "APPROVED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    REJECTED = "REJECTED"
    ERROR = "ERROR"


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    invoice_number: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    vendor_name: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    vendor_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # --- Original extracted amounts (NEVER overwritten) ---
    original_currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)  # ISO 4217
    original_subtotal: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    original_tax_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    original_total_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    original_gst_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)

    # --- Converted amounts (populated only if currency conversion was needed) ---
    target_currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)  # PO currency
    converted_subtotal: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    converted_tax_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    converted_total_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)

    # --- Exchange rate details ---
    exchange_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 10), nullable=True)
    exchange_rate_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    exchange_rate_provider: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    exchange_rate_date_policy: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    currency_conversion_needed: Mapped[bool] = mapped_column(Boolean, default=False)

    # --- Effective amounts for matching (always in PO currency) ---
    # These point to converted_ values if conversion happened, else original_ values
    effective_subtotal: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    effective_tax_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    effective_total_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    effective_currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)

    # --- Dates ---
    invoice_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # --- PO Reference ---
    po_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    po_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_orders.id"), nullable=True
    )

    # --- Status & Tracking ---
    status: Mapped[InvoiceStatus] = mapped_column(
        Enum(InvoiceStatus), nullable=False, default=InvoiceStatus.PENDING_EXTRACTION
    )
    review_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # --- Source file ---
    source_filename: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    source_file_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # --- Gemini extraction metadata ---
    gemini_raw_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extraction_confidence: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 4), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    purchase_order: Mapped[Optional["PurchaseOrder"]] = relationship(  # noqa: F821
        back_populates="invoices"
    )
    line_items: Mapped[list["InvoiceLineItem"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )
    conversion_records: Mapped[list["CurrencyConversionRecord"]] = relationship(  # noqa: F821
        back_populates="invoice", cascade="all, delete-orphan"
    )
    validation_runs: Mapped[list["ValidationRun"]] = relationship(  # noqa: F821
        back_populates="invoice", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Invoice {self.invoice_number} | {self.original_currency} {self.original_total_amount} | {self.status.value}>"


class InvoiceLineItem(Base):
    __tablename__ = "invoice_line_items"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    invoice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("invoices.id"), nullable=False
    )
    line_number: Mapped[int] = mapped_column(nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    unit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    total_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    hsn_sac_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Original currency values
    original_currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    original_unit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    original_total_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)

    invoice: Mapped["Invoice"] = relationship(back_populates="line_items")
