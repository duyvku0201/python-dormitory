"""Invoice generation, voiding, and adjustment service."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
import uuid

from app.extensions import db
from app.models.invoice import Invoice
from app.modules.billing.calculations import round_money
from app.modules.billing.repository import BillingRepository, _to_uuid
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT, require_authenticated, require_roles
from app.services.audit import record_audit_event
from app.services.financial_adjustments import create_financial_adjustment
from app.services.unit_of_work import bump_version
from app.services.versioning import build_snapshot, record_version

ALLOWED_INVOICE_TYPES = frozenset({"ROOM_RENT", "WATER", "FEE", "ELECTRICITY"})


class InvoiceService:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session
        self.repository = BillingRepository(self.session)

    def create_invoice(
        self,
        *,
        actor: dict[str, Any] | None,
        invoice_type: str,
        period_start: date,
        period_end: date,
        amount: Decimal,
        due_at: datetime,
        reason: str,
        contract_id: Any | None = None,
        student_id: Any | None = None,
        room_id: Any | None = None,
        billing_month: date | None = None,
    ) -> Invoice:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        normalized_type = (invoice_type or "").upper()
        if normalized_type not in ALLOWED_INVOICE_TYPES:
            raise ValueError(f"Unsupported invoice type: {invoice_type}")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required")
        if period_end < period_start:
            raise ValueError("period_end must be on or after period_start")
        rounded_amount = round_money(amount)
        if rounded_amount < 0:
            raise ValueError("amount cannot be negative")

        has_student = student_id is not None
        has_room = room_id is not None
        if has_student == has_room:
            raise ValueError("Exactly one of student_id or room_id must be provided")
        if normalized_type == "ELECTRICITY" and not has_room:
            raise ValueError("Electricity invoices must belong to a room")
        if normalized_type != "ELECTRICITY" and not has_student:
            raise ValueError("Non-electricity invoices must belong to a student")

        due_value = due_at if due_at.tzinfo else due_at.replace(tzinfo=timezone.utc)
        invoice = Invoice(
            id=uuid.uuid4(),
            contract_id=_to_uuid(contract_id, "contract_id") if contract_id else None,
            student_id=_to_uuid(student_id, "student_id") if has_student else None,
            room_id=_to_uuid(room_id, "room_id") if has_room else None,
            type=normalized_type,
            period_start=period_start,
            period_end=period_end,
            billing_month=billing_month,
            amount=rounded_amount,
            status="UNPAID",
            due_at=due_value,
            version_id=1,
        )
        self.session.add(invoice)
        self.session.flush()

        record_version(
            session=self.session,
            entity_type="INVOICE",
            entity_id=invoice.id,
            version_no=1,
            snapshot=build_snapshot(invoice),
            actor_id=verified["id"],
            reason=reason.strip(),
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CREATE",
            entity_type="INVOICE",
            record_id=invoice.id,
            previous_version=None,
            new_version=1,
            reason=reason.strip(),
            change_details={"type": normalized_type, "amount": str(rounded_amount)},
        )
        return invoice

    def list_invoices(
        self,
        *,
        actor: dict[str, Any] | None,
        status: str | None = None,
        invoice_type: str | None = None,
        student_id: Any | None = None,
        room_id: Any | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Invoice], int]:
        verified = require_authenticated(actor)
        if verified["role"] == ROLE_STUDENT:
            student = self.repository.get_student_by_user_id(verified["id"])
            if student is None:
                return [], 0
            return self.repository.list_invoices(
                student_id=student.id,
                status=status,
                invoice_type=invoice_type,
                page=page,
                page_size=page_size,
            )
        return self.repository.list_invoices(
            student_id=student_id,
            room_id=room_id,
            status=status,
            invoice_type=invoice_type,
            page=page,
            page_size=page_size,
        )

    def void_invoice(
        self,
        *,
        actor: dict[str, Any] | None,
        invoice_id: Any,
        expected_version: int,
        reason: str,
    ) -> Invoice:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required")

        invoice = self.repository.get_invoice_for_update(invoice_id)
        if invoice is None:
            raise LookupError("Invoice not found")
        if invoice.status == "PAID":
            raise ValueError("Cannot void a paid invoice")
        if invoice.status == "VOID":
            raise ValueError("Invoice is already void")

        prev_version = invoice.version_id
        new_version = bump_version(invoice, expected_version)
        invoice.status = "VOID"
        self.session.flush()

        record_version(
            session=self.session,
            entity_type="INVOICE",
            entity_id=invoice.id,
            version_no=new_version,
            snapshot=build_snapshot(invoice),
            actor_id=verified["id"],
            reason=reason.strip(),
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="VOID",
            entity_type="INVOICE",
            record_id=invoice.id,
            previous_version=prev_version,
            new_version=new_version,
            reason=reason.strip(),
        )
        return invoice

    def adjust_invoice(
        self,
        *,
        actor: dict[str, Any] | None,
        invoice_id: Any,
        kind: str,
        amount: Decimal,
        reason: str,
    ):
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        invoice = self.repository.get_invoice(invoice_id)
        if invoice is None:
            raise LookupError("Invoice not found")
        if invoice.contract_id is None:
            raise ValueError("Invoice is not linked to a contract for adjustment")
        return create_financial_adjustment(
            session=self.session,
            contract_id=invoice.contract_id,
            actor_id=verified["id"],
            kind=kind.upper(),
            amount=amount,
            reason=reason,
            invoice_id=invoice.id,
        )
