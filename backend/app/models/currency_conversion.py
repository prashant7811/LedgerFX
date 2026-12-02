"""
Audit log for every currency conversion performed.
Preserves the exact exchange rate and policy used for every validation run (Req #7, #12).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import String, Numeric, Date, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base


class CurrencyConversionRecord(Base):
    """
    Immutable audit record for each currency conversion.
    Stores: original amounts, original currency, converted amounts,
    target currency, exchange rate, rate date, and provider.
    """
    __tablename__ = "currency_conversion_records"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    invoice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("invoices.id"), nullable=False
    )

    # Source
    source_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    source_subtotal: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    source_tax_amount: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    source_total_amount: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)

    # Target
    target_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    converted_subtotal: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    converted_tax_amount: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    converted_total_amount: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)

    # Exchange rate details
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(20, 10), nullable=False)
    exchange_rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    exchange_rate_provider: Mapped[str] = mapped_column(String(100), nullable=False)
    exchange_rate_date_policy: Mapped[str] = mapped_column(String(50), nullable=False)

    # Rounding
    rounding_mode: Mapped[str] = mapped_column(String(50), nullable=False)
    target_decimal_places: Mapped[int] = mapped_column(nullable=False)

    # Metadata
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    invoice: Mapped["Invoice"] = relationship(back_populates="conversion_records")  # noqa: F821

    def __repr__(self) -> str:
        return (
            f"<Conversion {self.source_currency}->{self.target_currency} "
            f"@{self.exchange_rate} on {self.exchange_rate_date}>"
        )
