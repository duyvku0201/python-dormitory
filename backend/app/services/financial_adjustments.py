"""Append-only financial adjustments shared by transfer and billing workflows."""

from __future__ import annotations

import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.models.payment import FinancialAdjustment
from app.services.audit import record_audit_event


def create_financial_adjustment(
    *,
    session: Any,
    contract_id: Any,
    actor_id: Any,
    kind: str,
    amount: Decimal,
    reason: str,
    invoice_id: Any | None = None,
) -> FinancialAdjustment | None:
    if kind not in {"CHARGE", "REFUND"}:
        raise ValueError("kind must be CHARGE or REFUND")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("reason is required")
    amount = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount < 0:
        raise ValueError("amount cannot be negative")
    if amount == 0:
        return None

    adjustment = FinancialAdjustment(
        id=uuid.uuid4(),
        invoice_id=invoice_id,
        contract_id=contract_id,
        kind=kind,
        amount=amount,
        reason=reason.strip(),
        status="PENDING",
        created_by=actor_id,
    )
    session.add(adjustment)
    record_audit_event(
        session=session,
        actor_id=actor_id,
        action="CREATE",
        entity_type="FINANCIAL_ADJUSTMENT",
        record_id=adjustment.id,
        reason=reason.strip(),
        change_details={"kind": kind, "amount": str(amount), "contract_id": str(contract_id)},
    )
    return adjustment
