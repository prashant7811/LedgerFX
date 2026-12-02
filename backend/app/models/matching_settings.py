"""
Configurable PO matching and tolerance policy settings.
Stored in the database so rules can be updated at runtime via API/UI.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.models.database import Base


class MatchingSettings(Base):
    """Singleton-style matching policy configuration (row id=1)."""

    __tablename__ = "matching_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    po_amount_tolerance_percent: Mapped[Decimal] = mapped_column(
        Numeric(6, 2),
        nullable=False,
        default=lambda: Decimal(str(settings.PO_AMOUNT_TOLERANCE_PERCENT)),
    )
    po_amount_tolerance_absolute: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 4),
        nullable=True,
        default=lambda: (
            Decimal(str(settings.PO_AMOUNT_TOLERANCE_ABSOLUTE))
            if settings.PO_AMOUNT_TOLERANCE_ABSOLUTE is not None
            else None
        ),
    )
    auto_approve_on_match: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=lambda: bool(settings.AUTO_APPROVE_ON_MATCH),
    )
    allow_over_balance_within_tolerance: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )
