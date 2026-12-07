"""Unit and DB tests for room electricity meter readings and bill resident capture."""

from datetime import date, datetime, timezone
from decimal import Decimal
import uuid

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.invoice import BillResident, Invoice, MeterReading
from app.models.period import ElectricityTariff, StayPeriod
from app.models.student import Student
from app.modules.billing.calculations import calculate_electricity_amount, normalize_billing_month
from app.modules.billing.meter_service import MeterService
from app.services.unit_of_work import UnitOfWork


def _seed_room_with_residents(db_app):
    with db_app.app_context():
        manager = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"mgr-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="MANAGER",
            status="ACTIVE",
        )
        zone = Zone(id=uuid.uuid4(), code=f"Z{uuid.uuid4().hex[:4]}", name="Zone E", gender_designation="MALE")
        db.session.add_all([manager, zone])
        db.session.flush()

        floor = Floor(id=uuid.uuid4(), zone_id=zone.id, code="F1", name="Floor 1")
        period = StayPeriod(
            id=uuid.uuid4(),
            name="2026-S1",
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 12, 31),
            status="OPEN",
            room_total_price=Decimal("4000000.00"),
            water_fee_per_student=Decimal("100000.00"),
            created_by=manager.id,
        )
        db.session.add_all([floor, period])
        db.session.flush()

        room = Room(id=uuid.uuid4(), floor_id=floor.id, code="201", capacity=4, operational_status="ACTIVE")
        other_room = Room(id=uuid.uuid4(), floor_id=floor.id, code="202", capacity=4, operational_status="ACTIVE")
        tariff_sep = ElectricityTariff(
            id=uuid.uuid4(),
            stay_period_id=period.id,
            unit_price=Decimal("3500.00"),
            effective_month=date(2026, 9, 1),
            created_by=manager.id,
        )
        tariff_oct = ElectricityTariff(
            id=uuid.uuid4(),
            stay_period_id=period.id,
            unit_price=Decimal("4000.00"),
            effective_month=date(2026, 10, 1),
            created_by=manager.id,
        )
        db.session.add_all([room, other_room, tariff_sep, tariff_oct])
        db.session.flush()

        def _add_resident(target_room, stay_status, start_d, end_d=None):
            u = UserAccount(
                id=uuid.uuid4(),
                email_normalized=f"stu-{uuid.uuid4().hex[:6]}@example.test",
                password_hash="hash",
                role="STUDENT",
                status="ACTIVE",
            )
            db.session.add(u)
            db.session.flush()
            s = Student(
                id=uuid.uuid4(),
                user_id=u.id,
                student_code=f"SV{uuid.uuid4().hex[:6]}",
                cccd=f"002{uuid.uuid4().int % 10**9:09d}",
                full_name="Resident",
                date_of_birth=date(2004, 1, 1),
                gender="MALE",
                phone_number="0900000000",
                address="Hanoi",
                faculty="IT",
                class_name="IT01",
                academic_year="2024",
            )
            db.session.add(s)
            db.session.flush()
            app = Application(
                id=uuid.uuid4(),
                student_id=s.id,
                stay_period_id=period.id,
                desired_capacity=4,
                status="APPROVED",
                reviewed_by=manager.id,
                reviewed_at=datetime(2026, 9, 1, tzinfo=timezone.utc),
            )
            db.session.add(app)
            db.session.flush()
            contract = Contract(
                id=uuid.uuid4(),
                application_id=app.id,
                student_id=s.id,
                stay_period_id=period.id,
                current_room_id=target_room.id,
                status="ACTIVE" if stay_status != "RESERVED" else "PENDING_PAYMENT",
                starts_on=start_d,
                ends_on=date(2026, 12, 31),
            )
            db.session.add(contract)
            db.session.flush()
            stay = RoomStay(
                id=uuid.uuid4(),
                contract_id=contract.id,
                room_id=target_room.id,
                status=stay_status,
                starts_on=start_d,
                ends_on=end_d,
                created_by=manager.id,
            )
            db.session.add(stay)
            db.session.flush()
            return str(s.id)

        occupied_id = _add_resident(room, "OCCUPIED", date(2026, 9, 1))
        reserved_id = _add_resident(room, "RESERVED", date(2026, 9, 15))
        ended_before_oct_id = _add_resident(room, "ENDED", date(2026, 9, 1), date(2026, 9, 25))
        other_room_id = _add_resident(other_room, "OCCUPIED", date(2026, 9, 1))

        db.session.commit()
        return {
            "manager_id": str(manager.id),
            "room_id": str(room.id),
            "period_id": str(period.id),
            "occupied_id": occupied_id,
            "reserved_id": reserved_id,
            "ended_before_oct_id": ended_before_oct_id,
            "other_room_id": other_room_id,
        }


