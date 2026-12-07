"""Unit and DB tests for invoice calculations, creation, voiding, and adjustments."""

from datetime import date, datetime, timezone
from decimal import Decimal
import uuid

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.history import AuditEvent, EntityVersion
from app.models.invoice import Invoice
from app.models.payment import FinancialAdjustment
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.billing.calculations import calculate_rent_per_student, round_money
from app.modules.billing.invoice_service import InvoiceService
from app.services.unit_of_work import OptimisticLockError, UnitOfWork


def _seed_context(db_app):
    with db_app.app_context():
        manager = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"mgr-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="MANAGER",
            status="ACTIVE",
        )
        student_user = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"stu-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="STUDENT",
            status="ACTIVE",
        )
        db.session.add_all([manager, student_user])
        db.session.flush()

        student = Student(
            id=uuid.uuid4(),
            user_id=student_user.id,
            student_code=f"SV{uuid.uuid4().hex[:6]}",
            cccd=f"001{uuid.uuid4().int % 10**9:09d}",
            full_name="Test Student",
            date_of_birth=date(2004, 5, 1),
            gender="MALE",
            phone_number="0901234567",
            address="Hanoi",
            faculty="CS",
            class_name="CS01",
            academic_year="2024",
        )
        zone = Zone(id=uuid.uuid4(), code=f"Z{uuid.uuid4().hex[:4]}", name="Zone A", gender_designation="MALE")
        db.session.add_all([student, zone])
        db.session.flush()

        floor = Floor(id=uuid.uuid4(), zone_id=zone.id, code="F1", name="Floor 1")
        db.session.add(floor)
        db.session.flush()

        room = Room(id=uuid.uuid4(), floor_id=floor.id, code="101", capacity=6, operational_status="ACTIVE")
        period = StayPeriod(
            id=uuid.uuid4(),
            name="2026-S1",
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 12, 31),
            status="OPEN",
            room_total_price=Decimal("6000000.00"),
            water_fee_per_student=Decimal("100000.00"),
            created_by=manager.id,
        )
        db.session.add_all([room, period])
        db.session.flush()

        application = Application(
            id=uuid.uuid4(),
            student_id=student.id,
            stay_period_id=period.id,
            desired_capacity=6,
            status="APPROVED",
            reviewed_by=manager.id,
            reviewed_at=datetime(2026, 9, 1, tzinfo=timezone.utc),
        )
        db.session.add(application)
        db.session.flush()

        contract = Contract(
            id=uuid.uuid4(),
            application_id=application.id,
            student_id=student.id,
            stay_period_id=period.id,
            current_room_id=room.id,
            status="ACTIVE",
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 12, 31),
        )
        db.session.add(contract)
        db.session.flush()

        stay = RoomStay(
            id=uuid.uuid4(),
            contract_id=contract.id,
            room_id=room.id,
            status="OCCUPIED",
            starts_on=date(2026, 9, 1),
            created_by=manager.id,
        )
        db.session.add(stay)
        db.session.commit()
        return {
            "manager_id": str(manager.id),
            "student_user_id": str(student_user.id),
            "student_id": str(student.id),
            "room_id": str(room.id),
            "period_id": str(period.id),
            "contract_id": str(contract.id),
        }


def test_calculate_rent_per_student_rounds_half_up():
    assert calculate_rent_per_student(Decimal("6000000.00"), 6) == Decimal("1000000.00")
    assert calculate_rent_per_student(Decimal("1000000.00"), 6) == Decimal("166666.67")
    assert round_money(Decimal("10.005")) == Decimal("10.01")


def test_calculate_rent_per_student_rejects_invalid_capacity():
    with pytest.raises(ValueError):
        calculate_rent_per_student(Decimal("1000.00"), 0)
    with pytest.raises(ValueError):
        calculate_rent_per_student(Decimal("-1.00"), 4)


