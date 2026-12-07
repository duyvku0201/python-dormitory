"""Unit and DB tests for full manual payments and financial adjustment settlement."""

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
from app.models.payment import FinancialAdjustment, PaymentEvent
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.payments.service import PaymentService
from app.security.permissions import ForbiddenError
from app.services.unit_of_work import OptimisticLockError, UnitOfWork


def _seed_pending_payment(db_app):
    with db_app.app_context():
        admin = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"adm-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="ADMIN",
            status="ACTIVE",
        )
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
        zone = Zone(id=uuid.uuid4(), code=f"Z{uuid.uuid4().hex[:4]}", name="Zone P", gender_designation="MALE")
        db.session.add_all([admin, manager, student_user, zone])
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
        student = Student(
            id=uuid.uuid4(),
            user_id=student_user.id,
            student_code=f"SV{uuid.uuid4().hex[:6]}",
            cccd=f"003{uuid.uuid4().int % 10**9:09d}",
            full_name="Pay Student",
            date_of_birth=date(2004, 2, 2),
            gender="MALE",
            phone_number="0901112222",
            address="Hanoi",
            faculty="CS",
            class_name="CS01",
            academic_year="2024",
        )
        db.session.add_all([floor, period, student])
        db.session.flush()

        room = Room(id=uuid.uuid4(), floor_id=floor.id, code="301", capacity=4, operational_status="ACTIVE")
        application = Application(
            id=uuid.uuid4(),
            student_id=student.id,
            stay_period_id=period.id,
            desired_capacity=4,
            status="APPROVED",
            reviewed_by=manager.id,
            reviewed_at=datetime(2026, 9, 1, tzinfo=timezone.utc),
        )
        db.session.add_all([room, application])
        db.session.flush()

        contract = Contract(
            id=uuid.uuid4(),
            application_id=application.id,
            student_id=student.id,
            stay_period_id=period.id,
            current_room_id=room.id,
            status="PENDING_PAYMENT",
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 12, 31),
        )
        db.session.add(contract)
        db.session.flush()

        stay = RoomStay(
            id=uuid.uuid4(),
            contract_id=contract.id,
            room_id=room.id,
            status="RESERVED",
            starts_on=date(2026, 9, 1),
            created_by=manager.id,
        )
        invoice = Invoice(
            id=uuid.uuid4(),
            contract_id=contract.id,
            student_id=student.id,
            type="ROOM_RENT",
            period_start=date(2026, 9, 1),
            period_end=date(2026, 12, 31),
            amount=Decimal("1000000.00"),
            status="UNPAID",
            due_at=datetime(2026, 9, 10, tzinfo=timezone.utc),
        )
        db.session.add_all([stay, invoice])
        db.session.commit()
        return {
            "admin_id": str(admin.id),
            "manager_id": str(manager.id),
            "student_user_id": str(student_user.id),
            "student_id": str(student.id),
            "contract_id": str(contract.id),
            "stay_id": str(stay.id),
            "invoice_id": str(invoice.id),
        }


def test_only_manager_can_record_payment(db_app):
    ctx = _seed_pending_payment(db_app)
    with db_app.app_context():
        paid_at = datetime(2026, 9, 5, 10, 0, tzinfo=timezone.utc)
        for bad_actor in (
            {"id": ctx["admin_id"], "role": "ADMIN"},
            {"id": ctx["student_user_id"], "role": "STUDENT"},
        ):
            with pytest.raises(ForbiddenError):
                with UnitOfWork():
                    PaymentService().record_payment(
                        actor=bad_actor,
                        invoice_id=ctx["invoice_id"],
                        expected_version=1,
                        paid_at=paid_at,
                    )


def test_record_full_payment_activates_contract_and_creates_event_atomically(db_app):
    ctx = _seed_pending_payment(db_app)
    with db_app.app_context():
        paid_at = datetime(2026, 9, 5, 10, 0, tzinfo=timezone.utc)
        actor = {"id": ctx["manager_id"], "role": "MANAGER"}
        with UnitOfWork():
            event, invoice = PaymentService().record_payment(
                actor=actor,
                invoice_id=ctx["invoice_id"],
                expected_version=1,
                paid_at=paid_at,
            )
            event_id = event.id

        saved_inv = db.session.get(Invoice, uuid.UUID(ctx["invoice_id"]))
        saved_event = db.session.get(PaymentEvent, event_id)
        saved_contract = db.session.get(Contract, uuid.UUID(ctx["contract_id"]))
        saved_stay = db.session.get(RoomStay, uuid.UUID(ctx["stay_id"]))

        assert saved_inv.status == "PAID"
        assert saved_inv.paid_at == paid_at
        assert saved_inv.version_id == 2
        assert saved_event.amount == Decimal("1000000.00")
        assert saved_event.paid_at == paid_at
        assert saved_contract.status == "ACTIVE"
        assert saved_stay.status == "OCCUPIED"
        assert db.session.query(EntityVersion).filter_by(entity_type="INVOICE", entity_id=saved_inv.id).count() == 1
        assert db.session.query(AuditEvent).filter_by(entity_type="PAYMENT", record_id=event_id).count() == 1


def test_duplicate_payment_and_stale_version_are_rejected(db_app):
    ctx = _seed_pending_payment(db_app)
    with db_app.app_context():
        paid_at = datetime(2026, 9, 5, 10, 0, tzinfo=timezone.utc)
        actor = {"id": ctx["manager_id"], "role": "MANAGER"}

        with pytest.raises(OptimisticLockError):
            with UnitOfWork():
                PaymentService().record_payment(
                    actor=actor,
                    invoice_id=ctx["invoice_id"],
                    expected_version=99,
                    paid_at=paid_at,
                )

        with UnitOfWork():
            PaymentService().record_payment(
                actor=actor,
                invoice_id=ctx["invoice_id"],
                expected_version=1,
                paid_at=paid_at,
            )

        with pytest.raises(ValueError, match="already paid"):
            with UnitOfWork():
                PaymentService().record_payment(
                    actor=actor,
                    invoice_id=ctx["invoice_id"],
                    expected_version=2,
                    paid_at=paid_at,
                )


def test_settle_financial_adjustment_requires_manager(db_app):
    ctx = _seed_pending_payment(db_app)
    with db_app.app_context():
        manager = {"id": ctx["manager_id"], "role": "MANAGER"}
        admin = {"id": ctx["admin_id"], "role": "ADMIN"}
        with UnitOfWork():
            adj = PaymentService().create_contract_adjustment(
                actor=admin,
                contract_id=ctx["contract_id"],
                kind="CHARGE",
                amount=Decimal("25000.00"),
                reason="Key replacement",
            )
            adj_id = adj.id

        with pytest.raises(ForbiddenError):
            with UnitOfWork():
                PaymentService().settle_adjustment(
                    actor=admin,
                    adjustment_id=adj_id,
                    settled_at=datetime(2026, 9, 10, tzinfo=timezone.utc),
                )

        with UnitOfWork():
            settled = PaymentService().settle_adjustment(
                actor=manager,
                adjustment_id=adj_id,
                settled_at=datetime(2026, 9, 10, tzinfo=timezone.utc),
            )
        assert settled.status == "SETTLED"
        assert str(settled.settled_by) == ctx["manager_id"]
        assert db.session.get(FinancialAdjustment, adj_id).status == "SETTLED"
