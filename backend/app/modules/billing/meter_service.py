"""Monthly room meter readings, electricity invoice generation, and resident snapshots."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from app.extensions import db
from app.models.invoice import BillResident, Invoice, MeterReading
from app.modules.auth.service import ConflictError
from app.modules.billing.calculations import calculate_electricity_amount, month_bounds
from app.modules.billing.repository import BillingRepository
from app.modules.billing.schemas import parse_uuid, validate_meter_reading_payload
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, require_roles
from app.services.audit import record_audit_event
from app.services.versioning import build_snapshot, record_version

_MANAGER_ROLES = {ROLE_ADMIN, ROLE_MANAGER}


class MeterService:
    """Atomically record monthly meter reading, room electricity bill, and residents."""

    def __init__(
        self,
        repo: BillingRepository | None = None,
        session: Any | None = None,
    ) -> None:
        self.session = session if session is not None else db.session
        self.repo = repo if repo is not None else BillingRepository(session=self.session)

    def _resolve_period(
        self,
        *,
        month_start: date,
        month_end: date,
        stay_period_id: Any | None,
    ):
        if stay_period_id is not None:
            period = self.repo.get_period(stay_period_id)
            if period is None:
                raise LookupError("Stay period not found")
            if not (period.starts_on <= month_end and period.ends_on >= month_start):
                raise ConflictError("Billing month is outside the specified stay period")
            return period
        matches = self.repo.find_overlapping_periods(month_start, month_end)
        if not matches:
            raise LookupError("No stay period found for this billing month")
        if len(matches) > 1:
            raise ConflictError(
                "Multiple stay periods overlap this billing month; specify stay_period_id"
            )
        return matches[0]

    def record_meter_reading(
        self,
        *,
        actor: dict[str, Any] | None,
        room_id: Any,
        data: dict[str, Any],
    ) -> tuple[Invoice, MeterReading, list[BillResident]]:
        """Create room-level electricity bill, meter reading, and resident overlap snapshot.

        All writes execute in the caller's transaction (``UnitOfWork``) so any
        error rolls back the invoice, meter reading, resident snapshots, version
        snapshot, and audit events together. No per-person debt records are created.
        """
        verified = require_roles(actor, _MANAGER_ROLES)
        parsed_room_id = parse_uuid(room_id, "room_id")
        values = validate_meter_reading_payload(data)

        room = self.repo.get_room_for_update(parsed_room_id)
        if room is None or room.is_deleted:
            raise LookupError("Room not found")

        month_start, month_end = month_bounds(values["billing_month"])
        if self.repo.get_meter_reading_by_room_month(room.id, month_start) is not None:
            raise ConflictError(
                "A meter reading already exists for this room and billing month"
            )
        if (
            self.repo.get_electricity_invoice_by_room_month(room.id, month_start)
            is not None
        ):
            raise ConflictError(
                "An electricity invoice already exists for this room and billing month"
            )

        period = self._resolve_period(
            month_start=month_start,
            month_end=month_end,
            stay_period_id=values.get("stay_period_id"),
        )
        tariff = self.repo.get_effective_tariff(period.id, month_start)
        if tariff is None:
            raise ConflictError(
                "No electricity tariff is effective for this period and billing month"
            )

        usage_kwh, amount = calculate_electricity_amount(
            values["start_kwh"],
            values["end_kwh"],
            tariff.unit_price,
        )
        reason = values.get("reason") or f"electricity meter reading {month_start.isoformat()}"

        invoice = Invoice(
            id=uuid.uuid4(),
            contract_id=None,
            student_id=None,
            room_id=room.id,
            type="ELECTRICITY",
            period_start=month_start,
            period_end=month_end,
            billing_month=month_start,
            amount=amount,
            status="UNPAID",
            due_at=values["due_at"],
            paid_at=None,
            version_id=1,
        )
        self.repo.save_invoice(invoice)
        self.session.flush()

        reading = MeterReading(
            id=uuid.uuid4(),
            room_id=room.id,
            invoice_id=invoice.id,
            billing_month=month_start,
            start_kwh=values["start_kwh"],
            end_kwh=values["end_kwh"],
            unit_price=tariff.unit_price,
            recorded_by=verified["id"],
        )
        self.repo.save_meter_reading(reading)
        self.session.flush()

        overlapping_stays = self.repo.list_overlapping_room_stays(
            room.id, month_start, month_end
        )
        seen_students: set[Any] = set()
        residents: list[BillResident] = []
        for student_id, room_stay in overlapping_stays:
            if student_id in seen_students:
                continue
            seen_students.add(student_id)
            residents.append(
                BillResident(
                    id=uuid.uuid4(),
                    invoice_id=invoice.id,
                    student_id=student_id,
                    room_stay_id=room_stay.id,
                )
            )
        if residents:
            self.repo.save_bill_residents(residents)
            self.session.flush()

        record_version(
            session=self.session,
            entity_type="INVOICE",
            entity_id=invoice.id,
            version_no=1,
            snapshot=build_snapshot(invoice),
            actor_id=verified["id"],
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CREATE",
            entity_type="INVOICE",
            record_id=invoice.id,
            new_version=1,
            reason=reason,
            change_details={
                "type": "ELECTRICITY",
                "room_id": str(room.id),
                "billing_month": month_start.isoformat(),
                "amount": str(amount),
            },
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="RECORD_METER_READING",
            entity_type="METER_READING",
            record_id=reading.id,
            reason=reason,
            change_details={
                "room_id": str(room.id),
                "invoice_id": str(invoice.id),
                "billing_month": month_start.isoformat(),
                "start_kwh": reading.start_kwh,
                "end_kwh": reading.end_kwh,
                "usage_kwh": usage_kwh,
                "unit_price": str(tariff.unit_price),
                "resident_count": len(residents),
            },
        )
        return invoice, reading, residents

    def list_meter_readings(
        self,
        *,
        actor: dict[str, Any] | None,
        room_id: Any | None = None,
        billing_month: date | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[MeterReading], int]:
        require_roles(actor, _MANAGER_ROLES)
        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("page must be positive and page_size must be between 1 and 100")
        parsed_room_id = parse_uuid(room_id, "room_id") if room_id is not None else None
        return self.repo.list_meter_readings(
            room_id=parsed_room_id,
            billing_month=billing_month,
            page=page,
            page_size=page_size,
        )
