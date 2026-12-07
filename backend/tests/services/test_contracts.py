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
from app.models.invoice import Invoice
from app.models.payment import PaymentEvent
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.auth.service import ConflictError
from app.modules.contracts.repository import ContractRepository
from app.modules.contracts.service import ContractService


@pytest.fixture
def session(db_app):
    with db_app.app_context():
        yield db.session
        db.session.rollback()
        db.session.remove()


def _seed_contract(session, *, status="ACTIVE", days_old=10):
    today = date.today()
    manager_id = uuid.uuid4()
    student_user_id = uuid.uuid4()
    student_id = uuid.uuid4()
    zone_id, floor_id = uuid.uuid4(), uuid.uuid4()
    room_id, period_id = uuid.uuid4(), uuid.uuid4()
    application_id, contract_id = uuid.uuid4(), uuid.uuid4()
    start = today - timedelta(days=days_old)
    end = today + timedelta(days=20)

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
        starts_on=start,
        ends_on=end,
        status="OPEN",
        room_total_price=Decimal("1200.00"),
        water_fee_per_student=Decimal("90.00"),
        created_by=manager_id,
    )
    application = Application(
        id=application_id,
        student_id=student_id,
        stay_period_id=period_id,
        desired_capacity=4,
        status="APPROVED",
        version_id=2,
    )
    contract = Contract(
        id=contract_id,
        application_id=application_id,
        student_id=student_id,
        stay_period_id=period_id,
        current_room_id=room_id,
        status=status,
        starts_on=start,
        ends_on=end,
        version_id=1,
    )
    room_stay = RoomStay(
        id=uuid.uuid4(),
        contract_id=contract_id,
        room_id=room_id,
        status="RESERVED" if status == "PENDING_PAYMENT" else "OCCUPIED",
        starts_on=start,
        ends_on=None,
        created_by=manager_id,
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

    invoices = []
    for kind, amount in (("RENT", Decimal("300.00")), ("WATER", Decimal("90.00"))):
        invoice = Invoice(
            id=uuid.uuid4(),
            contract_id=contract_id,
            student_id=student_id,
            room_id=None,
            type=kind,
            period_start=start,
            period_end=end,
            billing_month=None,
            amount=amount,
            status="UNPAID",
            due_at=datetime.now(timezone.utc),
            paid_at=None,
            version_id=1,
        )
        invoices.append(invoice)
    session.add_all(invoices)
    session.commit()
    return manager_id, contract_id, room_stay.id, application_id, [item.id for item in invoices]


def _service(session):
    return ContractService(repo=ContractRepository(session=session), session=session)


def test_manager_can_terminate_for_violation_with_audited_effective_date(session):
    manager_id, contract_id, room_stay_id, _application_id, _invoice_ids = _seed_contract(session)
    effective_on = date.today()

    result = _service(session).terminate(
        actor={"id": manager_id, "role": "MANAGER"},
        contract_id=contract_id,
        expected_version=1,
        effective_on=effective_on,
        termination_type="VIOLATION",
        reason="Documented violation",
    )
    result_id = result.id
    session.commit()
    session.expunge_all()

    contract = session.get(Contract, contract_id)
    stay = session.get(RoomStay, room_stay_id)
    event = (
        session.query(AuditEvent)
        .filter_by(action="TERMINATE", record_id=contract_id)
        .one()
    )
    assert result_id == contract_id
    assert (contract.status, contract.ends_on, contract.end_reason, contract.version_id) == (
        "TERMINATED",
        effective_on,
        "Documented violation",
        2,
    )
    assert (stay.status, stay.ends_on) == ("ENDED", effective_on)
    assert event.change_details["effective_on"] == effective_on.isoformat()


def test_manager_confirms_expiry_and_uses_period_end_as_effective_date(session):
    manager_id, contract_id, room_stay_id, _application_id, _invoice_ids = _seed_contract(session)
    contract = session.get(Contract, contract_id)
    period = session.get(StayPeriod, contract.stay_period_id)
    period.ends_on = date.today() - timedelta(days=1)
    contract.ends_on = period.ends_on
    session.commit()
    period_end = period.ends_on

    _service(session).terminate(
        actor={"id": manager_id, "role": "MANAGER"},
        contract_id=contract_id,
        expected_version=1,
        effective_on=date.today(),
        termination_type="EXPIRED",
        reason="Stay period ended",
    )
    session.commit()
    session.expunge_all()

    updated = session.get(Contract, contract_id)
    stay = session.get(RoomStay, room_stay_id)
    assert (updated.status, updated.ends_on) == ("COMPLETED", period_end)
    assert (stay.status, stay.ends_on) == ("ENDED", period_end)


def test_manager_cannot_confirm_expiry_before_the_period_ends(session):
    manager_id, contract_id, room_stay_id, _application_id, _invoice_ids = _seed_contract(session)
    contract = session.get(Contract, contract_id)

    with pytest.raises(ConflictError, match="has not ended"):
        _service(session).terminate(
            actor={"id": manager_id, "role": "MANAGER"},
            contract_id=contract_id,
            expected_version=1,
            effective_on=contract.ends_on,
            termination_type="EXPIRED",
            reason="Premature expiry",
        )

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).status == "ACTIVE"
    assert session.get(RoomStay, room_stay_id).status == "OCCUPIED"


