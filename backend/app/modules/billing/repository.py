"""Repository queries for invoices, meter readings, tariffs, and room residents."""

from __future__ import annotations

from datetime import date
from typing import Any
import uuid

from sqlalchemy import and_, or_

from app.extensions import db
from app.models.contract import Contract, RoomStay
from app.models.invoice import BillResident, Invoice, MeterReading
from app.models.period import ElectricityTariff
from app.models.student import Student


def _to_uuid(value: Any, field: str = "id") -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a valid UUID") from error


class BillingRepository:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_invoice(self, invoice_id: Any) -> Invoice | None:
        return self.session.get(Invoice, _to_uuid(invoice_id, "invoice_id"))

    def get_invoice_for_update(self, invoice_id: Any) -> Invoice | None:
        return (
            self.session.query(Invoice)
            .filter(Invoice.id == _to_uuid(invoice_id, "invoice_id"))
            .with_for_update()
            .one_or_none()
        )

    def get_student_by_user_id(self, user_id: Any) -> Student | None:
        return (
            self.session.query(Student)
            .filter(Student.user_id == _to_uuid(user_id, "user_id"), Student.is_deleted.is_(False))
            .one_or_none()
        )

    def list_invoices(
        self,
        *,
        student_id: Any | None = None,
        room_id: Any | None = None,
        status: str | None = None,
        invoice_type: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Invoice], int]:
        query = self.session.query(Invoice)
        if student_id is not None:
            sid = _to_uuid(student_id, "student_id")
            resident_invoice_ids = (
                self.session.query(BillResident.invoice_id)
                .filter(BillResident.student_id == sid)
                .subquery()
            )
            query = query.filter(
                or_(Invoice.student_id == sid, Invoice.id.in_(resident_invoice_ids))
            )
        if room_id is not None:
            query = query.filter(Invoice.room_id == _to_uuid(room_id, "room_id"))
        if status:
            query = query.filter(Invoice.status == status.upper())
        if invoice_type:
            query = query.filter(Invoice.type == invoice_type.upper())

        total = query.count()
        items = (
            query.order_by(Invoice.due_at.desc(), Invoice.created_at.desc(), Invoice.id)
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total

    def get_effective_tariff(self, stay_period_id: Any, billing_month: date) -> ElectricityTariff | None:
        return (
            self.session.query(ElectricityTariff)
            .filter(
                ElectricityTariff.stay_period_id == _to_uuid(stay_period_id, "stay_period_id"),
                ElectricityTariff.effective_month <= billing_month,
            )
            .order_by(ElectricityTariff.effective_month.desc())
            .first()
        )

    def get_overlapping_stays(
        self,
        room_id: Any,
        period_start: date,
        period_end: date,
    ) -> list[tuple[RoomStay, Contract]]:
        return (
            self.session.query(RoomStay, Contract)
            .join(Contract, RoomStay.contract_id == Contract.id)
            .filter(
                RoomStay.room_id == _to_uuid(room_id, "room_id"),
                RoomStay.status.in_(("RESERVED", "OCCUPIED", "ENDED")),
                RoomStay.starts_on <= period_end,
                or_(RoomStay.ends_on.is_(None), RoomStay.ends_on >= period_start),
            )
            .order_by(RoomStay.created_at.asc())
            .all()
        )

    def get_meter_reading_for_room_month(self, room_id: Any, billing_month: date) -> MeterReading | None:
        return (
            self.session.query(MeterReading)
            .filter(
                MeterReading.room_id == _to_uuid(room_id, "room_id"),
                MeterReading.billing_month == billing_month,
            )
            .one_or_none()
        )

    def list_meter_readings_for_room(
        self, room_id: Any, *, page: int | None = None, page_size: int = 20
    ) -> list[MeterReading] | tuple[list[MeterReading], int]:
        query = (
            self.session.query(MeterReading)
            .filter(MeterReading.room_id == _to_uuid(room_id, "room_id"))
            .order_by(MeterReading.billing_month.desc(), MeterReading.id)
        )
        if page is None:
            return query.all()
        total = query.count()
        return query.offset((page - 1) * page_size).limit(page_size).all(), total
