"""Monthly room meter readings, electricity invoice generation, and resident capture."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any
import uuid

from app.extensions import db
from app.models.facility import Room
from app.models.invoice import BillResident, Invoice, MeterReading
from app.modules.billing.calculations import (
    calculate_electricity_amount,
    month_date_range,
    normalize_billing_month,
)
from app.modules.billing.repository import BillingRepository, _to_uuid
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, require_roles
from app.services.audit import record_audit_event
from app.services.versioning import build_snapshot, record_version


class MeterService:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session
        self.repository = BillingRepository(self.session)

    def record_meter_reading(
        self,
        *,
        actor: dict[str, Any] | None,
        room_id: Any,
        stay_period_id: Any,
        billing_month: date,
        start_kwh: int,
        end_kwh: int,
        due_at: datetime,
    ) -> tuple[MeterReading, Invoice]:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        rid = _to_uuid(room_id, "room_id")
        room = self.session.get(Room, rid)
        if room is None or room.is_deleted:
            raise LookupError("Room not found")

        normalized_month = normalize_billing_month(billing_month)
        existing = self.repository.get_meter_reading_for_room_month(rid, normalized_month)
        if existing is not None:
            raise ValueError("Electricity meter reading already exists for this room and month")

        tariff = self.repository.get_effective_tariff(stay_period_id, normalized_month)
        if tariff is None:
            raise ValueError("No effective electricity tariff found for this period and month")

        amount = calculate_electricity_amount(start_kwh, end_kwh, tariff.unit_price)
        period_start, period_end = month_date_range(normalized_month)
        due_value = due_at if due_at.tzinfo else due_at.replace(tzinfo=timezone.utc)

        invoice = Invoice(
            id=uuid.uuid4(),
            contract_id=None,
            student_id=None,
            room_id=rid,
            type="ELECTRICITY",
            period_start=period_start,
            period_end=period_end,
            billing_month=normalized_month,
            amount=amount,
            status="UNPAID",
            due_at=due_value,
            version_id=1,
        )
        self.session.add(invoice)
        self.session.flush()

        reading = MeterReading(
            id=uuid.uuid4(),
            room_id=rid,
            invoice_id=invoice.id,
            billing_month=normalized_month,
            start_kwh=start_kwh,
            end_kwh=end_kwh,
            unit_price=tariff.unit_price,
            recorded_by=verified["id"],
        )
        self.session.add(reading)

        overlapping_stays = self.repository.get_overlapping_stays(rid, period_start, period_end)
        seen_students: set[uuid.UUID] = set()
        for stay, contract in overlapping_stays:
            if contract.student_id in seen_students:
                continue
            seen_students.add(contract.student_id)
            self.session.add(
                BillResident(
                    id=uuid.uuid4(),
                    invoice_id=invoice.id,
                    student_id=contract.student_id,
                    room_stay_id=stay.id,
                )
            )

        self.session.flush()

        record_version(
            session=self.session,
            entity_type="INVOICE",
            entity_id=invoice.id,
            version_no=1,
            snapshot=build_snapshot(invoice),
            actor_id=verified["id"],
            reason=f"Monthly electricity meter reading {normalized_month.isoformat()}",
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="RECORD_METER",
            entity_type="METER_READING",
            record_id=reading.id,
            reason=f"Room electricity {normalized_month.isoformat()}",
            change_details={
                "room_id": str(rid),
                "invoice_id": str(invoice.id),
                "start_kwh": start_kwh,
                "end_kwh": end_kwh,
                "unit_price": str(tariff.unit_price),
                "amount": str(amount),
                "resident_count": len(seen_students),
            },
        )
        return reading, invoice

    def list_meter_readings(
        self,
        *,
        actor: dict[str, Any] | None,
        room_id: Any,
        page: int | None = None,
        page_size: int = 20,
    ) -> list[MeterReading] | tuple[list[MeterReading], int]:
        require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        if page is None:
            return self.repository.list_meter_readings_for_room(room_id)
        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("page must be positive and page_size must be between 1 and 100")
        return self.repository.list_meter_readings_for_room(room_id, page=page, page_size=page_size)
