"""
Purchase Order models.
The PO currency is the target currency for all financial matching.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import String, Numeric, Date, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    po_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    vendor_name: Mapped[str] = mapped_column(String(500), nullable=False)
    vendor_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Currency — this is the TARGET currency for matching
    currency: Mapped[str] = mapped_column(String(3), nullable=False)  # ISO 4217

    # Financial amounts (in PO currency)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False, default=Decimal("0"))
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)

    # Tracking
    total_invoiced_amount: Mapped[Decimal] = mapped_column(
        Numeric(20, 6), nullable=False, default=Decimal("0")
    )
    remaining_balance: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)

    # Dates
    po_date: Mapped[date] = mapped_column(Date, nullable=False)
    delivery_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="OPEN")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    line_items: Mapped[list["PurchaseOrderLineItem"]] = relationship(
        back_populates="purchase_order", cascade="all, delete-orphan"
    )
    invoices: Mapped[list["Invoice"]] = relationship(  # noqa: F821
        back_populates="purchase_order"
    )

    def __repr__(self) -> str:
        return f"<PO {self.po_number} | {self.currency} {self.total_amount}>"


class PurchaseOrderLineItem(Base):
    __tablename__ = "purchase_order_line_items"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    po_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("purchase_orders.id"), nullable=False
    )
    line_number: Mapped[int] = mapped_column(nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    total_price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)

    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="line_items")
