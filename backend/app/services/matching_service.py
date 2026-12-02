"""
PO Matching & Validation Engine.

Requirement #3: Same currency → match without conversion.
Requirement #4: Different currencies → convert BEFORE matching.
Requirement #12: ALL comparisons use PO currency.
Validation rule: Do NOT auto-approve solely on tolerance match.
Validation rule: Preserve exact exchange rate and policy for every run.
"""

import logging
import re
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.currency import round_currency, format_currency
from app.models.invoice import Invoice, InvoiceStatus
from app.models.matching_settings import MatchingSettings
from app.models.purchase_order import PurchaseOrder
from app.models.validation_run import ValidationRun, ValidationResult

logger = logging.getLogger(__name__)


class MatchingError(Exception):
    """Raised when PO matching encounters an unrecoverable error."""
    pass


class MatchResult:
    """Result of PO matching and validation."""
    def __init__(
        self,
        result: ValidationResult,
        details: str,
        invoice_effective_total: Decimal,
        po_total: Optional[Decimal],
        po_remaining_balance: Optional[Decimal],
        discrepancy: Optional[Decimal],
        discrepancy_percent: Optional[Decimal],
        within_tolerance: bool,
        comparison_currency: str,
    ):
        self.result = result
        self.details = details
        self.invoice_effective_total = invoice_effective_total
        self.po_total = po_total
        self.po_remaining_balance = po_remaining_balance
        self.discrepancy = discrepancy
        self.discrepancy_percent = discrepancy_percent
        self.within_tolerance = within_tolerance
        self.comparison_currency = comparison_currency


def get_matching_settings(db: Session) -> MatchingSettings:
    """Return the active matching policy, creating the default row if needed."""
    policy = db.query(MatchingSettings).filter(MatchingSettings.id == 1).first()
    if policy is not None and isinstance(
        getattr(policy, "po_amount_tolerance_percent", None), (int, float, Decimal)
    ):
        return policy

    default_policy = MatchingSettings(
        id=1,
        po_amount_tolerance_percent=Decimal(str(settings.PO_AMOUNT_TOLERANCE_PERCENT)),
        po_amount_tolerance_absolute=(
            Decimal(str(settings.PO_AMOUNT_TOLERANCE_ABSOLUTE))
            if settings.PO_AMOUNT_TOLERANCE_ABSOLUTE is not None
            else None
        ),
        auto_approve_on_match=bool(settings.AUTO_APPROVE_ON_MATCH),
        allow_over_balance_within_tolerance=True,
    )
    if policy is None:
        db.add(default_policy)
        db.commit()
        db.refresh(default_policy)
    return default_policy


def update_matching_settings(
    db: Session,
    *,
    po_amount_tolerance_percent: Decimal,
    po_amount_tolerance_absolute: Optional[Decimal],
    auto_approve_on_match: bool,
    allow_over_balance_within_tolerance: bool,
) -> MatchingSettings:
    """Update the persisted matching policy."""
    policy = get_matching_settings(db)
    policy.po_amount_tolerance_percent = po_amount_tolerance_percent
    policy.po_amount_tolerance_absolute = po_amount_tolerance_absolute
    policy.auto_approve_on_match = auto_approve_on_match
    policy.allow_over_balance_within_tolerance = allow_over_balance_within_tolerance
    policy.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(policy)
    return policy


