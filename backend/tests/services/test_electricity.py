"""Service and calculation tests for meter readings, tariffs, and electricity bills."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.history import AuditEvent, EntityVersion
from app.models.invoice import BillResident, Invoice, MeterReading
from app.models.period import ElectricityTariff, StayPeriod
from app.models.student import Student
from app.modules.auth.service import ConflictError
from app.modules.billing.calculations import (
    calculate_electricity_amount,
    month_bounds,
    room_stay_overlaps_month,
)
from app.modules.billing.invoice_service import InvoiceService
from app.modules.billing.meter_service import MeterService
from app.modules.billing.repository import BillingRepository
from app.security.permissions import ForbiddenError, UnauthorizedError
from app.services.unit_of_work import UnitOfWork


# ---------------------------------------------------------------------------
# Pure unit tests: electricity formula, rounding, month & overlap boundaries
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("start_kwh", "end_kwh", "unit_price", "expected_usage", "expected_amount"),
    [
        (100, 100, Decimal("3500.00"), 0, Decimal("0.00")),
        (0, 0, Decimal("3500.00"), 0, Decimal("0.00")),
        (1000, 1150, Decimal("3500.00"), 150, Decimal("525000.00")),
        (10, 13, Decimal("1.115"), 3, Decimal("3.35")),
        (500, 501, Decimal("0.00"), 1, Decimal("0.00")),
    ],
)
def test_calculate_electricity_amount_handles_zero_usage_and_half_up_rounding(
    start_kwh, end_kwh, unit_price, expected_usage, expected_amount
):
    usage, amount = calculate_electricity_amount(start_kwh, end_kwh, unit_price)
    assert usage == expected_usage
    assert isinstance(amount, Decimal)
    assert amount == expected_amount
    assert amount.as_tuple().exponent == -2


def test_calculate_electricity_amount_rejects_decreasing_or_invalid_readings():
    with pytest.raises(ValueError, match="end_kwh"):
        calculate_electricity_amount(100, 99, Decimal("3500.00"))
    with pytest.raises(ValueError, match="start_kwh"):
        calculate_electricity_amount(-1, 10, Decimal("3500.00"))
    with pytest.raises(ValueError):
        calculate_electricity_amount(True, 10, Decimal("3500.00"))
    with pytest.raises(ValueError):
        calculate_electricity_amount(10, False, Decimal("3500.00"))
    with pytest.raises(ValueError):
        calculate_electricity_amount(10, 20, Decimal("-1.00"))


def test_month_bounds_handles_february_and_leap_year():
    assert month_bounds(date(2026, 2, 1)) == (date(2026, 2, 1), date(2026, 2, 28))
    assert month_bounds(date(2024, 2, 1)) == (date(2024, 2, 1), date(2024, 2, 29))
    assert month_bounds(date(2026, 4, 1)) == (date(2026, 4, 1), date(2026, 4, 30))
    assert month_bounds(date(2026, 12, 1)) == (date(2026, 12, 1), date(2026, 12, 31))
    with pytest.raises(ValueError, match="first day"):
        month_bounds(date(2026, 4, 15))


@pytest.mark.parametrize(
    ("starts_on", "ends_on", "billing_month", "expected"),
    [
        # Ended strictly before month starts -> excluded
        (date(2026, 3, 1), date(2026, 3, 31), date(2026, 4, 1), False),
        # Ended ON first day of month ([start, end) means 0 days in April) -> excluded
        (date(2026, 3, 1), date(2026, 4, 1), date(2026, 4, 1), False),
        # Ended on 2nd day of month (stayed April 1) -> included
        (date(2026, 3, 1), date(2026, 4, 2), date(2026, 4, 1), True),
        # Ongoing stay starting before month -> included
        (date(2026, 3, 1), None, date(2026, 4, 1), True),
        # Ongoing reservation starting on last day of month -> included
        (date(2026, 4, 30), None, date(2026, 4, 1), True),
        # Stay starting on first day of NEXT month -> excluded
        (date(2026, 5, 1), None, date(2026, 4, 1), False),
        # Stay fully contained within the month -> included
        (date(2026, 4, 10), date(2026, 4, 20), date(2026, 4, 1), True),
        # Same stay checked against March -> excluded
        (date(2026, 4, 10), date(2026, 4, 20), date(2026, 3, 1), False),
    ],
)
def test_room_stay_overlaps_month_boundary_cases(
    starts_on, ends_on, billing_month, expected
):
    assert room_stay_overlaps_month(starts_on, ends_on, billing_month) is expected


# ---------------------------------------------------------------------------
# Database-backed service tests
# ---------------------------------------------------------------------------


@pytest.fixture
def session(db_app):
    with db_app.app_context():
        yield db.session
        db.session.rollback()
        db.session.remove()


def _account(session, role: str) -> UserAccount:
    acc = UserAccount(
        id=uuid.uuid4(),
        email_normalized=f"{role.lower()}-{uuid.uuid4().hex[:8]}@example.test",
        password_hash="test-hash",
        role=role,
        status="ACTIVE",
        is_deleted=False,
    )
    session.add(acc)
    session.flush()
    return acc


def _student(session, code_suffix: str) -> tuple[UserAccount, Student]:
    user = _account(session, "STUDENT")
    student = Student(
        id=uuid.uuid4(),
        user_id=user.id,
        student_code=f"S-{code_suffix}-{uuid.uuid4().hex[:6]}",
        cccd=f"{uuid.uuid4().int % 10**16:016d}",
        full_name=f"Student {code_suffix}",
        date_of_birth=date(2004, 1, 1),
        gender="MALE",
        phone_number="0900000000",
        address="Dorm",
        faculty="IT",
        class_name="IT01",
        academic_year="2026",
        is_deleted=False,
    )
    session.add(student)
    session.flush()
    return user, student


def _assign_stay(
    session,
    *,
    student: Student,
    period: StayPeriod,
    room: Room,
    manager_id,
    stay_status: str,
    starts_on: date,
    ends_on: date | None,
) -> tuple[Contract, RoomStay]:
    app_row = Application(
        id=uuid.uuid4(),
        student_id=student.id,
        stay_period_id=period.id,
        desired_capacity=room.capacity,
        status="APPROVED",
        version_id=1,
    )
    session.add(app_row)
    session.flush()
    contract = Contract(
        id=uuid.uuid4(),
        application_id=app_row.id,
        student_id=student.id,
        stay_period_id=period.id,
        current_room_id=room.id,
        status="COMPLETED" if stay_status == "ENDED" else ("PENDING_PAYMENT" if stay_status == "RESERVED" else "ACTIVE"),
        starts_on=starts_on,
        ends_on=ends_on if ends_on is not None else period.ends_on,
        version_id=1,
    )
    session.add(contract)
    session.flush()
    stay = RoomStay(
        id=uuid.uuid4(),
        contract_id=contract.id,
        room_id=room.id,
        status=stay_status,
        starts_on=starts_on,
        ends_on=ends_on,
        created_by=manager_id,
        ended_by=manager_id if stay_status == "ENDED" else None,
    )
    session.add(stay)
    session.flush()
    return contract, stay


def _seed_room_with_tariffs(session):
    manager = _account(session, "MANAGER")
    zone = Zone(
        id=uuid.uuid4(),
        code=f"Z-{uuid.uuid4().hex[:6]}",
        name="Zone M",
        status="ACTIVE",
        is_deleted=False,
    )
    session.add(zone)
    session.flush()
    floor = Floor(
        id=uuid.uuid4(),
        zone_id=zone.id,
        code="1",
        name="Floor 1",
        status="ACTIVE",
        is_deleted=False,
    )
    session.add(floor)
    session.flush()
    room = Room(
        id=uuid.uuid4(),
        floor_id=floor.id,
        code=f"R-{uuid.uuid4().hex[:6]}",
        capacity=4,
        operational_status="ACTIVE",
        version_id=1,
        is_deleted=False,
    )
    other_room = Room(
        id=uuid.uuid4(),
        floor_id=floor.id,
        code=f"R-{uuid.uuid4().hex[:6]}",
        capacity=4,
        operational_status="ACTIVE",
        version_id=1,
        is_deleted=False,
    )
    period = StayPeriod(
        id=uuid.uuid4(),
        name="Term 2026-S1",
        starts_on=date(2026, 2, 1),
        ends_on=date(2026, 6, 30),
        status="OPEN",
        room_total_price=Decimal("4000000.00"),
        water_fee_per_student=Decimal("100000.00"),
        created_by=manager.id,
    )
    session.add_all([room, other_room, period])
    session.flush()
    t_feb = ElectricityTariff(
        id=uuid.uuid4(),
        stay_period_id=period.id,
        effective_month=date(2026, 2, 1),
        unit_price=Decimal("3000.00"),
        created_by=manager.id,
    )
    t_may = ElectricityTariff(
        id=uuid.uuid4(),
        stay_period_id=period.id,
        effective_month=date(2026, 5, 1),
        unit_price=Decimal("3500.00"),
        created_by=manager.id,
    )
    session.add_all([t_feb, t_may])
    session.commit()
    return {
        "manager": {"id": manager.id, "role": "MANAGER"},
        "room": room,
        "other_room": other_room,
        "period": period,
    }


def _meter_service(session) -> MeterService:
    return MeterService(repo=BillingRepository(session=session), session=session)


def test_meter_reading_creates_single_room_invoice_tariff_snapshot_and_residents(session):
    ctx = _seed_room_with_tariffs(session)
    manager = ctx["manager"]
    room = ctx["room"]
    other_room = ctx["other_room"]
    period = ctx["period"]

    # Boundary resident scenarios for billing_month = 2026-04-01 (April 1..30)
    u_occ, s_occ = _student(session, "occ")
    _, s_reserved = _student(session, "res")
    _, s_left_apr2 = _student(session, "left2")
    _, s_arrived_apr30 = _student(session, "arr30")
    _, s_left_apr1 = _student(session, "left1")       # excluded (0 days in Apr)
    _, s_arrived_may1 = _student(session, "may1")     # excluded (starts May 1)
    u_other_room, s_other_room = _student(session, "oth")  # excluded (different room)

    _assign_stay(
        session, student=s_occ, period=period, room=room, manager_id=manager["id"],
        stay_status="OCCUPIED", starts_on=date(2026, 2, 1), ends_on=None,
    )
    _assign_stay(
        session, student=s_reserved, period=period, room=room, manager_id=manager["id"],
        stay_status="RESERVED", starts_on=date(2026, 4, 15), ends_on=None,
    )
    _assign_stay(
        session, student=s_left_apr2, period=period, room=room, manager_id=manager["id"],
        stay_status="ENDED", starts_on=date(2026, 3, 1), ends_on=date(2026, 4, 2),
    )
    _assign_stay(
        session, student=s_arrived_apr30, period=period, room=room, manager_id=manager["id"],
        stay_status="RESERVED", starts_on=date(2026, 4, 30), ends_on=None,
    )
    _assign_stay(
        session, student=s_left_apr1, period=period, room=room, manager_id=manager["id"],
        stay_status="ENDED", starts_on=date(2026, 3, 1), ends_on=date(2026, 4, 1),
    )
    _assign_stay(
        session, student=s_arrived_may1, period=period, room=room, manager_id=manager["id"],
        stay_status="RESERVED", starts_on=date(2026, 5, 1), ends_on=None,
    )
    _assign_stay(
        session, student=s_other_room, period=period, room=other_room, manager_id=manager["id"],
        stay_status="OCCUPIED", starts_on=date(2026, 2, 1), ends_on=None,
    )
    session.commit()

    due_at = datetime(2026, 5, 10, 17, 0, tzinfo=timezone.utc)
    with UnitOfWork(session):
        invoice, reading, residents = _meter_service(session).record_meter_reading(
            actor=manager,
            room_id=room.id,
            data={
                "billing_month": "2026-04-01",
                "start_kwh": 1000,
                "end_kwh": 1120,
                "due_at": due_at.isoformat(),
                "stay_period_id": str(period.id),
            },
        )
        invoice_id = invoice.id
        reading_id = reading.id

    session.expunge_all()
    persisted_inv = session.get(Invoice, invoice_id)
    persisted_reading = session.get(MeterReading, reading_id)
    persisted_residents = (
        session.query(BillResident).filter_by(invoice_id=invoice_id).all()
    )

    # Single room-level invoice, NO per-person debt/student invoices
    assert persisted_inv.type == "ELECTRICITY"
    assert persisted_inv.room_id == room.id
    assert persisted_inv.student_id is None
    assert persisted_inv.contract_id is None
    assert persisted_inv.period_start == date(2026, 4, 1)
    assert persisted_inv.period_end == date(2026, 4, 30)
    assert persisted_inv.billing_month == date(2026, 4, 1)
    assert persisted_inv.amount == Decimal("360000.00")  # (1120 - 1000) * 3000.00
    assert persisted_inv.status == "UNPAID"
    assert persisted_inv.paid_at is None
    assert session.query(Invoice).filter(Invoice.student_id.isnot(None)).count() == 0

    # Tariff snapshot captured on meter reading
    assert persisted_reading.start_kwh == 1000
    assert persisted_reading.end_kwh == 1120
    assert persisted_reading.unit_price == Decimal("3000.00")
    assert persisted_reading.invoice_id == invoice_id

    # Exact resident overlap set (includes RESERVED, excludes boundary-out & other room)
    captured_ids = {r.student_id for r in persisted_residents}
    assert captured_ids == {s_occ.id, s_reserved.id, s_left_apr2.id, s_arrived_apr30.id}

    # Captured residents carry no per-person debt attribute
    assert not hasattr(persisted_residents[0], "amount")
    assert not hasattr(persisted_residents[0], "amount_owed")

    # Version snapshot + audit events created atomically
    assert (
        session.query(EntityVersion)
        .filter_by(entity_type="INVOICE", entity_id=invoice_id, version_no=1)
        .count()
        == 1
    )
    assert (
        session.query(AuditEvent)
        .filter_by(entity_type="INVOICE", record_id=invoice_id, action="CREATE")
        .count()
        == 1
    )
    assert (
        session.query(AuditEvent)
        .filter_by(
            entity_type="METER_READING",
            record_id=reading_id,
            action="RECORD_METER_READING",
        )
        .count()
        == 1
    )

    # Captured resident can view the room invoice; unrelated student cannot
    inv_svc = InvoiceService(repo=BillingRepository(session=session), session=session)
    assert inv_svc.get_invoice(actor={"id": u_occ.id, "role": "STUDENT"}, invoice_id=invoice_id).id == invoice_id
    student_list, student_total = inv_svc.list_invoices(actor={"id": u_occ.id, "role": "STUDENT"})
    assert student_total == 1 and student_list[0].id == invoice_id
    with pytest.raises(ForbiddenError):
        inv_svc.get_invoice(actor={"id": u_other_room.id, "role": "STUDENT"}, invoice_id=invoice_id)


def test_tariff_switches_at_effective_month_boundary(session):
    ctx = _seed_room_with_tariffs(session)
    manager = ctx["manager"]
    room = ctx["room"]
    period = ctx["period"]
    due_at = datetime(2026, 6, 10, 17, 0, tzinfo=timezone.utc)
    svc = _meter_service(session)

    with UnitOfWork(session):
        apr_inv, apr_reading, _ = svc.record_meter_reading(
            actor=manager,
            room_id=room.id,
            data={
                "billing_month": "2026-04-01",
                "start_kwh": 100,
                "end_kwh": 110,
                "due_at": due_at.isoformat(),
                "stay_period_id": str(period.id),
            },
        )
        may_inv, may_reading, _ = svc.record_meter_reading(
            actor=manager,
            room_id=room.id,
            data={
                "billing_month": "2026-05-01",
                "start_kwh": 110,
                "end_kwh": 120,
                "due_at": due_at.isoformat(),
                "stay_period_id": str(period.id),
            },
        )

    assert apr_reading.unit_price == Decimal("3000.00")
    assert apr_inv.amount == Decimal("30000.00")
    assert may_reading.unit_price == Decimal("3500.00")
    assert may_inv.amount == Decimal("35000.00")


def test_zero_usage_meter_reading_creates_zero_amount_invoice(session):
    ctx = _seed_room_with_tariffs(session)
    due_at = datetime(2026, 5, 10, 17, 0, tzinfo=timezone.utc)

    with UnitOfWork(session):
        inv, reading, _ = _meter_service(session).record_meter_reading(
            actor=ctx["manager"],
            room_id=ctx["room"].id,
            data={
                "billing_month": "2026-04-01",
                "start_kwh": 500,
                "end_kwh": 500,
                "due_at": due_at.isoformat(),
                "stay_period_id": str(ctx["period"].id),
            },
        )

    assert reading.end_kwh == reading.start_kwh == 500
    assert inv.amount == Decimal("0.00")


def test_meter_reading_rejects_end_below_start_and_duplicate_month(session):
    ctx = _seed_room_with_tariffs(session)
    due_at = datetime(2026, 5, 10, 17, 0, tzinfo=timezone.utc)
    svc = _meter_service(session)

    with pytest.raises(ValueError, match="end_kwh"):
        svc.record_meter_reading(
            actor=ctx["manager"],
            room_id=ctx["room"].id,
            data={
                "billing_month": "2026-04-01",
                "start_kwh": 200,
                "end_kwh": 199,
                "due_at": due_at.isoformat(),
                "stay_period_id": str(ctx["period"].id),
            },
        )

    with UnitOfWork(session):
        svc.record_meter_reading(
            actor=ctx["manager"],
            room_id=ctx["room"].id,
            data={
                "billing_month": "2026-04-01",
                "start_kwh": 200,
                "end_kwh": 250,
                "due_at": due_at.isoformat(),
                "stay_period_id": str(ctx["period"].id),
            },
        )

    with pytest.raises(ConflictError, match="already exists"):
        svc.record_meter_reading(
            actor=ctx["manager"],
            room_id=ctx["room"].id,
            data={
                "billing_month": "2026-04-01",
                "start_kwh": 250,
                "end_kwh": 300,
                "due_at": due_at.isoformat(),
                "stay_period_id": str(ctx["period"].id),
            },
        )
    assert session.query(MeterReading).count() == 1
    assert session.query(Invoice).filter_by(type="ELECTRICITY").count() == 1


def test_meter_reading_requires_effective_tariff_and_manager_role(session):
    ctx = _seed_room_with_tariffs(session)
    due_at = datetime(2026, 4, 10, 17, 0, tzinfo=timezone.utc)
    svc = _meter_service(session)

    with pytest.raises(UnauthorizedError):
        svc.record_meter_reading(
            actor=None,
            room_id=ctx["room"].id,
            data={
                "billing_month": "2026-04-01",
                "start_kwh": 0,
                "end_kwh": 10,
                "due_at": due_at.isoformat(),
            },
        )
    student_user, _ = _student(session, "norole")
    with pytest.raises(ForbiddenError):
        svc.record_meter_reading(
            actor={"id": student_user.id, "role": "STUDENT"},
            room_id=ctx["room"].id,
            data={
                "billing_month": "2026-04-01",
                "start_kwh": 0,
                "end_kwh": 10,
                "due_at": due_at.isoformat(),
            },
        )

    # Period with no tariff effective in March
    period_no_tariff = StayPeriod(
        id=uuid.uuid4(),
        name="No Tariff Period",
        starts_on=date(2027, 1, 1),
        ends_on=date(2027, 6, 30),
        status="OPEN",
        room_total_price=Decimal("4000000.00"),
        water_fee_per_student=Decimal("100000.00"),
        created_by=ctx["manager"]["id"],
    )
    session.add(period_no_tariff)
    session.commit()

    with pytest.raises(ConflictError, match="tariff"):
        svc.record_meter_reading(
            actor=ctx["manager"],
            room_id=ctx["room"].id,
            data={
                "billing_month": "2027-03-01",
                "start_kwh": 0,
                "end_kwh": 10,
                "due_at": datetime(2027, 4, 10, tzinfo=timezone.utc).isoformat(),
                "stay_period_id": str(period_no_tariff.id),
            },
        )


def test_meter_reading_rolls_back_invoice_reading_and_residents_on_failure(session):
    ctx = _seed_room_with_tariffs(session)
    _, s_occ = _student(session, "rollback")
    _assign_stay(
        session,
        student=s_occ,
        period=ctx["period"],
        room=ctx["room"],
        manager_id=ctx["manager"]["id"],
        stay_status="OCCUPIED",
        starts_on=date(2026, 2, 1),
        ends_on=None,
    )
    session.commit()

    with pytest.raises(IntegrityError):
        with UnitOfWork(session):
            inv, _reading, _residents = _meter_service(session).record_meter_reading(
                actor=ctx["manager"],
                room_id=ctx["room"].id,
                data={
                    "billing_month": "2026-04-01",
                    "start_kwh": 100,
                    "end_kwh": 150,
                    "due_at": datetime(2026, 5, 10, tzinfo=timezone.utc).isoformat(),
                    "stay_period_id": str(ctx["period"].id),
                },
            )
            # Fault injection: duplicate version_no for the created invoice
            session.add(
                EntityVersion(
                    id=uuid.uuid4(),
                    entity_type="INVOICE",
                    entity_id=inv.id,
                    version_no=1,
                    snapshot_schema_version=1,
                    snapshot_json={},
                    actor_id=ctx["manager"]["id"],
                    reason="duplicate snapshot fault injection",
                )
            )

    session.expunge_all()
    assert session.query(Invoice).count() == 0
    assert session.query(MeterReading).count() == 0
    assert session.query(BillResident).count() == 0
    assert session.query(EntityVersion).filter_by(entity_type="INVOICE").count() == 0
    assert session.query(AuditEvent).filter_by(entity_type="METER_READING").count() == 0


def test_meter_reading_deduplicates_student_with_multiple_stays_in_same_month(session):
    ctx = _seed_room_with_tariffs(session)
    _, student = _student(session, "reenter")
    # Ended first stay inside April, then re-entered the same room later in April
    _assign_stay(
        session,
        student=student,
        period=ctx["period"],
        room=ctx["room"],
        manager_id=ctx["manager"]["id"],
        stay_status="ENDED",
        starts_on=date(2026, 4, 1),
        ends_on=date(2026, 4, 10),
    )
    _assign_stay(
        session,
        student=student,
        period=ctx["period"],
        room=ctx["room"],
        manager_id=ctx["manager"]["id"],
        stay_status="OCCUPIED",
        starts_on=date(2026, 4, 20),
        ends_on=None,
    )
    session.commit()

    with UnitOfWork(session):
        invoice, _reading, residents = _meter_service(session).record_meter_reading(
            actor=ctx["manager"],
            room_id=ctx["room"].id,
            data={
                "billing_month": "2026-04-01",
                "start_kwh": 100,
                "end_kwh": 110,
                "due_at": datetime(2026, 5, 10, tzinfo=timezone.utc).isoformat(),
                "stay_period_id": str(ctx["period"].id),
            },
        )
        invoice_id = invoice.id

    assert len(residents) == 1
    assert residents[0].student_id == student.id
    assert session.query(BillResident).filter_by(invoice_id=invoice_id).count() == 1


def test_meter_reading_rejects_student_spoofed_actor_and_invalid_billing_month():
    from app.modules.billing.schemas import validate_meter_reading_payload

    due_at = datetime(2026, 5, 10, 17, 0, tzinfo=timezone.utc).isoformat()
    with pytest.raises(ValueError, match="first day"):
        validate_meter_reading_payload(
            {
                "billing_month": "2026-04-15",
                "start_kwh": 10,
                "end_kwh": 20,
                "due_at": due_at,
            }
        )
    with pytest.raises(ValueError, match="Unknown field"):
        validate_meter_reading_payload(
            {
                "billing_month": "2026-04-01",
                "start_kwh": 10,
                "end_kwh": 20,
                "due_at": due_at,
                "actor_id": "spoofed",
            }
        )

