"""Service tests for dashboard aggregate metrics."""

from datetime import date, datetime, timezone
from decimal import Decimal
import time
import uuid

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.invoice import Invoice
from app.models.payment import FinancialAdjustment, PaymentEvent
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.dashboard.queries import get_dashboard_summary
from app.modules.dashboard.service import DashboardService
from app.security.permissions import ForbiddenError, ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT


def _make_user(role: str = "STUDENT") -> UserAccount:
    user = UserAccount(
        id=uuid.uuid4(),
        email_normalized=f"{role.lower()}-{uuid.uuid4().hex[:8]}@example.test",
        password_hash="hashed-value",
        role=role,
        status="ACTIVE",
    )
    db.session.add(user)
    db.session.flush()
    return user


def _make_student(user: UserAccount, idx: int, gender: str = "MALE") -> Student:
    student = Student(
        id=uuid.uuid4(),
        user_id=user.id,
        student_code=f"SV{idx:04d}{uuid.uuid4().hex[:4].upper()}",
        cccd=f"099000{idx:06d}",
        full_name=f"Synthetic Student {idx}",
        date_of_birth=date(2005, 1, 1),
        gender=gender,
        phone_number=f"090000{idx:04d}",
        address="Synthetic Address",
        faculty="CS",
        class_name="CS01",
        academic_year="2024-2028",
    )
    db.session.add(student)
    db.session.flush()
    return student


def _make_contract_and_stay(
    student: Student,
    period: StayPeriod,
    room: Room,
    manager: UserAccount,
    *,
    contract_status: str,
    stay_status: str,
) -> Contract:
    app = Application(
        id=uuid.uuid4(),
        student_id=student.id,
        stay_period_id=period.id,
        desired_capacity=room.capacity,
        status="APPROVED",
    )
    db.session.add(app)
    db.session.flush()

    contract = Contract(
        id=uuid.uuid4(),
        application_id=app.id,
        student_id=student.id,
        stay_period_id=period.id,
        current_room_id=room.id,
        status=contract_status,
        starts_on=date(2026, 9, 1),
        ends_on=date(2027, 1, 31),
    )
    db.session.add(contract)
    db.session.flush()

    stay = RoomStay(
        id=uuid.uuid4(),
        contract_id=contract.id,
        room_id=room.id,
        status=stay_status,
        starts_on=date(2026, 9, 1),
        ends_on=date(2026, 10, 1) if stay_status == "ENDED" else None,
        created_by=manager.id,
        ended_by=manager.id if stay_status == "ENDED" else None,
    )
    db.session.add(stay)
    db.session.flush()
    return contract


