"""Persistence queries for invoices, meter readings, residents, and adjustments."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import case, or_

from app.extensions import db
from app.models.contract import Contract, RoomStay
from app.models.facility import Room
from app.models.invoice import BillResident, Invoice, MeterReading
from app.models.payment import FinancialAdjustment
from app.models.period import ElectricityTariff, StayPeriod
from app.models.student import Student


class BillingRepository:
    """Data access for Task 11 billing workflows."""

    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    # ------------------------------------------------------------------
    # Related entities
    # ------------------------------------------------------------------

    def get_contract(self, contract_id: Any) -> Contract | None:
        return self.session.get(Contract, contract_id)

    def get_student(self, student_id: Any) -> Student | None:
        return self.session.get(Student, student_id)

    def get_student_by_user_id(self, user_id: Any) -> Student | None:
        return self.session.query(Student).filter(Student.user_id == user_id).first()

    def get_period(self, period_id: Any) -> StayPeriod | None:
        return self.session.get(StayPeriod, period_id)

    def find_overlapping_periods(self, month_start: date, month_end: date) -> list[StayPeriod]:
        return (
            self.session.query(StayPeriod)
            .filter(
                StayPeriod.starts_on <= month_end,
                StayPeriod.ends_on >= month_start,
            )
            .order_by(StayPeriod.starts_on.desc(), StayPeriod.id)
            .all()
        )

    def get_effective_tariff(
        self, stay_period_id: Any, billing_month: date
    ) -> ElectricityTariff | None:
        return (
            self.session.query(ElectricityTariff)
            .filter(
                ElectricityTariff.stay_period_id == stay_period_id,
                ElectricityTariff.effective_month <= billing_month,
            )
            .order_by(ElectricityTariff.effective_month.desc())
            .first()
        )

    def get_room(self, room_id: Any) -> Room | None:
        return self.session.get(Room, room_id)

    def get_room_for_update(self, room_id: Any) -> Room | None:
        return (
            self.session.query(Room)
            .filter(Room.id == room_id)
            .with_for_update()
            .first()
        )

    # ------------------------------------------------------------------
    # Invoices
    # ------------------------------------------------------------------

    def get_invoice(self, invoice_id: Any) -> Invoice | None:
        return self.session.get(Invoice, invoice_id)

    def get_invoice_for_update(self, invoice_id: Any) -> Invoice | None:
        return (
            self.session.query(Invoice)
            .filter(Invoice.id == invoice_id)
            .with_for_update()
            .first()
        )

    def get_electricity_invoice_by_room_month(
        self, room_id: Any, billing_month: date
    ) -> Invoice | None:
        return (
            self.session.query(Invoice)
            .filter(
                Invoice.room_id == room_id,
                Invoice.billing_month == billing_month,
                Invoice.type == "ELECTRICITY",
            )
            .first()
        )

    def list_invoices(
        self,
        *,
        student_id: Any | None = None,
        include_resident_invoice_ids: list[Any] | None = None,
        room_id: Any | None = None,
        contract_id: Any | None = None,
        invoice_type: str | None = None,
        status: str | None = None,
        billing_month: date | None = None,
        overdue_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Invoice], int]:
        query = self.session.query(Invoice)
        if student_id is not None:
            if include_resident_invoice_ids:
                query = query.filter(
                    or_(
                        Invoice.student_id == student_id,
                        Invoice.id.in_(include_resident_invoice_ids),
                    )
                )
            else:
                query = query.filter(Invoice.student_id == student_id)
        if room_id is not None:
            query = query.filter(Invoice.room_id == room_id)
        if contract_id is not None:
            query = query.filter(Invoice.contract_id == contract_id)
        if invoice_type is not None:
            query = query.filter(Invoice.type == invoice_type)
        if status is not None:
            query = query.filter(Invoice.status == status)
        if billing_month is not None:
            query = query.filter(Invoice.billing_month == billing_month)
        if overdue_only:
            query = query.filter(
                Invoice.status == "UNPAID",
                Invoice.due_at < datetime.now(timezone.utc),
            )
        total = query.count()
        items = (
            query.order_by(Invoice.created_at.desc(), Invoice.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total

    def save_invoice(self, invoice: Invoice) -> Invoice:
        self.session.add(invoice)
        return invoice

    # ------------------------------------------------------------------
    # Meter readings
    # ------------------------------------------------------------------

    def get_meter_reading_by_room_month(
        self, room_id: Any, billing_month: date
    ) -> MeterReading | None:
        return (
            self.session.query(MeterReading)
            .filter(
                MeterReading.room_id == room_id,
                MeterReading.billing_month == billing_month,
            )
            .first()
        )

    def get_meter_reading_by_invoice(self, invoice_id: Any) -> MeterReading | None:
        return (
            self.session.query(MeterReading)
            .filter(MeterReading.invoice_id == invoice_id)
            .first()
        )

    def list_meter_readings_for_invoices(
        self, invoice_ids: list[Any]
    ) -> dict[Any, MeterReading]:
        if not invoice_ids:
            return {}
        rows = (
            self.session.query(MeterReading)
            .filter(MeterReading.invoice_id.in_(invoice_ids))
            .all()
        )
        return {row.invoice_id: row for row in rows}

    def list_meter_readings(
        self,
        *,
        room_id: Any | None = None,
        billing_month: date | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[MeterReading], int]:
        query = self.session.query(MeterReading)
        if room_id is not None:
            query = query.filter(MeterReading.room_id == room_id)
        if billing_month is not None:
            query = query.filter(MeterReading.billing_month == billing_month)
        total = query.count()
        items = (
            query.order_by(MeterReading.billing_month.desc(), MeterReading.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total

    def save_meter_reading(self, reading: MeterReading) -> MeterReading:
        self.session.add(reading)
        return reading

    # ------------------------------------------------------------------
    # Room stay overlap & bill residents
    # ------------------------------------------------------------------

    def list_overlapping_room_stays(
        self, room_id: Any, month_start: date, month_end: date
    ) -> list[tuple[Any, RoomStay]]:
        """Return ``(student_id, room_stay)`` rows overlapping ``[month_start, month_end]``.

        Includes ``RESERVED``, ``OCCUPIED``, and ``ENDED`` stays whose half-open
        interval ``[starts_on, ends_on)`` overlaps the billing month.
        Ordered deterministically so deduplication per student prefers ongoing
        stays and the latest start date.
        """
        status_priority = case(
            (RoomStay.status == "OCCUPIED", 0),
            (RoomStay.status == "RESERVED", 1),
            else_=2,
        )
        return (
            self.session.query(Contract.student_id, RoomStay)
            .join(Contract, RoomStay.contract_id == Contract.id)
            .filter(
                RoomStay.room_id == room_id,
                RoomStay.status.in_(("RESERVED", "OCCUPIED", "ENDED")),
                RoomStay.starts_on <= month_end,
                or_(RoomStay.ends_on.is_(None), RoomStay.ends_on > month_start),
            )
            .order_by(status_priority, RoomStay.starts_on.desc(), RoomStay.id)
            .all()
        )

    def save_bill_residents(self, residents: list[BillResident]) -> list[BillResident]:
        self.session.add_all(residents)
        return residents

    def list_bill_residents(self, invoice_id: Any) -> list[BillResident]:
        return (
            self.session.query(BillResident)
            .filter(BillResident.invoice_id == invoice_id)
            .order_by(BillResident.created_at, BillResident.id)
            .all()
        )

    def list_bill_residents_for_invoices(
        self, invoice_ids: list[Any]
    ) -> dict[Any, list[BillResident]]:
        if not invoice_ids:
            return {}
        rows = (
            self.session.query(BillResident)
            .filter(BillResident.invoice_id.in_(invoice_ids))
            .order_by(BillResident.created_at, BillResident.id)
            .all()
        )
        grouped: dict[Any, list[BillResident]] = {}
        for row in rows:
            grouped.setdefault(row.invoice_id, []).append(row)
        return grouped

    def is_student_in_bill_residents(self, invoice_id: Any, student_id: Any) -> bool:
        return (
            self.session.query(BillResident.id)
            .filter(
                BillResident.invoice_id == invoice_id,
                BillResident.student_id == student_id,
            )
            .first()
            is not None
        )

    def list_student_bill_resident_invoice_ids(self, student_id: Any) -> list[Any]:
        rows = (
            self.session.query(BillResident.invoice_id)
            .filter(BillResident.student_id == student_id)
            .all()
        )
        return [row[0] for row in rows]

    # ------------------------------------------------------------------
    # Financial adjustments
    # ------------------------------------------------------------------

    def get_financial_adjustment_for_update(
        self, adjustment_id: Any
    ) -> FinancialAdjustment | None:
        return (
            self.session.query(FinancialAdjustment)
            .filter(FinancialAdjustment.id == adjustment_id)
            .with_for_update()
            .first()
        )
