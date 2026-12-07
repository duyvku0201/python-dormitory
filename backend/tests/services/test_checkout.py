import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.history import AuditEvent
from app.models.invoice import Invoice, MeterReading
from app.models.period import StayPeriod
from app.models.payment import FinancialAdjustment
from app.models.student import Student
from app.modules.auth.service import ConflictError
from app.modules.contracts.checkout_service import CheckoutService
from app.modules.contracts.repository import ContractRepository
from app.security.permissions import ForbiddenError


@pytest.fixture
def session(db_app):
    with db_app.app_context():
        yield db.session
        db.session.rollback()
        db.session.remove()


def _seed_contract(session):
    today = date.today()
    manager_id, student_user_id, student_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    zone_id, floor_id, room_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    period_id, contract_id, application_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    starts_on, ends_on = today - timedelta(days=10), today + timedelta(days=20)
    manager = UserAccount(
        id=manager_id,
        email_normalized=f"{manager_id}@example.test",
        password_hash="test-hash",
        role="MANAGER",
        status="ACTIVE",
    )
    student_user = UserAccount(
        id=student_user_id,
        email_normalized=f"{student_user_id}@example.test",
        password_hash="test-hash",
        role="STUDENT",
        status="ACTIVE",
    )
    zone = Zone(id=zone_id, code=f"Z-{zone_id.hex[:8]}", name="Test zone", status="ACTIVE")
    floor = Floor(
        id=floor_id,
        zone_id=zone_id,
        code="1",
        name="Test floor",
        status="ACTIVE",
    )
    room = Room(
        id=room_id,
        floor_id=floor_id,
        code=f"R-{room_id.hex[:8]}",
        capacity=4,
        operational_status="ACTIVE",
        version_id=1,
    )
    student = Student(
        id=student_id,
        user_id=student_user_id,
        student_code=f"S-{student_id.hex[:8]}",
        cccd=student_id.hex[:12],
        full_name="Test Student",
        date_of_birth=date(2000, 1, 1),
        gender="FEMALE",
        phone_number="000",
        address="Test address",
        faculty="Test faculty",
        class_name="Test class",
        academic_year="2026",
    )
    period = StayPeriod(
        id=period_id,
        name=f"Test period {period_id.hex[:8]}",
        starts_on=starts_on,
        ends_on=ends_on,
        status="OPEN",
        room_total_price=Decimal("1200.00"),
        water_fee_per_student=Decimal("90.00"),
        created_by=manager_id,
    )
    contract = Contract(
        id=contract_id,
        application_id=application_id,
        student_id=student_id,
        stay_period_id=period_id,
        current_room_id=room_id,
        status="ACTIVE",
        starts_on=starts_on,
        ends_on=ends_on,
        version_id=1,
    )
    room_stay = RoomStay(
        id=uuid.uuid4(),
        contract_id=contract_id,
        room_id=room_id,
        status="OCCUPIED",
        starts_on=starts_on,
        ends_on=None,
        created_by=manager_id,
    )
    application = Application(
        id=application_id,
        student_id=student_id,
        stay_period_id=period_id,
        desired_capacity=4,
        status="APPROVED",
    )
    session.add_all([manager, student_user, zone])
    session.flush()
    session.add_all([floor, student, period])
    session.flush()
    session.add(room)
    session.flush()
    session.add(application)
    session.flush()
    session.add(contract)
    session.flush()
    session.add(room_stay)
    session.flush()
    rent = Invoice(
        id=uuid.uuid4(),
        contract_id=contract_id,
        student_id=student_id,
        room_id=None,
        type="RENT",
        period_start=starts_on,
        period_end=ends_on,
        billing_month=None,
        amount=Decimal("300.00"),
        status="PAID",
        due_at=datetime.now(timezone.utc),
        paid_at=datetime.now(timezone.utc),
        version_id=1,
    )
    water = Invoice(
        id=uuid.uuid4(),
        contract_id=contract_id,
        student_id=student_id,
        room_id=None,
        type="WATER",
        period_start=starts_on,
        period_end=ends_on,
        billing_month=None,
        amount=Decimal("90.00"),
        status="UNPAID",
        due_at=datetime.now(timezone.utc),
        paid_at=None,
        version_id=1,
    )
    session.add_all([rent, water])
    session.commit()
    return (
        manager_id,
        student_user_id,
        contract_id,
        room_stay.id,
        room_id,
        period_id,
        starts_on,
        ends_on,
    )


def _service(session):
    return CheckoutService(repo=ContractRepository(session=session), session=session)


def _add_meter_reading(
    session,
    manager_id,
    contract_id,
    room_id,
    starts_on,
    ends_on,
    month,
    start,
    end,
):
    invoice = Invoice(
        id=uuid.uuid4(),
        contract_id=contract_id,
        student_id=None,
        room_id=room_id,
        type="ELECTRICITY",
        period_start=starts_on,
        period_end=ends_on,
        billing_month=month,
        amount=Decimal("0.00"),
        status="UNPAID",
        due_at=datetime.now(timezone.utc),
        paid_at=None,
        version_id=1,
    )
    session.add(invoice)
    session.flush()
    reading = MeterReading(
        id=uuid.uuid4(),
        room_id=room_id,
        invoice_id=invoice.id,
        billing_month=month,
        start_kwh=start,
        end_kwh=end,
        unit_price=Decimal("2.00"),
        recorded_by=manager_id,
    )
    session.add(reading)
    session.commit()