def _seed_hand_calculated_fixture():
    manager = _make_user(ROLE_MANAGER)
    now_deleted = datetime(2026, 9, 10, tzinfo=timezone.utc)

    active_zone = Zone(id=uuid.uuid4(), code="ZA", name="Zone A", gender_designation="MALE")
    deleted_zone = Zone(
        id=uuid.uuid4(),
        code="ZD",
        name="Deleted Zone",
        gender_designation="MALE",
        is_deleted=True,
        deleted_at=now_deleted,
        deleted_by=manager.id,
    )
    db.session.add_all([active_zone, deleted_zone])
    db.session.flush()

    active_floor = Floor(id=uuid.uuid4(), zone_id=active_zone.id, code="F1", name="Floor 1")
    deleted_floor = Floor(
        id=uuid.uuid4(),
        zone_id=active_zone.id,
        code="FD",
        name="Deleted Floor",
        is_deleted=True,
        deleted_at=now_deleted,
        deleted_by=manager.id,
    )
    under_deleted_zone_floor = Floor(
        id=uuid.uuid4(),
        zone_id=deleted_zone.id,
        code="FZ",
        name="Floor Under Deleted Zone",
    )
    db.session.add_all([active_floor, deleted_floor, under_deleted_zone_floor])
    db.session.flush()

    # Active non-maintenance rooms: total capacity = 4 + 4 + 6 = 14
    room_partial = Room(id=uuid.uuid4(), floor_id=active_floor.id, code="101", capacity=4, operational_status="ACTIVE")
    room_full = Room(id=uuid.uuid4(), floor_id=active_floor.id, code="102", capacity=4, operational_status="ACTIVE")
    room_empty = Room(id=uuid.uuid4(), floor_id=active_floor.id, code="103", capacity=6, operational_status="ACTIVE")
    # Excluded rooms
    room_maintenance = Room(
        id=uuid.uuid4(), floor_id=active_floor.id, code="104", capacity=8, operational_status="MAINTENANCE"
    )
    room_deleted = Room(
        id=uuid.uuid4(),
        floor_id=active_floor.id,
        code="105",
        capacity=8,
        operational_status="ACTIVE",
        is_deleted=True,
        deleted_at=now_deleted,
        deleted_by=manager.id,
    )
    room_on_deleted_floor = Room(
        id=uuid.uuid4(), floor_id=deleted_floor.id, code="201", capacity=8, operational_status="ACTIVE"
    )
    room_on_deleted_zone = Room(
        id=uuid.uuid4(), floor_id=under_deleted_zone_floor.id, code="301", capacity=8, operational_status="ACTIVE"
    )
    db.session.add_all(
        [
            room_partial,
            room_full,
            room_empty,
            room_maintenance,
            room_deleted,
            room_on_deleted_floor,
            room_on_deleted_zone,
        ]
    )
    db.session.flush()

    period = StayPeriod(
        id=uuid.uuid4(),
        name="Fall 2026",
        starts_on=date(2026, 9, 1),
        ends_on=date(2027, 1, 31),
        status="ACTIVE",
        room_total_price=Decimal("4000000.00"),
        water_fee_per_student=Decimal("100000.00"),
        created_by=manager.id,
    )
    db.session.add(period)
    db.session.flush()

    # Students:
    # s1: ACTIVE contract + RESERVED stay (must be counted ONCE)
    # s2: PENDING_PAYMENT contract + RESERVED stay (counted)
    # s3..s6: ACTIVE contract + OCCUPIED stay in room_full (4 beds -> room_full is FULL)
    # s7: ENDED contract + ENDED stay (must NOT be counted)
    students = [_make_student(_make_user(ROLE_STUDENT), i) for i in range(1, 8)]
    c1 = _make_contract_and_stay(
        students[0], period, room_partial, manager, contract_status="ACTIVE", stay_status="RESERVED"
    )
    _make_contract_and_stay(
        students[1], period, room_partial, manager, contract_status="PENDING_PAYMENT", stay_status="RESERVED"
    )
    for s in students[2:6]:
        _make_contract_and_stay(
            s, period, room_full, manager, contract_status="ACTIVE", stay_status="OCCUPIED"
        )
    _make_contract_and_stay(
        students[6], period, room_empty, manager, contract_status="ENDED", stay_status="ENDED"
    )

    as_of = datetime(2026, 10, 15, 12, 0, 0, tzinfo=timezone.utc)

    # Invoices:
    # Paid 1 (inside range): 1000000.00 paid_at 2026-10-01T00:00:00Z
    inv_paid_in_1 = Invoice(
        id=uuid.uuid4(),
        contract_id=c1.id,
        student_id=students[0].id,
        type="RENT",
        period_start=date(2026, 9, 1),
        period_end=date(2027, 1, 31),
        amount=Decimal("1000000.00"),
        status="PAID",
        due_at=datetime(2026, 9, 15, tzinfo=timezone.utc),
        paid_at=datetime(2026, 10, 1, 0, 0, 0, tzinfo=timezone.utc),
    )
    # Paid 2 (inside range boundary): 250000.50 paid_at 2026-10-31T23:59:59Z
    inv_paid_in_2 = Invoice(
        id=uuid.uuid4(),
        room_id=room_partial.id,
        type="ELECTRICITY",
        period_start=date(2026, 9, 1),
        period_end=date(2026, 9, 30),
        billing_month=date(2026, 9, 1),
        amount=Decimal("250000.50"),
        status="PAID",
        due_at=datetime(2026, 10, 10, tzinfo=timezone.utc),
        paid_at=datetime(2026, 10, 31, 23, 59, 59, tzinfo=timezone.utc),
    )
    # Paid 3 (outside range): 500000.00 paid_at 2026-09-30T23:59:59Z
    inv_paid_out = Invoice(
        id=uuid.uuid4(),
        contract_id=c1.id,
        student_id=students[0].id,
        type="WATER",
        period_start=date(2026, 9, 1),
        period_end=date(2027, 1, 31),
        amount=Decimal("500000.00"),
        status="PAID",
        due_at=datetime(2026, 9, 15, tzinfo=timezone.utc),
        paid_at=datetime(2026, 9, 30, 23, 59, 59, tzinfo=timezone.utc),
    )
    # Unpaid with due_at == as_of -> UNPAID (not overdue yet)
    inv_unpaid_boundary = Invoice(
        id=uuid.uuid4(),
        contract_id=c1.id,
        student_id=students[1].id,
        type="RENT",
        period_start=date(2026, 9, 1),
        period_end=date(2027, 1, 31),
        amount=Decimal("300000.00"),
        status="UNPAID",
        due_at=as_of,
    )
    # Unpaid with due_at < as_of -> OVERDUE
    inv_overdue = Invoice(
        id=uuid.uuid4(),
        contract_id=c1.id,
        student_id=students[2].id,
        type="RENT",
        period_start=date(2026, 9, 1),
        period_end=date(2027, 1, 31),
        amount=Decimal("400000.00"),
        status="UNPAID",
        due_at=datetime(2026, 10, 15, 11, 59, 59, tzinfo=timezone.utc),
    )
    # Void invoice -> excluded from PAID/UNPAID/OVERDUE
    inv_void = Invoice(
        id=uuid.uuid4(),
        contract_id=c1.id,
        student_id=students[3].id,
        type="WATER",
        period_start=date(2026, 9, 1),
        period_end=date(2027, 1, 31),
        amount=Decimal("100000.00"),
        status="VOID",
        due_at=datetime(2026, 9, 1, tzinfo=timezone.utc),
    )
    db.session.add_all(
        [inv_paid_in_1, inv_paid_in_2, inv_paid_out, inv_unpaid_boundary, inv_overdue, inv_void]
    )
    db.session.flush()

    db.session.add_all(
        [
            PaymentEvent(
                id=uuid.uuid4(),
                invoice_id=inv_paid_in_1.id,
                amount=inv_paid_in_1.amount,
                paid_at=inv_paid_in_1.paid_at,
                recorded_by=manager.id,
            ),
            PaymentEvent(
                id=uuid.uuid4(),
                invoice_id=inv_paid_in_2.id,
                amount=inv_paid_in_2.amount,
                paid_at=inv_paid_in_2.paid_at,
                recorded_by=manager.id,
            ),
            PaymentEvent(
                id=uuid.uuid4(),
                invoice_id=inv_paid_out.id,
                amount=inv_paid_out.amount,
                paid_at=inv_paid_out.paid_at,
                recorded_by=manager.id,
            ),
            # Refund adjustment MUST NOT reduce gross total_collected
            FinancialAdjustment(
                id=uuid.uuid4(),
                invoice_id=inv_paid_in_1.id,
                contract_id=c1.id,
                kind="REFUND",
                amount=Decimal("200000.00"),
                reason="Test refund adjustment",
                status="SETTLED",
                created_by=manager.id,
                settled_by=manager.id,
                settled_at=datetime(2026, 10, 5, tzinfo=timezone.utc),
            ),
        ]
    )
    db.session.commit()
    return manager, as_of


