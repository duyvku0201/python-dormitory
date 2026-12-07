"""Full manual payment recording and financial adjustment settlement service."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
import uuid

from app.extensions import db
from app.models.invoice import Invoice
from app.models.payment import FinancialAdjustment, PaymentEvent
from app.modules.payments.repository import PaymentsRepository
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, require_roles
from app.services.audit import record_audit_event
from app.services.financial_adjustments import create_financial_adjustment
from app.services.unit_of_work import bump_version
from app.services.versioning import build_snapshot, record_version


class PaymentService:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session
        self.repository = PaymentsRepository(self.session)

    def record_payment(
        self,
        *,
        actor: dict[str, Any] | None,
        invoice_id: Any,
        expected_version: int,
        paid_at: datetime,
    ) -> tuple[PaymentEvent, Invoice]:
        """Manager records full manual payment date for an unpaid/overdue invoice."""
        verified = require_roles(actor, (ROLE_MANAGER,))
        paid_ts = paid_at if paid_at.tzinfo else paid_at.replace(tzinfo=timezone.utc)

        invoice = self.repository.get_invoice_for_update(invoice_id)
        if invoice is None:
            raise LookupError("Invoice not found")
        if invoice.status == "PAID":
            raise ValueError("Invoice is already paid")
        if invoice.status == "VOID":
            raise ValueError("Cannot record payment for a void invoice")
        if self.repository.get_payment_for_invoice(invoice.id) is not None:
            raise ValueError("Payment event already exists for this invoice")
        if invoice.amount <= 0:
            raise ValueError("Invoice amount must be positive to record payment")

        prev_version = invoice.version_id
        new_version = bump_version(invoice, expected_version)
        invoice.status = "PAID"
        invoice.paid_at = paid_ts

        event = PaymentEvent(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            amount=invoice.amount,
            paid_at=paid_ts,
            recorded_by=verified["id"],
        )
        self.session.add(event)
        self.session.flush()

        record_version(
            session=self.session,
            entity_type="INVOICE",
            entity_id=invoice.id,
            version_no=new_version,
            snapshot=build_snapshot(invoice),
            actor_id=verified["id"],
            reason="Full manual payment recorded",
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="RECORD_PAYMENT",
            entity_type="PAYMENT",
            record_id=event.id,
            previous_version=prev_version,
            new_version=new_version,
            reason="Full manual payment recorded",
            change_details={
                "invoice_id": str(invoice.id),
                "amount": str(invoice.amount),
                "paid_at": paid_ts.isoformat(),
            },
        )

        # Activate PENDING_PAYMENT contract when all its initial invoices are paid
        if invoice.contract_id is not None:
            contract = self.repository.get_contract_for_update(invoice.contract_id)
            if (
                contract is not None
                and contract.status == "PENDING_PAYMENT"
                and not self.repository.has_unpaid_contract_invoices(contract.id)
            ):
                prev_c_ver = contract.version_id
                contract.version_id = prev_c_ver + 1
                contract.status = "ACTIVE"
                stay = self.repository.get_active_room_stay(contract.id)
                if stay is not None and stay.status == "RESERVED":
                    stay.status = "OCCUPIED"
                self.session.flush()
                record_version(
                    session=self.session,
                    entity_type="CONTRACT",
                    entity_id=contract.id,
                    version_no=contract.version_id,
                    snapshot=build_snapshot(contract),
                    actor_id=verified["id"],
                    reason="Activated after full initial payment",
                )
                record_audit_event(
                    session=self.session,
                    actor_id=verified["id"],
                    action="ACTIVATE",
                    entity_type="CONTRACT",
                    record_id=contract.id,
                    previous_version=prev_c_ver,
                    new_version=contract.version_id,
                    reason="Activated after full initial payment",
                )

        return event, invoice

    def create_contract_adjustment(
        self,
        *,
        actor: dict[str, Any] | None,
        contract_id: Any,
        kind: str,
        amount: Decimal,
        reason: str,
        invoice_id: Any | None = None,
    ) -> FinancialAdjustment | None:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        contract = self.repository.get_contract(contract_id)
        if contract is None:
            raise LookupError("Contract not found")
        return create_financial_adjustment(
            session=self.session,
            contract_id=contract.id,
            actor_id=verified["id"],
            kind=kind.upper(),
            amount=amount,
            reason=reason,
            invoice_id=invoice_id,
        )

    def settle_adjustment(
        self,
        *,
        actor: dict[str, Any] | None,
        adjustment_id: Any,
        settled_at: datetime,
    ) -> FinancialAdjustment:
        verified = require_roles(actor, (ROLE_MANAGER,))
        settled_ts = settled_at if settled_at.tzinfo else settled_at.replace(tzinfo=timezone.utc)
        adj = self.repository.get_adjustment_for_update(adjustment_id)
        if adj is None:
            raise LookupError("Financial adjustment not found")
        if adj.status == "SETTLED":
            raise ValueError("Financial adjustment is already settled")

        adj.status = "SETTLED"
        adj.settled_at = settled_ts
        adj.settled_by = verified["id"]
        self.session.flush()

        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="SETTLE",
            entity_type="FINANCIAL_ADJUSTMENT",
            record_id=adj.id,
            reason="Financial adjustment settled",
            change_details={"settled_at": settled_ts.isoformat(), "amount": str(adj.amount)},
        )
        return adj