def validate_invoice_against_po(
    db: Session,
    invoice: Invoice,
    po: PurchaseOrder,
) -> MatchResult:
    """
    Validate an invoice against its purchase order.

    ALL comparisons and calculations use PO currency (Req #12).
    Currency conversion must have already been applied if needed (validation rule).

    Rules:
    1. Invoice must have effective amounts set (in PO currency).
    2. Invoice effective total is compared against PO total and remaining balance.
    3. Discrepancy is calculated in PO currency.
    4. Within-tolerance check uses configured DB policy thresholds.
    5. Auto-approve only if enabled in policy (default is False).
    """
    policy = get_matching_settings(db)
    comparison_currency = po.currency

    # --- Pre-validation: ensure effective amounts are in PO currency ---
    if invoice.effective_currency is None:
        return MatchResult(
            result=ValidationResult.NEEDS_REVIEW,
            details="Invoice has no effective currency set. Currency conversion may not have been performed.",
            invoice_effective_total=Decimal("0"),
            po_total=po.total_amount,
            po_remaining_balance=po.remaining_balance,
            discrepancy=None,
            discrepancy_percent=None,
            within_tolerance=False,
            comparison_currency=comparison_currency,
        )

    if invoice.effective_currency.upper() != comparison_currency.upper():
        return MatchResult(
            result=ValidationResult.FAIL_CURRENCY_CONVERSION_ERROR,
            details=(
                f"Invoice effective currency ({invoice.effective_currency}) does not match "
                f"PO currency ({comparison_currency}). Currency conversion must happen before matching."
            ),
            invoice_effective_total=invoice.effective_total_amount or Decimal("0"),
            po_total=po.total_amount,
            po_remaining_balance=po.remaining_balance,
            discrepancy=None,
            discrepancy_percent=None,
            within_tolerance=False,
            comparison_currency=comparison_currency,
        )

    invoice_total = invoice.effective_total_amount or Decimal("0")
    po_total = po.total_amount
    po_balance = po.remaining_balance

    # --- Vendor check ---
    vendor_ok, vendor_reason = _check_vendor_match(invoice, po)
    if not vendor_ok:
        return MatchResult(
            result=ValidationResult.NEEDS_REVIEW,
            details=vendor_reason,
            invoice_effective_total=invoice_total,
            po_total=po_total,
            po_remaining_balance=po_balance,
            discrepancy=None,
            discrepancy_percent=None,
            within_tolerance=False,
            comparison_currency=comparison_currency,
        )

    # --- Amount comparison (in PO currency) ---
    # When prior partial invoices have already drawn down the PO, compare against remaining balance.
    invoiced_so_far = po.total_invoiced_amount if isinstance(po.total_invoiced_amount, Decimal) else Decimal("0")
    comparison_target = po_balance if invoiced_so_far > 0 else po_total

    discrepancy = invoice_total - comparison_target
    discrepancy = round_currency(discrepancy, comparison_currency)

    discrepancy_percent = Decimal("0")
    if comparison_target > 0:
        discrepancy_percent = (abs(discrepancy) / comparison_target) * Decimal("100")
        discrepancy_percent = discrepancy_percent.quantize(Decimal("0.01"))

    # --- Tolerance check ---
    within_tolerance = _check_tolerance(discrepancy, discrepancy_percent, comparison_currency, policy)

    # --- Balance check: does this invoice exceed remaining PO balance? ---
    exceeds_balance = invoice_total > po_balance
    blocked_by_balance = exceeds_balance and not (
        policy.allow_over_balance_within_tolerance and within_tolerance
    )

    # --- Determine result ---
    if blocked_by_balance:
        result = ValidationResult.FAIL_EXCEEDS_PO_BALANCE
        details = (
            f"Invoice amount ({format_currency(invoice_total, comparison_currency)}) "
            f"exceeds PO remaining balance ({format_currency(po_balance, comparison_currency)}). "
            f"PO total: {format_currency(po_total, comparison_currency)}, "
            f"Already invoiced: {format_currency(po.total_invoiced_amount, comparison_currency)}."
        )
    elif discrepancy == 0:
        result = ValidationResult.PASS
        details = f"Invoice exactly matches PO amount: {format_currency(po_total, comparison_currency)}."
    elif within_tolerance:
        if policy.auto_approve_on_match:
            result = ValidationResult.PASS
            details = (
                f"Invoice amount ({format_currency(invoice_total, comparison_currency)}) "
                f"is within tolerance of PO amount ({format_currency(po_total, comparison_currency)}). "
                f"Discrepancy: {format_currency(discrepancy, comparison_currency)} "
                f"({discrepancy_percent}%). Auto-approved per policy."
            )
        else:
            result = ValidationResult.NEEDS_REVIEW
            details = (
                f"Invoice amount ({format_currency(invoice_total, comparison_currency)}) "
                f"is within tolerance of PO amount ({format_currency(po_total, comparison_currency)}), "
                f"but auto-approve is disabled. "
                f"Discrepancy: {format_currency(discrepancy, comparison_currency)} "
                f"({discrepancy_percent}%). Requires manual review."
            )
    else:
        result = ValidationResult.FAIL_AMOUNT_MISMATCH
        details = (
            f"Invoice amount ({format_currency(invoice_total, comparison_currency)}) "
            f"does not match PO amount ({format_currency(po_total, comparison_currency)}). "
            f"Discrepancy: {format_currency(discrepancy, comparison_currency)} "
            f"({discrepancy_percent}%) exceeds tolerance "
            f"({policy.po_amount_tolerance_percent}%)."
        )

    return MatchResult(
        result=result,
        details=details,
        invoice_effective_total=invoice_total,
        po_total=po_total,
        po_remaining_balance=po_balance,
        discrepancy=discrepancy,
        discrepancy_percent=discrepancy_percent,
        within_tolerance=within_tolerance,
        comparison_currency=comparison_currency,
    )


_VENDOR_STOPWORDS = {
    "inc", "incorporated", "llc", "ltd", "limited", "pvt", "private",
    "gmbh", "kk", "wll", "corp", "corporation", "co", "company", "plc",
}