def test_dashboard_summary_matches_hand_calculated_fixture(db_app):
    with db_app.app_context():
        _manager, as_of = _seed_hand_calculated_fixture()

        start = time.perf_counter()
        summary = get_dashboard_summary(
            db.session,
            from_dt=datetime(2026, 10, 1, 0, 0, 0, tzinfo=timezone.utc),
            to_dt=datetime(2026, 10, 31, 23, 59, 59, 999999, tzinfo=timezone.utc),
            as_of=as_of,
        )
        elapsed = time.perf_counter() - start

        # 6 unique students (s1..s6); s1 has ACTIVE + RESERVED counted once; s7 ENDED excluded
        assert summary["student_count"] == 6
        # Occupied + reserved beds = 2 (room_partial) + 4 (room_full) = 6; capacity = 4 + 4 + 6 = 14
        assert summary["occupied_beds"] == 6
        assert summary["total_capacity"] == 14
        assert summary["occupancy_rate"] == pytest.approx(6 / 14, abs=1e-4)
        # Active non-maintenance rooms with remaining capacity: room_partial (2/4), room_empty (0/6)
        assert summary["available_rooms"] == 2
        assert summary["maintenance_rooms"] == 1
        # Payment buckets (VOID excluded)
        assert summary["payment_status"]["PAID"] == {"count": 3, "amount": Decimal("1750000.50")}
        assert summary["payment_status"]["UNPAID"] == {"count": 1, "amount": Decimal("300000.00")}
        assert summary["payment_status"]["OVERDUE"] == {"count": 1, "amount": Decimal("400000.00")}
        # Gross payments in [2026-10-01, 2026-10-31]: 1000000.00 + 250000.50 (refund NOT subtracted)
        assert summary["total_collected"] == Decimal("1250000.50")
        assert elapsed < 2.0


def test_dashboard_empty_database_returns_zero_metrics(db_app):
    with db_app.app_context():
        summary = get_dashboard_summary(db.session)
        assert summary["student_count"] == 0
        assert summary["occupied_beds"] == 0
        assert summary["total_capacity"] == 0
        assert summary["occupancy_rate"] == 0.0
        assert summary["available_rooms"] == 0
        assert summary["maintenance_rooms"] == 0
        assert summary["payment_status"]["PAID"] == {"count": 0, "amount": Decimal("0.00")}
        assert summary["payment_status"]["UNPAID"] == {"count": 0, "amount": Decimal("0.00")}
        assert summary["payment_status"]["OVERDUE"] == {"count": 0, "amount": Decimal("0.00")}
        assert summary["total_collected"] == Decimal("0.00")


def test_dashboard_service_validates_role_and_date_range(db_app):
    with db_app.app_context():
        student_actor = {"id": str(uuid.uuid4()), "role": ROLE_STUDENT}
        manager_actor = {"id": str(uuid.uuid4()), "role": ROLE_MANAGER}
        admin_actor = {"id": str(uuid.uuid4()), "role": ROLE_ADMIN}
        service = DashboardService()

        with pytest.raises(ForbiddenError):
            service.get_summary(actor=student_actor)

        with pytest.raises(ValueError, match="from"):
            service.get_summary(actor=manager_actor, date_from="2026-11-01", date_to="2026-10-01")

        result = service.get_summary(actor=admin_actor, date_from="2026-10-01", date_to="2026-10-31")
        assert result["period"]["from"] == "2026-10-01"
        assert result["period"]["to"] == "2026-10-31"
