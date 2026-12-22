"""Repository queries for payments, adjustments, and registration restrictions."""

from __future__ import annotations

from typing import Any
import uuid

from app.extensions import db
from app.models.contract import Contract, RoomStay
from app.models.invoice import BillResident, Invoice
from app.models.payment import FinancialAdjustment, PaymentEvent, RegistrationRestriction
from app.models.student import Student


def _to_uuid(value: Any, field: str = "id") -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a valid UUID") from error


class PaymentsRepository:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_invoice_for_update(self, invoice_id: Any) -> Invoice | None:
        return (
            self.session.query(Invoice)
            .filter(Invoice.id == _to_uuid(invoice_id, "invoice_id"))
            .with_for_update()
            .one_or_none()
        )

    def get_payment_for_invoice(self, invoice_id: Any) -> PaymentEvent | None:
        return (
            self.session.query(PaymentEvent)
            .filter(PaymentEvent.invoice_id == _to_uuid(invoice_id, "invoice_id"))
            .one_or_none()
        )

    def get_contract(self, contract_id: Any) -> Contract | None:
        return self.session.get(Contract, _to_uuid(contract_id, "contract_id"))

    def get_contract_for_update(self, contract_id: Any) -> Contract | None:
        return (
            self.session.query(Contract)
            .filter(Contract.id == _to_uuid(contract_id, "contract_id"))
            .with_for_update()
            .one_or_none()
        )

    def get_active_room_stay(self, contract_id: Any) -> RoomStay | None:
        return (
            self.session.query(RoomStay)
            .filter(
                RoomStay.contract_id == _to_uuid(contract_id, "contract_id"),
                RoomStay.status.in_(("RESERVED", "OCCUPIED")),
            )
            .one_or_none()
        )

    def has_unpaid_contract_invoices(self, contract_id: Any) -> bool:
        return (
            self.session.query(Invoice.id)
            .filter(
                Invoice.contract_id == _to_uuid(contract_id, "contract_id"),
                Invoice.status.in_(("UNPAID", "OVERDUE")),
            )
            .first()
            is not None
        )

    def get_adjustment_for_update(self, adjustment_id: Any) -> FinancialAdjustment | None:
        return (
            self.session.query(FinancialAdjustment)
            .filter(FinancialAdjustment.id == _to_uuid(adjustment_id, "adjustment_id"))
            .with_for_update()
            .one_or_none()
        )

    def get_bill_residents(self, invoice_id: Any) -> list[BillResident]:
        return (
            self.session.query(BillResident)
            .filter(BillResident.invoice_id == _to_uuid(invoice_id, "invoice_id"))
            .all()
        )

    def get_active_restrictions_for_invoice(self, invoice_id: Any) -> list[RegistrationRestriction]:
        return (
            self.session.query(RegistrationRestriction)
            .filter(
                RegistrationRestriction.source_invoice_id == _to_uuid(invoice_id, "invoice_id"),
                RegistrationRestriction.status == "ACTIVE",
            )
            .with_for_update()
            .all()
        )

    def list_restrictions(
        self,
        *,
        student_id: Any | None = None,
        status: str | None = None,
        invoice_id: Any | None = None,
        page: int | None = None,
        page_size: int = 20,
    ) -> list[RegistrationRestriction] | tuple[list[RegistrationRestriction], int]:
        query = self.session.query(RegistrationRestriction)
        if student_id is not None:
            query = query.filter(RegistrationRestriction.student_id == _to_uuid(student_id, "student_id"))
        if status:
            query = query.filter(RegistrationRestriction.status == status.upper())
        if invoice_id is not None:
            query = query.filter(
                RegistrationRestriction.source_invoice_id == _to_uuid(invoice_id, "invoice_id")
            )
        query = query.order_by(RegistrationRestriction.created_at.desc(), RegistrationRestriction.id)
        if page is None:
            return query.all()
        total = query.count()
        return query.offset((page - 1) * page_size).limit(page_size).all(), total

    def get_student_by_user_id(self, user_id: Any) -> Student | None:
        return (
            self.session.query(Student)
            .filter(Student.user_id == _to_uuid(user_id, "user_id"), Student.is_deleted.is_(False))
            .one_or_none()
        )