def _normalize_vendor_tokens(name: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", name.lower())
    return {t for t in cleaned.split() if t and t not in _VENDOR_STOPWORDS}


def _check_vendor_match(invoice: Invoice, po: PurchaseOrder) -> tuple[bool, str]:
    """Verify invoice vendor matches PO vendor when both are available."""
    inv_name = getattr(invoice, "vendor_name", None)
    po_name = getattr(po, "vendor_name", None)
    if not isinstance(inv_name, str) or not isinstance(po_name, str):
        return True, ""
    if not inv_name.strip() or not po_name.strip():
        return True, ""

    inv_tokens = _normalize_vendor_tokens(inv_name)
    po_tokens = _normalize_vendor_tokens(po_name)
    if not inv_tokens or not po_tokens:
        return True, ""

    if inv_tokens == po_tokens or inv_tokens.issubset(po_tokens) or po_tokens.issubset(inv_tokens):
        return True, ""

    overlap = len(inv_tokens & po_tokens)
    min_len = min(len(inv_tokens), len(po_tokens))
    if overlap / min_len >= 0.5:
        return True, ""

    return (
        False,
        f"Vendor mismatch: invoice vendor '{inv_name}' does not match PO vendor '{po_name}'.",
    )


def _check_tolerance(
    discrepancy: Decimal,
    discrepancy_percent: Decimal,
    currency: str,
    policy: Optional[MatchingSettings] = None,
) -> bool:
    """Check if a discrepancy falls within configured tolerance thresholds."""
    abs_discrepancy = abs(discrepancy)
    tol_pct = (
        Decimal(str(policy.po_amount_tolerance_percent))
        if policy is not None
        else Decimal(str(settings.PO_AMOUNT_TOLERANCE_PERCENT))
    )
    tol_abs = (
        policy.po_amount_tolerance_absolute
        if policy is not None
        else settings.PO_AMOUNT_TOLERANCE_ABSOLUTE
    )

    # Percentage tolerance
    if discrepancy_percent <= tol_pct:
        return True

    # Absolute tolerance (if configured)
    if tol_abs is not None:
        threshold = Decimal(str(tol_abs))
        threshold = round_currency(threshold, currency)
        if abs_discrepancy <= threshold:
            return True

    return False


def record_validation_run(
    db: Session,
    invoice: Invoice,
    po: Optional[PurchaseOrder],
    match_result: MatchResult,
    conversion_record_id: Optional[str] = None,
) -> ValidationRun:
    """
    Create a validation run record preserving all context.
    Requirement: Preserve the exact exchange rate and policy used for every validation run.
    """
    policy = get_matching_settings(db)
    was_auto_approved = (
        match_result.result == ValidationResult.PASS
        and match_result.discrepancy is not None
        and match_result.discrepancy != 0
        and policy.auto_approve_on_match
    )
    validation = ValidationRun(
        invoice_id=invoice.id,
        po_id=po.id if po else None,
        result=match_result.result,
        result_details=match_result.details,
        comparison_currency=match_result.comparison_currency,
        invoice_effective_total=match_result.invoice_effective_total,
        po_total_amount=match_result.po_total if po else None,
        po_remaining_balance=match_result.po_remaining_balance if po else None,
        amount_discrepancy=match_result.discrepancy,
        discrepancy_percent=match_result.discrepancy_percent,
        within_tolerance=match_result.within_tolerance,
        exchange_rate_used=invoice.exchange_rate if invoice.currency_conversion_needed else None,
        exchange_rate_date_policy=(
            invoice.exchange_rate_date_policy if invoice.currency_conversion_needed else None
        ),
        exchange_rate_provider=(
            invoice.exchange_rate_provider if invoice.currency_conversion_needed else None
        ),
        conversion_record_id=conversion_record_id,
        auto_approved=was_auto_approved,
        validation_context={
            "invoice_original_currency": invoice.original_currency,
            "invoice_original_total": str(invoice.original_total_amount),
            "invoice_effective_currency": invoice.effective_currency,
            "invoice_effective_total": str(invoice.effective_total_amount),
            "conversion_needed": invoice.currency_conversion_needed,
            "exchange_rate": str(invoice.exchange_rate) if invoice.exchange_rate else None,
            "exchange_rate_date": str(invoice.exchange_rate_date) if invoice.exchange_rate_date else None,
            "tolerance_percent": float(policy.po_amount_tolerance_percent),
            "tolerance_absolute": (
                float(policy.po_amount_tolerance_absolute)
                if policy.po_amount_tolerance_absolute is not None
                else None
            ),
            "auto_approve_enabled": policy.auto_approve_on_match,
            "allow_over_balance_within_tolerance": policy.allow_over_balance_within_tolerance,
            "timestamp": datetime.utcnow().isoformat(),
        },
    )

    db.add(validation)
    return validation


def update_po_balance(
    db: Session,
    po: PurchaseOrder,
    invoice_amount: Decimal,
) -> None:
    """
    Update PO's invoiced amount and remaining balance.
    All amounts are in PO currency (Req #12).
    """
    po.total_invoiced_amount += invoice_amount
    po.remaining_balance = po.total_amount - po.total_invoiced_amount
    if po.remaining_balance <= 0:
        po.status = "FULLY_INVOICED"
