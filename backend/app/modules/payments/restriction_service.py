"""Registration restriction lifecycle for overdue room electricity bills."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from app.extensions import db
from app.models.payment import RegistrationRestriction
from app.modules.payments.repository import PaymentsRepository
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT, require_authenticated, require_roles
from app.services.audit import record_audit_event


class RestrictionService:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session
        self.repository = PaymentsRepository(self.session)

    def apply_overdue_electricity_restrictions(
        self,
        *,
        actor: dict[str, Any] | None,
        invoice_id: Any,
        as_of: datetime | None = None,
    ) -> list[RegistrationRestriction]:
        """Create ACTIVE restrictions for all captured residents of an overdue electricity bill."""
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        check_time = as_of or datetime.now(timezone.utc)
        if check_time.tzinfo is None:
            check_time = check_time.replace(tzinfo=timezone.utc)

        invoice = self.repository.get_invoice_for_update(invoice_id)
        if invoice is None:
            raise LookupError("Invoice not found")
        if invoice.type != "ELECTRICITY":
            raise ValueError("Only electricity invoices trigger room registration restrictions")
        if invoice.status == "PAID":
            raise ValueError("Cannot restrict residents for a paid invoice")
        if invoice.status == "VOID":
            raise ValueError("Cannot restrict residents for a void invoice")
        if invoice.due_at > check_time:
            raise ValueError("Invoice is not yet overdue")

        existing_student_ids = {
            r.student_id for r in self.repository.get_active_restrictions_for_invoice(invoice.id)
        }
        residents = self.repository.get_bill_residents(invoice.id)
        created: list[RegistrationRestriction] = []
        for resident in residents:
            if resident.student_id in existing_student_ids:
                continue
            restriction = RegistrationRestriction(
                id=uuid.uuid4(),
                student_id=resident.student_id,
                source_invoice_id=invoice.id,
                status="ACTIVE",
            )
            self.session.add(restriction)
            self.session.flush()
            record_audit_event(
                session=self.session,
                actor_id=verified["id"],
                action="CREATE",
                entity_type="REGISTRATION_RESTRICTION",
                record_id=restriction.id,
                reason="Overdue room electricity bill",
                change_details={
                    "student_id": str(resident.student_id),
                    "source_invoice_id": str(invoice.id),
                },
            )
            created.append(restriction)
        return created

    def release_restrictions_for_invoice(
        self,
        *,
        actor: dict[str, Any] | None,
        invoice_id: Any,
        reason: str,
    ) -> list[RegistrationRestriction]:
        """Manager explicitly confirms releasing restrictions after room bill is PAID."""
        verified = require_roles(actor, (ROLE_MANAGER,))
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required")

        invoice = self.repository.get_invoice_for_update(invoice_id)
        if invoice is None:
            raise LookupError("Invoice not found")
        if invoice.status != "PAID":
            raise ValueError("Restrictions can only be released after the invoice is paid")

        now = datetime.now(timezone.utc)
        active = self.repository.get_active_restrictions_for_invoice(invoice.id)
        for restriction in active:
            restriction.status = "RELEASED"
            restriction.released_at = now
            restriction.released_by = verified["id"]
            record_audit_event(
                session=self.session,
                actor_id=verified["id"],
                action="RELEASE",
                entity_type="REGISTRATION_RESTRICTION",
                record_id=restriction.id,
                reason=reason.strip(),
                change_details={
                    "student_id": str(restriction.student_id),
                    "source_invoice_id": str(invoice.id),
                },
            )
        self.session.flush()
        return active

    def list_restrictions(
        self,
        *,
        actor: dict[str, Any] | None,
        status: str | None = None,
        student_id: Any | None = None,
        invoice_id: Any | None = None,
        page: int | None = None,
        page_size: int = 20,
    ) -> list[RegistrationRestriction] | tuple[list[RegistrationRestriction], int]:
        verified = require_authenticated(actor)
        if page is not None and (page < 1 or not 1 <= page_size <= 100):
            raise ValueError("page must be positive and page_size must be between 1 and 100")
        if verified["role"] == ROLE_STUDENT:
            student = self.repository.get_student_by_user_id(verified["id"])
            if student is None:
                return ([], 0) if page is not None else []
            return self.repository.list_restrictions(
                student_id=student.id,
                status=status,
                invoice_id=invoice_id,
                page=page,
                page_size=page_size,
            )
        return self.repository.list_restrictions(
            student_id=student_id,
            status=status,
            invoice_id=invoice_id,
            page=page,
            page_size=page_size,
        )
