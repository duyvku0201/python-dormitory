import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract
from app.models.facility import Floor, Room, Zone
from app.models.invoice import Invoice
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.auth.service import ConflictError
from app.modules.periods.service import PeriodService
from app.services.unit_of_work import UnitOfWork


def _manager():
    account = UserAccount(
        id=uuid.uuid4(), email_normalized=f"{uuid.uuid4()}@example.com",
        password_hash="hashed", role="MANAGER", status="ACTIVE", is_deleted=False,
    )
    db.session.add(account)
    db.session.flush()
    return account


def _period_data(**overrides):
    today = date.today()
    values = {
        "name": "Fall Term",
        "starts_on": (today - timedelta(days=30)).isoformat(),
        "ends_on": (today + timedelta(days=60)).isoformat(),
        "room_total_price": "1200000.00",
        "water_fee_per_student": "150000.00",
        "status": "OPEN",
    }
    values.update(overrides)
    return values


def test_stay_period_rejects_invalid_date_order_and_negative_rates(db_app):
    with db_app.app_context():
        manager = _manager()
        service = PeriodService(session=db.session)
        with pytest.raises(ValueError, match="ends_on"):
            with UnitOfWork(db.session):
                service.create_period(actor={"id": manager.id, "role": "MANAGER"},
                    data=_period_data(starts_on="2026-12-01", ends_on="2026-12-01"))
        with pytest.raises(ValueError, match="room_total_price"):
            with UnitOfWork(db.session):
                service.create_period(actor={"id": manager.id, "role": "MANAGER"},
                    data=_period_data(room_total_price="-1"))
        assert db.session.query(StayPeriod).count() == 0


def test_registration_can_be_open_for_a_period_already_in_progress():
    today = date.today()
    period = StayPeriod(
        id=uuid.uuid4(), name="Current Term",
        starts_on=today - timedelta(days=30), ends_on=today + timedelta(days=60),
        status="OPEN", room_total_price=Decimal("1200000.00"),
        water_fee_per_student=Decimal("150000.00"),
    )
    assert PeriodService.is_registration_open(period, today)


def test_electricity_tariff_must_start_in_a_future_calendar_month(db_app):
    with db_app.app_context():
        manager = _manager()
        service = PeriodService(session=db.session)
        with UnitOfWork(db.session):
            period = service.create_period(actor={"id": manager.id, "role": "MANAGER"},
                                           data=_period_data())
            period_id = period.id
        today = date.today()
        current_month = today.replace(day=1)
        with pytest.raises(ConflictError, match="next month"):
            with UnitOfWork(db.session):
                service.create_tariff(actor={"id": manager.id, "role": "MANAGER"},
                    period_id=period_id,
                    data={"effective_month": current_month.isoformat(), "unit_price": "3.25"})
        db.session.expire_all()
        assert db.session.get(StayPeriod, period_id) is not None


def test_electricity_tariff_is_unique_per_period_and_month(db_app):
    with db_app.app_context():
        manager = _manager()
        service = PeriodService(session=db.session)
        with UnitOfWork(db.session):
            period = service.create_period(actor={"id": manager.id, "role": "MANAGER"},
                                           data=_period_data())
            period_id = period.id
        today = date.today()
        next_month = date(today.year + (today.month == 12), 1 if today.month == 12 else today.month + 1, 1)
        payload = {"effective_month": next_month.isoformat(), "unit_price": "3.25"}
        with UnitOfWork(db.session):
            tariff = service.create_tariff(actor={"id": manager.id, "role": "MANAGER"},
                                           period_id=period_id, data=payload)
        db.session.expire_all()
        assert service.get_period(actor={"id": manager.id, "role": "MANAGER"}, period_id=period_id) is not None
        with pytest.raises(ConflictError, match="tariff"):
            with UnitOfWork(db.session):
                service.create_tariff(actor={"id": manager.id, "role": "MANAGER"},
                                      period_id=period_id, data=payload)