def test_manager_cannot_confirm_unpaid_cancellation_before_seven_days(session):
    manager_id, contract_id, room_stay_id, _application_id, invoice_ids = _seed_contract(
        session, status="PENDING_PAYMENT", days_old=6
    )
    application = session.get(Application, _application_id)

    with pytest.raises(ConflictError, match="seven days"):
        _service(session).confirm_unpaid_cancellation(
            actor={"id": manager_id, "role": "MANAGER"},
            contract_id=contract_id,
            expected_version=1,
            application_expected_version=application.version_id,
            reason="Payment overdue",
        )

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).status == "PENDING_PAYMENT"
    assert session.get(RoomStay, room_stay_id).status == "RESERVED"
    assert [session.get(Invoice, invoice_id).status for invoice_id in invoice_ids] == [
        "UNPAID",
        "UNPAID",
    ]


def test_manager_cancels_partly_paid_contract_without_mutating_paid_records(session):
    manager_id, contract_id, room_stay_id, application_id, invoice_ids = _seed_contract(
        session, status="PENDING_PAYMENT", days_old=7
    )
    paid_invoice = session.get(Invoice, invoice_ids[0])
    paid_at = datetime.now(timezone.utc)
    paid_invoice.status = "PAID"
    paid_invoice.paid_at = paid_at
    session.add(
        PaymentEvent(
            id=uuid.uuid4(),
            invoice_id=paid_invoice.id,
            amount=paid_invoice.amount,
            paid_at=paid_at,
            recorded_by=manager_id,
        )
    )
    session.commit()

    _service(session).confirm_unpaid_cancellation(
        actor={"id": manager_id, "role": "MANAGER"},
        contract_id=contract_id,
        expected_version=1,
        application_expected_version=2,
        reason="Payment overdue",
    )
    session.commit()
    session.expunge_all()

    contract = session.get(Contract, contract_id)
    application = session.get(Application, application_id)
    stay = session.get(RoomStay, room_stay_id)
    paid_invoice = session.get(Invoice, invoice_ids[0])
    unpaid_invoice = session.get(Invoice, invoice_ids[1])
    assert contract.status == "CANCELLED"
    assert application.status == "CANCELLED"
    assert stay.status == "ENDED"
    assert paid_invoice.status == "PAID"
    assert paid_invoice.version_id == 1
    assert unpaid_invoice.status == "VOID"
    assert unpaid_invoice.version_id == 2
    assert session.query(PaymentEvent).filter_by(invoice_id=paid_invoice.id).count() == 1
    assert (
        session.query(AuditEvent)
        .filter_by(action="VOID", record_id=paid_invoice.id)
        .count()
        == 0
    )


def test_manager_cannot_cancel_when_all_initial_invoices_are_paid(session):
    manager_id, contract_id, _room_stay_id, application_id, invoice_ids = _seed_contract(
        session, status="PENDING_PAYMENT", days_old=7
    )
    paid_at = datetime.now(timezone.utc)
    for invoice_id in invoice_ids:
        invoice = session.get(Invoice, invoice_id)
        invoice.status = "PAID"
        invoice.paid_at = paid_at
        session.add(
            PaymentEvent(
                id=uuid.uuid4(),
                invoice_id=invoice_id,
                amount=invoice.amount,
                paid_at=paid_at,
                recorded_by=manager_id,
            )
        )
    session.commit()

    with pytest.raises(ConflictError, match="at least one unpaid"):
        _service(session).confirm_unpaid_cancellation(
            actor={"id": manager_id, "role": "MANAGER"},
            contract_id=contract_id,
            expected_version=1,
            application_expected_version=2,
            reason="Payment overdue",
        )

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).status == "PENDING_PAYMENT"
    assert session.get(Application, application_id).status == "APPROVED"
    assert [session.get(Invoice, invoice_id).status for invoice_id in invoice_ids] == [
        "PAID",
        "PAID",
    ]


def test_manager_confirmation_after_seven_days_cancels_and_releases_reservation(session):
    manager_id, contract_id, room_stay_id, application_id, invoice_ids = _seed_contract(
        session, status="PENDING_PAYMENT", days_old=7
    )
    for invoice_id in invoice_ids:
        session.get(Invoice, invoice_id).status = "OVERDUE"
    session.commit()

    _service(session).confirm_unpaid_cancellation(
        actor={"id": manager_id, "role": "MANAGER"},
        contract_id=contract_id,
        expected_version=1,
        application_expected_version=2,
        reason="Payment overdue",
    )
    session.commit()
    session.expunge_all()

    contract = session.get(Contract, contract_id)
    application = session.get(Application, application_id)
    stay = session.get(RoomStay, room_stay_id)
    assert contract.status == "CANCELLED"
    assert application.status == "CANCELLED"
    assert stay.status == "ENDED"
    assert stay.ends_on == date.today()
    assert [session.get(Invoice, invoice_id).status for invoice_id in invoice_ids] == [
        "VOID",
        "VOID",
    ]
    assert (
        session.query(AuditEvent)
        .filter_by(action="CONFIRM_CANCEL", record_id=contract_id)
        .count()
        == 1
    )