def test_manager_can_create_student_invoice_with_snapshot_and_audit(db_app):
    ctx = _seed_context(db_app)
    with db_app.app_context():
        actor = {"id": ctx["manager_id"], "role": "MANAGER"}
        with UnitOfWork():
            inv = InvoiceService().create_invoice(
                actor=actor,
                contract_id=ctx["contract_id"],
                student_id=ctx["student_id"],
                invoice_type="ROOM_RENT",
                period_start=date(2026, 9, 1),
                period_end=date(2026, 12, 31),
                amount=Decimal("1000000.00"),
                due_at=datetime(2026, 9, 10, tzinfo=timezone.utc),
                reason="Initial room rent",
            )
            inv_id = inv.id

        saved = db.session.get(Invoice, inv_id)
        assert saved is not None
        assert saved.amount == Decimal("1000000.00")
        assert saved.status == "UNPAID"
        assert saved.room_id is None
        assert db.session.query(EntityVersion).filter_by(entity_type="INVOICE", entity_id=inv_id).count() == 1
        assert db.session.query(AuditEvent).filter_by(entity_type="INVOICE", record_id=inv_id, action="CREATE").count() == 1


def test_void_invoice_bumps_version_and_records_snapshot(db_app):
    ctx = _seed_context(db_app)
    with db_app.app_context():
        actor = {"id": ctx["manager_id"], "role": "MANAGER"}
        with UnitOfWork():
            inv = InvoiceService().create_invoice(
                actor=actor,
                contract_id=ctx["contract_id"],
                student_id=ctx["student_id"],
                invoice_type="WATER",
                period_start=date(2026, 9, 1),
                period_end=date(2026, 12, 31),
                amount=Decimal("100000.00"),
                due_at=datetime(2026, 9, 10, tzinfo=timezone.utc),
                reason="Water fee",
            )
            inv_id = inv.id

        with pytest.raises(OptimisticLockError):
            with UnitOfWork():
                InvoiceService().void_invoice(
                    actor=actor,
                    invoice_id=inv_id,
                    expected_version=99,
                    reason="Stale version test",
                )

        with UnitOfWork():
            updated = InvoiceService().void_invoice(
                actor=actor,
                invoice_id=inv_id,
                expected_version=1,
                reason="Issued in error",
            )
        assert updated.status == "VOID"
        assert updated.version_id == 2
        assert db.session.query(EntityVersion).filter_by(entity_type="INVOICE", entity_id=inv_id).count() == 2


def test_void_paid_invoice_is_rejected(db_app):
    ctx = _seed_context(db_app)
    with db_app.app_context():
        inv = Invoice(
            id=uuid.uuid4(),
            contract_id=uuid.UUID(ctx["contract_id"]),
            student_id=uuid.UUID(ctx["student_id"]),
            type="WATER",
            period_start=date(2026, 9, 1),
            period_end=date(2026, 12, 31),
            amount=Decimal("100000.00"),
            status="PAID",
            due_at=datetime(2026, 9, 10, tzinfo=timezone.utc),
            paid_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
        )
        db.session.add(inv)
        db.session.commit()

        actor = {"id": ctx["manager_id"], "role": "MANAGER"}
        with pytest.raises(ValueError, match="paid"):
            with UnitOfWork():
                InvoiceService().void_invoice(
                    actor=actor,
                    invoice_id=inv.id,
                    expected_version=1,
                    reason="Cannot void paid",
                )


def test_adjust_invoice_creates_financial_adjustment(db_app):
    ctx = _seed_context(db_app)
    with db_app.app_context():
        actor = {"id": ctx["manager_id"], "role": "MANAGER"}
        with UnitOfWork():
            inv = InvoiceService().create_invoice(
                actor=actor,
                contract_id=ctx["contract_id"],
                student_id=ctx["student_id"],
                invoice_type="ROOM_RENT",
                period_start=date(2026, 9, 1),
                period_end=date(2026, 12, 31),
                amount=Decimal("1000000.00"),
                due_at=datetime(2026, 9, 10, tzinfo=timezone.utc),
                reason="Initial rent",
            )
            inv_id = inv.id

        with UnitOfWork():
            adj = InvoiceService().adjust_invoice(
                actor=actor,
                invoice_id=inv_id,
                kind="CHARGE",
                amount=Decimal("50000.00"),
                reason="Late administrative fee",
            )
        assert adj is not None
        assert db.session.query(FinancialAdjustment).filter_by(invoice_id=inv_id).count() == 1