def test_electricity_calculation_and_month_normalization():
    assert calculate_electricity_amount(100, 150, Decimal("3500.00")) == Decimal("175000.00")
    assert calculate_electricity_amount(100, 100, Decimal("3500.00")) == Decimal("0.00")
    assert normalize_billing_month(date(2026, 10, 19)) == date(2026, 10, 1)
    with pytest.raises(ValueError):
        calculate_electricity_amount(200, 150, Decimal("3500.00"))


def test_record_meter_reading_creates_room_invoice_and_overlapping_residents(db_app):
    ctx = _seed_room_with_residents(db_app)
    with db_app.app_context():
        actor = {"id": ctx["manager_id"], "role": "MANAGER"}
        with UnitOfWork():
            reading, invoice = MeterService().record_meter_reading(
                actor=actor,
                room_id=ctx["room_id"],
                stay_period_id=ctx["period_id"],
                billing_month=date(2026, 10, 15),
                start_kwh=100,
                end_kwh=125,
                due_at=datetime(2026, 11, 5, tzinfo=timezone.utc),
            )
            reading_id, invoice_id = reading.id, invoice.id

        saved_inv = db.session.get(Invoice, invoice_id)
        saved_reading = db.session.get(MeterReading, reading_id)
        assert saved_inv.type == "ELECTRICITY"
        assert saved_inv.student_id is None
        assert str(saved_inv.room_id) == ctx["room_id"]
        assert saved_inv.billing_month == date(2026, 10, 1)
        assert saved_inv.amount == Decimal("100000.00")  # 25 kWh * 4000 (Oct tariff)
        assert saved_reading.unit_price == Decimal("4000.00")

        residents = {
            str(r.student_id)
            for r in db.session.query(BillResident).filter_by(invoice_id=invoice_id).all()
        }
        assert residents == {ctx["occupied_id"], ctx["reserved_id"]}
        assert ctx["ended_before_oct_id"] not in residents
        assert ctx["other_room_id"] not in residents


def test_duplicate_meter_reading_for_same_room_and_month_is_rejected(db_app):
    ctx = _seed_room_with_residents(db_app)
    with db_app.app_context():
        actor = {"id": ctx["manager_id"], "role": "MANAGER"}
        with UnitOfWork():
            MeterService().record_meter_reading(
                actor=actor,
                room_id=ctx["room_id"],
                stay_period_id=ctx["period_id"],
                billing_month=date(2026, 9, 1),
                start_kwh=0,
                end_kwh=10,
                due_at=datetime(2026, 10, 5, tzinfo=timezone.utc),
            )

        with pytest.raises(Exception):
            with UnitOfWork():
                MeterService().record_meter_reading(
                    actor=actor,
                    room_id=ctx["room_id"],
                    stay_period_id=ctx["period_id"],
                    billing_month=date(2026, 9, 1),
                    start_kwh=10,
                    end_kwh=20,
                    due_at=datetime(2026, 10, 5, tzinfo=timezone.utc),
                )


def test_zero_usage_meter_reading_creates_zero_amount_invoice(db_app):
    ctx = _seed_room_with_residents(db_app)
    with db_app.app_context():
        actor = {"id": ctx["manager_id"], "role": "MANAGER"}
        with UnitOfWork():
            _, invoice = MeterService().record_meter_reading(
                actor=actor,
                room_id=ctx["room_id"],
                stay_period_id=ctx["period_id"],
                billing_month=date(2026, 9, 1),
                start_kwh=50,
                end_kwh=50,
                due_at=datetime(2026, 10, 5, tzinfo=timezone.utc),
            )
        assert invoice.amount == Decimal("0.00")
