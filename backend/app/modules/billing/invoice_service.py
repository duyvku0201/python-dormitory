"""Invoice lifecycle and financial adjustment services."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from app.extensions import db
from app.models.invoice import Invoice
from app.models.payment import FinancialAdjustment
from app.modules.auth.service import ConflictError
from app.modules.billing.calculations import (
    calculate_rent_per_student,
    calculate_water_fee_per_student,
)
from app.modules.billing.repository import BillingRepository
from app.modules.billing.schemas import (
    parse_reason,
    parse_uuid,
    validate_invoice_create_payload,
    validate_invoice_status_filter,
    validate_invoice_type_filter,
)
from app.security.permissions import (
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLE_STUDENT,
    ForbiddenError,
    require_roles,
)
from app.services.audit import record_audit_event
from app.services.financial_adjustments import create_financial_adjustment
from app.services.unit_of_work import assert_expected_version, bump_version
from app.services.versioning import build_snapshot, record_version

_MANAGER_ROLES = {ROLE_ADMIN, ROLE_MANAGER}
_READ_ROLES = _MANAGER_ROLES | {ROLE_STUDENT}


class InvoiceService:
    """Create, read, void, and adjust invoices with versioning and audit history."""

    def __init__(
        self,
        repo: BillingRepository | None = None,
        session: Any | None = None,
    ) -> None:
        self.session = session if session is not None else db.session
        self.repo = repo if repo is not None else BillingRepository(session=self.session)

    def _record_invoice_history(
        self,
        *,
        invoice: Invoice,
        actor_id: Any,
        action: str,
        previous_version: int | None = None,
        reason: str | None = None,
        change_details: dict[str, Any] | None = None,
    ) -> None:
        record_version(
            session=self.session,
            entity_type="INVOICE",
            entity_id=invoice.id,
            version_no=invoice.version_id,
            snapshot=build_snapshot(invoice),
            actor_id=actor_id,
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=actor_id,
            action=action,
            entity_type="INVOICE",
            record_id=invoice.id,
            previous_version=previous_version,
            new_version=invoice.version_id,
            reason=reason,
            change_details=change_details,
        )

    def generate_initial_invoices_for_contract(
        self,
        *,
        contract: Any,
        period: Any,
        room: Any,
        due_at: datetime,
        actor_id: Any,
        reason: str = "initial contract billing",
    ) -> list[Invoice]:
        """Generate server-calculated ``RENT`` and ``WATER`` invoices for a contract."""
        rent_amount = calculate_rent_per_student(period.room_total_price, room.capacity)
        water_amount = calculate_water_fee_per_student(period.water_fee_per_student)
        invoices: list[Invoice] = []
        for invoice_type, amount in (("RENT", rent_amount), ("WATER", water_amount)):
            invoice = Invoice(
                id=uuid.uuid4(),
                contract_id=contract.id,
                student_id=contract.student_id,
                room_id=None,
                type=invoice_type,
                period_start=period.starts_on,
                period_end=period.ends_on,
                billing_month=None,
                amount=amount,
                status="UNPAID",
                due_at=due_at,
                paid_at=None,
                version_id=1,
            )
            self.repo.save_invoice(invoice)
            self.session.flush()
            self._record_invoice_history(
                invoice=invoice,
                actor_id=actor_id,
                action="CREATE",
                reason=reason,
                change_details={"type": invoice_type, "amount": str(amount)},
            )
            invoices.append(invoice)
        return invoices

    def create_invoice(
        self,
        *,
        actor: dict[str, Any] | None,
        data: dict[str, Any],
    ) -> Invoice:
        verified = require_roles(actor, _MANAGER_ROLES)
        values = validate_invoice_create_payload(data)
        contract = self.repo.get_contract(values["contract_id"])
        if contract is None:
            raise LookupError("Contract not found")
        period = self.repo.get_period(contract.stay_period_id)
        if period is None:
            raise LookupError("Stay period not found")
        room = self.repo.get_room(contract.current_room_id)
        if room is None:
            raise LookupError("Room not found")

        invoice_type = values["type"]
        if invoice_type == "RENT":
            amount = calculate_rent_per_student(period.room_total_price, room.capacity)
        elif invoice_type == "WATER":
            amount = calculate_water_fee_per_student(period.water_fee_per_student)
        else:
            amount = values["amount"]

        period_start = values.get("period_start", period.starts_on)
        period_end = values.get("period_end", period.ends_on)
        if period_end < period_start:
            raise ValueError("period_end must be on or after period_start")

        invoice = Invoice(
            id=uuid.uuid4(),
            contract_id=contract.id,
            student_id=contract.student_id,
            room_id=None,
            type=invoice_type,
            period_start=period_start,
            period_end=period_end,
            billing_month=None,
            amount=amount,
            status="UNPAID",
            due_at=values["due_at"],
            paid_at=None,
            version_id=1,
        )
        self.repo.save_invoice(invoice)
        self.session.flush()
        self._record_invoice_history(
            invoice=invoice,
            actor_id=verified["id"],
            action="CREATE",
            reason=values.get("reason") or f"create {invoice_type} invoice",
            change_details={"type": invoice_type, "amount": str(amount)},
        )
        return invoice

    def list_invoices(
        self,
        *,
        actor: dict[str, Any] | None,
        student_id: Any | None = None,
        room_id: Any | None = None,
        contract_id: Any | None = None,
        invoice_type: str | None = None,
        status: str | None = None,
        billing_month: date | None = None,
        overdue_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Invoice], int]:
        verified = require_roles(actor, _READ_ROLES)
        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("page must be positive and page_size must be between 1 and 100")
        normalized_type = validate_invoice_type_filter(invoice_type)
        normalized_status = validate_invoice_status_filter(status)

        resident_invoice_ids: list[Any] | None = None
        scoped_student_id = (
            parse_uuid(student_id, "student_id") if student_id is not None else None
        )
        scoped_room_id = parse_uuid(room_id, "room_id") if room_id is not None else None
        scoped_contract_id = (
            parse_uuid(contract_id, "contract_id") if contract_id is not None else None
        )
        if verified["role"] == ROLE_STUDENT:
            student = self.repo.get_student_by_user_id(verified["id"])
            if student is None or student.is_deleted:
                raise LookupError("Student profile not found")
            scoped_student_id = student.id
            scoped_room_id = None
            scoped_contract_id = None
            resident_invoice_ids = self.repo.list_student_bill_resident_invoice_ids(
                student.id
            )

        return self.repo.list_invoices(
            student_id=scoped_student_id,
            include_resident_invoice_ids=resident_invoice_ids,
            room_id=scoped_room_id,
            contract_id=scoped_contract_id,
            invoice_type=normalized_type,
            status=normalized_status,
            billing_month=billing_month,
            overdue_only=overdue_only,
            page=page,
            page_size=page_size,
        )

    def get_invoice(
        self,
        *,
        actor: dict[str, Any] | None,
        invoice_id: Any,
    ) -> Invoice:
        verified = require_roles(actor, _READ_ROLES)
        parsed_id = parse_uuid(invoice_id, "invoice_id")
        invoice = self.repo.get_invoice(parsed_id)
        if invoice is None:
            raise LookupError("Invoice not found")
        if verified["role"] == ROLE_STUDENT:
            student = self.repo.get_student_by_user_id(verified["id"])
            if student is None or student.is_deleted:
                raise ForbiddenError("You do not have permission to access this invoice")
            is_owner = invoice.student_id is not None and invoice.student_id == student.id
            is_resident = (
                invoice.room_id is not None
                and self.repo.is_student_in_bill_residents(invoice.id, student.id)
            )
            if not (is_owner or is_resident):
                raise ForbiddenError("You do not have permission to access this invoice")
        return invoice

    def void_invoice(
        self,
        *,
        actor: dict[str, Any] | None,
        invoice_id: Any,
        expected_version: int,
        reason: str,
    ) -> Invoice:
        verified = require_roles(actor, _MANAGER_ROLES)
        clean_reason = parse_reason(reason, required=True)
        parsed_id = parse_uuid(invoice_id, "invoice_id")
        invoice = self.repo.get_invoice_for_update(parsed_id)
        if invoice is None:
            raise LookupError("Invoice not found")
        if invoice.status == "PAID":
            raise ConflictError("Paid invoices cannot be voided; record a financial adjustment")
        if invoice.status == "VOID":
            raise ConflictError("Invoice is already void")
        previous_version = invoice.version_id
        bump_version(invoice, expected_version)
        invoice.status = "VOID"
        self.repo.save_invoice(invoice)
        self.session.flush()
        self._record_invoice_history(
            invoice=invoice,
            actor_id=verified["id"],
            action="VOID",
            previous_version=previous_version,
            reason=clean_reason,
        )
        return invoice

    def adjust_invoice(
        self,
        *,
        actor: dict[str, Any] | None,
        invoice_id: Any,
        expected_version: int,
        kind: str,
        amount: Decimal,
        reason: str,
    ) -> FinancialAdjustment:
        """Record an append-only adjustment for a contract-backed invoice.

        Paid invoices and payment events are never mutated or erased.
        """
        verified = require_roles(actor, _MANAGER_ROLES)
        clean_reason = parse_reason(reason, required=True)
        parsed_id = parse_uuid(invoice_id, "invoice_id")
        invoice = self.repo.get_invoice_for_update(parsed_id)
        if invoice is None:
            raise LookupError("Invoice not found")
        assert_expected_version(invoice, expected_version)
        if invoice.contract_id is None:
            raise ConflictError(
                "Room-level electricity invoices cannot be adjusted against an individual contract"
            )
        adjustment = create_financial_adjustment(
            session=self.session,
            contract_id=invoice.contract_id,
            invoice_id=invoice.id,
            actor_id=verified["id"],
            kind=kind,
            amount=amount,
            reason=clean_reason,
        )
        if adjustment is None:
            raise ValueError("Adjustment amount must be greater than zero")
        return adjustment

    def create_contract_adjustment(
        self,
        *,
        actor: dict[str, Any] | None,
        contract_id: Any,
        kind: str,
        amount: Decimal,
        reason: str,
        invoice_id: Any | None = None,
    ) -> FinancialAdjustment:
        verified = require_roles(actor, _MANAGER_ROLES)
        clean_reason = parse_reason(reason, required=True)
        parsed_contract_id = parse_uuid(contract_id, "contract_id")
        contract = self.repo.get_contract(parsed_contract_id)
        if contract is None:
            raise LookupError("Contract not found")
        parsed_invoice_id = None
        if invoice_id is not None:
            parsed_invoice_id = parse_uuid(invoice_id, "invoice_id")
            invoice = self.repo.get_invoice(parsed_invoice_id)
            if invoice is None:
                raise LookupError("Invoice not found")
            if invoice.contract_id != contract.id:
                raise ConflictError("Invoice does not belong to the specified contract")
        adjustment = create_financial_adjustment(
            session=self.session,
            contract_id=contract.id,
            invoice_id=parsed_invoice_id,
            actor_id=verified["id"],
            kind=kind,
            amount=amount,
            reason=clean_reason,
        )
        if adjustment is None:
            raise ValueError("Adjustment amount must be greater than zero")
        return adjustment

    def settle_adjustment(
        self,
        *,
        actor: dict[str, Any] | None,
        adjustment_id: Any,
        settled_at: datetime | None = None,
    ) -> FinancialAdjustment:
        """Mark a pending financial adjustment as settled (Dormitory Manager only)."""
        verified = require_roles(actor, {ROLE_MANAGER})
        parsed_id = parse_uuid(adjustment_id, "adjustment_id")
        adjustment = self.repo.get_financial_adjustment_for_update(parsed_id)
        if adjustment is None:
            raise LookupError("Financial adjustment not found")
        if adjustment.status == "SETTLED":
            raise ConflictError("Financial adjustment is already settled")
        effective_settled_at = settled_at or datetime.now(timezone.utc)
        adjustment.status = "SETTLED"
        adjustment.settled_at = effective_settled_at
        adjustment.settled_by = verified["id"]
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="SETTLE",
            entity_type="FINANCIAL_ADJUSTMENT",
            record_id=adjustment.id,
            change_details={
                "settled_at": effective_settled_at.isoformat(),
                "amount": str(adjustment.amount),
                "kind": adjustment.kind,
            },
        )
        return adjustment
