"""Unit and DB tests for overdue electricity registration restrictions."""

from datetime import date, datetime, timezone
from decimal import Decimal
import uuid

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.history import AuditEvent
from app.models.invoice import BillResident, Invoice
from app.models.payment import RegistrationRestriction
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.payments.restriction_service import RestrictionService
from app.modules.payments.service import PaymentService
from app.security.permissions import ForbiddenError
from app.services.unit_of_work import UnitOfWork


def _seed_overdue_electricity_bill(db_app):
    with db_app.app_context():
        manager = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"mgr-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="MANAGER",
            status="ACTIVE",
        )
        zone = Zone(id=uuid.uuid4(), code=f"Z{uuid.uuid4().hex[:4]}", name="Zone R", gender_designation="MALE")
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
        room = Room(id=uuid.uuid4(), floor_id=floor.id, code="401", capacity=4, operational_status="ACTIVE")
        db.session.add(room)
        db.session.flush()

        def _make_student():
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
                cccd=f"004{uuid.uuid4().int % 10**9:09d}",
                full_name="Res Student",
                date_of_birth=date(2004, 3, 3),
                gender="MALE",
                phone_number="0903334444",
                address="Hanoi",
                faculty="CS",
                class_name="CS01",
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
            db.session.flush()
            return s.id, stay.id

        s1, stay1 = _make_student()
        s2, stay2 = _make_student()
        nonresident, _ = _make_student()

        invoice = Invoice(
            id=uuid.uuid4(),
            room_id=room.id,
            type="ELECTRICITY",
            period_start=date(2026, 9, 1),
            period_end=date(2026, 9, 30),
            billing_month=date(2026, 9, 1),
            amount=Decimal("200000.00"),
            status="UNPAID",
            due_at=datetime(2026, 10, 5, tzinfo=timezone.utc),
        )
        db.session.add(invoice)
        db.session.flush()
        db.session.add_all(
            [
                BillResident(id=uuid.uuid4(), invoice_id=invoice.id, student_id=s1, room_stay_id=stay1),
                BillResident(id=uuid.uuid4(), invoice_id=invoice.id, student_id=s2, room_stay_id=stay2),
            ]
        )
        db.session.commit()
        return {
            "manager_id": str(manager.id),
            "invoice_id": str(invoice.id),
            "s1": str(s1),
            "s2": str(s2),
            "nonresident": str(nonresident),
        }


def test_overdue_electricity_restricts_all_residents_and_payment_alone_does_not_release(db_app):
    ctx = _seed_overdue_electricity_bill(db_app)
    with db_app.app_context():
        manager = {"id": ctx["manager_id"], "role": "MANAGER"}
        with UnitOfWork():
            created = RestrictionService().apply_overdue_electricity_restrictions(
                actor=manager,
                invoice_id=ctx["invoice_id"],
                as_of=datetime(2026, 10, 10, tzinfo=timezone.utc),
            )
        assert len(created) == 2
        affected = {str(r.student_id) for r in db.session.query(RegistrationRestriction).filter_by(status="ACTIVE").all()}
        assert affected == {ctx["s1"], ctx["s2"]}
        assert ctx["nonresident"] not in affected

        # Cannot release while invoice is still unpaid
        with pytest.raises(ValueError, match="paid"):
            with UnitOfWork():
                RestrictionService().release_restrictions_for_invoice(
                    actor=manager,
                    invoice_id=ctx["invoice_id"],
                    reason="Premature release",
                )

        # Paying the invoice does NOT automatically release restrictions
        with UnitOfWork():
            PaymentService().record_payment(
                actor=manager,
                invoice_id=ctx["invoice_id"],
                expected_version=1,
                paid_at=datetime(2026, 10, 12, tzinfo=timezone.utc),
            )
        assert db.session.query(RegistrationRestriction).filter_by(status="ACTIVE").count() == 2

        # Manager explicitly confirms release
        with UnitOfWork():
            released = RestrictionService().release_restrictions_for_invoice(
                actor=manager,
                invoice_id=ctx["invoice_id"],
                reason="Verified electricity payment",
            )
        assert len(released) == 2
        assert db.session.query(RegistrationRestriction).filter_by(status="ACTIVE").count() == 0
        assert db.session.query(RegistrationRestriction).filter_by(status="RELEASED").count() == 2
        assert (
            db.session.query(AuditEvent)
            .filter_by(entity_type="REGISTRATION_RESTRICTION", action="RELEASE")
            .count()
            == 2
        )


def test_release_restrictions_requires_manager_role(db_app):
    ctx = _seed_overdue_electricity_bill(db_app)
    with db_app.app_context():
        with pytest.raises(ForbiddenError):
            with UnitOfWork():
                RestrictionService().release_restrictions_for_invoice(
                    actor={"id": str(uuid.uuid4()), "role": "ADMIN"},
                    invoice_id=ctx["invoice_id"],
                    reason="Admin cannot release",
                )