def test_period_rates_cannot_change_after_invoices_are_issued(db_app):
    with db_app.app_context():
        manager = _manager()
        service = PeriodService(session=db.session)
        with UnitOfWork(db.session):
            period = service.create_period(actor={"id": manager.id, "role": "MANAGER"},
                                           data=_period_data())
            period_id = period.id

        today = date.today()
        student_account = UserAccount(
            id=uuid.uuid4(), email_normalized=f"student-{uuid.uuid4()}@example.com",
            password_hash="hashed", role="STUDENT", status="ACTIVE", is_deleted=False,
        )
        student = Student(
            id=uuid.uuid4(), user_id=student_account.id,
            student_code=f"S-{uuid.uuid4().hex[:8]}",
            cccd=f"{uuid.uuid4().int % 10**16:016d}",
            full_name="Student", date_of_birth=date(2000, 1, 1), gender="FEMALE",
            phone_number="000", address="Test", faculty="Test",
            class_name="Test", academic_year="2026", is_deleted=False,
        )
        db.session.add(student_account)
        db.session.flush()
        db.session.add(student)
        db.session.flush()
        zone = Zone(id=uuid.uuid4(), code=f"Z-{uuid.uuid4().hex[:6]}",
                    name="Zone", status="ACTIVE", is_deleted=False)
        db.session.add(zone)
        db.session.flush()
        floor = Floor(id=uuid.uuid4(), zone_id=zone.id, code="1",
                      name="Floor", status="ACTIVE", is_deleted=False)
        db.session.add(floor)
        db.session.flush()
        room = Room(id=uuid.uuid4(), floor_id=floor.id, code="101", capacity=4,
                    operational_status="ACTIVE", version_id=1, is_deleted=False)
        db.session.add(room)
        db.session.flush()
        application = Application(
            id=uuid.uuid4(), student_id=student.id, stay_period_id=period_id,
            desired_capacity=4, status="APPROVED", version_id=1,
        )
        db.session.add(application)
        db.session.flush()
        contract = Contract(
            id=uuid.uuid4(), application_id=application.id, student_id=student.id,
            stay_period_id=period_id, current_room_id=room.id,
            status="PENDING_PAYMENT", starts_on=today,
            ends_on=period.ends_on, version_id=1,
        )
        db.session.add(contract)
        db.session.flush()
        invoice = Invoice(
            id=uuid.uuid4(), contract_id=contract.id, student_id=student.id,
            type="RENT", period_start=period.starts_on, period_end=period.ends_on,
            amount=Decimal("300000.00"), status="UNPAID",
            due_at=datetime.now(timezone.utc) + timedelta(days=7), version_id=1,
        )
        db.session.add(invoice)
        db.session.flush()
        db.session.expire_all()
        persisted_student = db.session.get(Student, student.id)
        persisted_period = db.session.get(StayPeriod, period_id)
        persisted_floor = db.session.get(Floor, floor.id)
        persisted_room = db.session.get(Room, room.id)
        persisted_application = db.session.get(Application, application.id)
        persisted_contract = db.session.get(Contract, contract.id)
        persisted_invoice = db.session.get(Invoice, invoice.id)
        assert persisted_student is not None
        assert persisted_period is not None
        assert persisted_floor is not None
        assert persisted_room is not None
        assert persisted_application is not None
        assert persisted_contract is not None
        assert persisted_invoice is not None
        assert persisted_floor.zone_id == zone.id
        assert persisted_room.floor_id == persisted_floor.id
        assert persisted_student.user_id == student_account.id
        assert persisted_application.student_id == persisted_student.id
        assert persisted_application.stay_period_id == persisted_period.id
        assert persisted_contract.application_id == persisted_application.id
        assert persisted_contract.student_id == persisted_student.id
        assert persisted_contract.current_room_id == persisted_room.id
        assert persisted_invoice.contract_id == persisted_contract.id
        db.session.commit()

        with pytest.raises(ConflictError, match="invoices have been issued"):
            with UnitOfWork(db.session):
                service.update_period(actor={"id": manager.id, "role": "MANAGER"},
                    period_id=period_id, data={"room_total_price": "1500000.00"},
                    reason="Rate review")
        db.session.expire_all()
        persisted = db.session.get(StayPeriod, period_id)
        assert persisted.room_total_price == Decimal("1200000.00")
        assert db.session.get(Invoice, invoice.id).amount == Decimal("300000.00")


def test_period_update_requires_an_audit_reason(db_app):
    with db_app.app_context():
        manager = _manager()
        service = PeriodService(session=db.session)
        with UnitOfWork(db.session):
            period = service.create_period(actor={"id": manager.id, "role": "MANAGER"},
                                           data=_period_data(status="DRAFT"))
            period_id = period.id
        with pytest.raises(ValueError, match="reason"):
            service.update_period(actor={"id": manager.id, "role": "MANAGER"},
                period_id=period_id, data={"name": "Revised term"})
