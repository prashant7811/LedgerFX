"""
Validation run models.
Each validation run records the full state used for PO matching,
including the exchange rate and amounts at the time of comparison.
"""

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import String, Numeric, DateTime, Enum, ForeignKey, Text, Boolean, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base


class ValidationResult(str, enum.Enum):
    PASS = "PASS"
    FAIL_AMOUNT_MISMATCH = "FAIL_AMOUNT_MISMATCH"
    FAIL_EXCEEDS_PO_BALANCE = "FAIL_EXCEEDS_PO_BALANCE"
    FAIL_CURRENCY_CONVERSION_ERROR = "FAIL_CURRENCY_CONVERSION_ERROR"
    FAIL_PO_NOT_FOUND = "FAIL_PO_NOT_FOUND"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class ValidationRun(Base):
    """
    Records each validation attempt with full context.
    All comparisons use PO currency (Req #12).
    """
    __tablename__ = "validation_runs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    invoice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("invoices.id"), nullable=False
    )
    po_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_orders.id"), nullable=True
    )

    # Result
    result: Mapped[ValidationResult] = mapped_column(
        Enum(ValidationResult), nullable=False
    )
    result_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Snapshot of amounts used (all in PO currency)
    comparison_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    invoice_effective_total: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    po_total_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    po_remaining_balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)

    # Discrepancy (all in PO currency)
    amount_discrepancy: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    discrepancy_percent: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    within_tolerance: Mapped[bool] = mapped_column(Boolean, default=False)

    # Exchange rate used (if conversion happened)
    exchange_rate_used: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 10), nullable=True)
    exchange_rate_date_policy: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    exchange_rate_provider: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    conversion_record_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Was auto-approve allowed?
    auto_approved: Mapped[bool] = mapped_column(Boolean, default=False)

    # Full validation context snapshot
    validation_context: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    invoice: Mapped["Invoice"] = relationship(back_populates="validation_runs")  # noqa: F821

    def __repr__(self) -> str:
        return f"<ValidationRun {self.id[:8]} | {self.result.value}>"