def test_manager_checkout_prorates_paid_rent_and_records_closing_meter(session):
    manager_id, _student_id, contract_id, room_stay_id, _room_id, _period_id, *_ = _seed_contract(
        session
    )
    today = date.today()

    _contract, adjustment = _service(session).checkout(
        actor={"id": manager_id, "role": "MANAGER"},
        contract_id=contract_id,
        expected_version=1,
        effective_on=today,
        closing_meter_kwh=1234,
        reason="In-person early checkout",
    )
    adjustment_id = adjustment.id
    session.commit()
    session.expunge_all()

    contract = session.get(Contract, contract_id)
    stay = session.get(RoomStay, room_stay_id)
    adjustment = session.get(FinancialAdjustment, adjustment_id)
    checkout_event = (
        session.query(AuditEvent)
        .filter_by(action="EARLY_CHECKOUT", record_id=contract_id)
        .one()
    )
    assert (contract.status, contract.ends_on) == ("COMPLETED", today)
    assert (stay.status, stay.ends_on) == ("ENDED", today)
    assert (adjustment.kind, adjustment.amount) == ("REFUND", Decimal("200.00"))
    assert checkout_event.change_details["closing_meter_kwh"] == 1234
    assert (
        session.query(Invoice)
        .filter(Invoice.contract_id == contract_id, Invoice.type == "RENT")
        .one()
        .status
        == "PAID"
    )
    assert (
        session.query(Invoice)
        .filter(Invoice.contract_id == contract_id, Invoice.type == "WATER")
        .one()
        .status
        == "UNPAID"
    )


def test_checkout_rejects_closing_meter_below_latest_prior_reading(session):
    manager_id, _student_id, contract_id, room_stay_id, room_id, _period_id, start, end = (
        _seed_contract(session)
    )
    today = date.today()
    previous_month = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    _add_meter_reading(
        session, manager_id, contract_id, room_id, start, end, previous_month, 1200, 1234
    )

    with pytest.raises(ConflictError, match="latest meter reading"):
        _service(session).checkout(
            actor={"id": manager_id, "role": "MANAGER"},
            contract_id=contract_id,
            expected_version=1,
            effective_on=today,
            closing_meter_kwh=1233,
            reason="In-person early checkout",
        )

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).status == "ACTIVE"
    assert session.get(RoomStay, room_stay_id).status == "OCCUPIED"


def test_checkout_rejects_closing_meter_below_current_month_start(session):
    manager_id, _student_id, contract_id, room_stay_id, room_id, _period_id, start, end = (
        _seed_contract(session)
    )
    today = date.today()
    _add_meter_reading(
        session, manager_id, contract_id, room_id, start, end, today.replace(day=1), 1200, 1300
    )

    with pytest.raises(ConflictError, match="latest meter reading"):
        _service(session).checkout(
            actor={"id": manager_id, "role": "MANAGER"},
            contract_id=contract_id,
            expected_version=1,
            effective_on=today,
            closing_meter_kwh=1199,
            reason="In-person early checkout",
        )

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).status == "ACTIVE"
    assert session.get(RoomStay, room_stay_id).status == "OCCUPIED"


def test_student_cannot_confirm_early_checkout(session):
    _manager_id, student_user_id, contract_id, room_stay_id, *_ = _seed_contract(session)

    with pytest.raises(ForbiddenError):
        _service(session).checkout(
            actor={"id": student_user_id, "role": "STUDENT"},
            contract_id=contract_id,
            expected_version=1,
            effective_on=date.today(),
            closing_meter_kwh=1234,
            reason="Online checkout",
        )

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).status == "ACTIVE"
    assert session.get(RoomStay, room_stay_id).status == "OCCUPIED"


def test_checkout_rejects_a_date_not_after_room_stay_start(session):
    manager_id, _student_id, contract_id, room_stay_id, *_ = _seed_contract(session)
    stay = session.get(RoomStay, room_stay_id)

    with pytest.raises(ConflictError, match="after the active stay start"):
        _service(session).checkout(
            actor={"id": manager_id, "role": "MANAGER"},
            contract_id=contract_id,
            expected_version=1,
            effective_on=stay.starts_on,
            closing_meter_kwh=1234,
            reason="Same-day checkout",
        )

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).status == "ACTIVE"
    assert session.get(RoomStay, room_stay_id).status == "OCCUPIED"


def test_checkout_rejects_a_future_effective_date(session):
    manager_id, _student_id, contract_id, room_stay_id, *_ = _seed_contract(session)

    with pytest.raises(ConflictError, match="future"):
        _service(session).checkout(
            actor={"id": manager_id, "role": "MANAGER"},
            contract_id=contract_id,
            expected_version=1,
            effective_on=date.today() + timedelta(days=1),
            closing_meter_kwh=1234,
            reason="Scheduled checkout",
        )

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).status == "ACTIVE"
    assert session.get(RoomStay, room_stay_id).status == "OCCUPIED"
