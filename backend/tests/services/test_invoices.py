"""Service and calculation tests for student invoices and financial adjustments."""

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
from app.models.invoice import Invoice
from app.models.payment import FinancialAdjustment, PaymentEvent
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.auth.service import ConflictError
from app.modules.billing.calculations import (
    calculate_rent_per_student,
    calculate_water_fee_per_student,
    quantize_money,
)
from app.modules.billing.invoice_service import InvoiceService
from app.modules.billing.repository import BillingRepository
from app.security.permissions import ForbiddenError, UnauthorizedError
from app.services.unit_of_work import OptimisticLockError, UnitOfWork


# ---------------------------------------------------------------------------
# Pure unit tests: formula & Decimal/ROUND_HALF_UP rounding
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("room_total", "capacity", "expected"),
    [
        (Decimal("1200000.00"), 4, Decimal("300000.00")),
        (Decimal("1200000.00"), 6, Decimal("200000.00")),
        (Decimal("1200000.00"), 8, Decimal("150000.00")),
        # 1000 / 6 = 166.6666... -> ROUND_HALF_UP -> 166.67
        (Decimal("1000.00"), 6, Decimal("166.67")),
        # 100 / 6 = 16.6666... -> 16.67
        (Decimal("100.00"), 6, Decimal("16.67")),
        # 10 / 8 = 1.25 exact
        (Decimal("10.00"), 8, Decimal("1.25")),
        # 0.02 / 4 = 0.005 -> ROUND_HALF_UP -> 0.01 (not banker's rounding 0.00)
        (Decimal("0.02"), 4, Decimal("0.01")),
        # 0.00 / 4 = 0.00
        (Decimal("0.00"), 4, Decimal("0.00")),
    ],
)
def test_calculate_rent_per_student_uses_decimal_half_up_rounding(
    room_total, capacity, expected
):
    result = calculate_rent_per_student(room_total, capacity)
    assert isinstance(result, Decimal)
    assert result == expected
    assert result.as_tuple().exponent == -2


@pytest.mark.parametrize("invalid_capacity", [0, -4, 3, 5, 7, 10, True, False, 4.0, "4"])
def test_calculate_rent_per_student_rejects_unsupported_capacity(invalid_capacity):
    with pytest.raises(ValueError, match="capacity"):
        calculate_rent_per_student(Decimal("1000.00"), invalid_capacity)


def test_calculate_rent_per_student_rejects_negative_price():
    with pytest.raises(ValueError, match="negative|non-negative"):
        calculate_rent_per_student(Decimal("-0.01"), 4)


def test_calculate_water_fee_per_student_is_fixed_and_rounded():
    assert calculate_water_fee_per_student(Decimal("150000")) == Decimal("150000.00")
    assert calculate_water_fee_per_student(Decimal("90.005")) == Decimal("90.01")
    assert calculate_water_fee_per_student(Decimal("0")) == Decimal("0.00")
    with pytest.raises(ValueError):
        calculate_water_fee_per_student(Decimal("-1.00"))


def test_quantize_money_rejects_non_finite_negative_and_overflow():
    for bad in (Decimal("-0.01"), Decimal("NaN"), Decimal("Infinity"), Decimal("10000000000.00")):
        with pytest.raises(ValueError):
            quantize_money(bad)
    assert quantize_money(Decimal("9999999999.99")) == Decimal("9999999999.99")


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


def _seed_contract(
    session,
    *,
    capacity: int = 6,
    room_total_price: Decimal = Decimal("1000.00"),
    water_fee: Decimal = Decimal("90.00"),
):
    manager = _account(session, "MANAGER")
    admin = _account(session, "ADMIN")
    student_user = _account(session, "STUDENT")
    other_student_user = _account(session, "STUDENT")
    student = Student(
        id=uuid.uuid4(),
        user_id=student_user.id,
        student_code=f"S-{uuid.uuid4().hex[:8]}",
        cccd=f"{uuid.uuid4().int % 10**16:016d}",
        full_name="Billing Test Student",
        date_of_birth=date(2003, 5, 10),
        gender="FEMALE",
        phone_number="0900000001",
        address="Test Dorm",
        faculty="CS",
        class_name="CS01",
        academic_year="2026",
        is_deleted=False,
    )
    other_student = Student(
        id=uuid.uuid4(),
        user_id=other_student_user.id,
        student_code=f"S-{uuid.uuid4().hex[:8]}",
        cccd=f"{uuid.uuid4().int % 10**16:016d}",
        full_name="Other Student",
        date_of_birth=date(2003, 6, 11),
        gender="FEMALE",
        phone_number="0900000002",
        address="Test Dorm",
        faculty="CS",
        class_name="CS01",
        academic_year="2026",
        is_deleted=False,
    )
    zone = Zone(
        id=uuid.uuid4(),
        code=f"Z-{uuid.uuid4().hex[:6]}",
        name="Zone A",
        status="ACTIVE",
        is_deleted=False,
    )
    session.add_all([student, other_student, zone])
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
        capacity=capacity,
        operational_status="ACTIVE",
        version_id=1,
        is_deleted=False,
    )
    today = date.today()
    period = StayPeriod(
        id=uuid.uuid4(),
        name="Spring 2026",
        starts_on=today - timedelta(days=10),
        ends_on=today + timedelta(days=80),
        status="OPEN",
        room_total_price=room_total_price,
        water_fee_per_student=water_fee,
        created_by=manager.id,
    )
    session.add_all([room, period])
    session.flush()
    app_row = Application(
        id=uuid.uuid4(),
        student_id=student.id,
        stay_period_id=period.id,
        desired_capacity=capacity,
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
        status="ACTIVE",
        starts_on=period.starts_on,
        ends_on=period.ends_on,
        version_id=1,
    )
    session.add(contract)
    session.flush()
    stay = RoomStay(
        id=uuid.uuid4(),
        contract_id=contract.id,
        room_id=room.id,
        status="OCCUPIED",
        starts_on=period.starts_on,
        ends_on=None,
        created_by=manager.id,
    )
    session.add(stay)
    session.commit()
    return {
        "manager": {"id": manager.id, "role": "MANAGER"},
        "admin": {"id": admin.id, "role": "ADMIN"},
        "student_actor": {"id": student_user.id, "role": "STUDENT"},
        "other_student_actor": {"id": other_student_user.id, "role": "STUDENT"},
        "student_id": student.id,
        "other_student_id": other_student.id,
        "room_id": room.id,
        "period_id": period.id,
        "contract_id": contract.id,
        "period_starts_on": period.starts_on,
        "period_ends_on": period.ends_on,
    }


def _service(session) -> InvoiceService:
    return InvoiceService(repo=BillingRepository(session=session), session=session)


def test_create_rent_and_water_invoices_compute_amounts_server_side(session):
    ctx = _seed_contract(
        session,
        capacity=6,
        room_total_price=Decimal("1000.00"),
        water_fee=Decimal("90.00"),
    )
    due_at = datetime.now(timezone.utc) + timedelta(days=7)
    svc = _service(session)

    with UnitOfWork(session):
        rent = svc.create_invoice(
            actor=ctx["manager"],
            data={
                "contract_id": str(ctx["contract_id"]),
                "type": "RENT",
                "due_at": due_at.isoformat(),
            },
        )
        water = svc.create_invoice(
            actor=ctx["manager"],
            data={
                "contract_id": str(ctx["contract_id"]),
                "type": "WATER",
                "due_at": due_at.isoformat(),
            },
        )

    session.expunge_all()
    persisted_rent = session.get(Invoice, rent.id)
    persisted_water = session.get(Invoice, water.id)
    assert persisted_rent.amount == Decimal("166.67")
    assert persisted_rent.student_id == ctx["student_id"]
    assert persisted_rent.room_id is None
    assert persisted_rent.billing_month is None
    assert persisted_rent.status == "UNPAID"
    assert persisted_rent.paid_at is None
    assert persisted_rent.version_id == 1

    assert persisted_water.amount == Decimal("90.00")
    assert persisted_water.student_id == ctx["student_id"]
    assert persisted_water.room_id is None

    for inv_id in (rent.id, water.id):
        assert (
            session.query(EntityVersion)
            .filter_by(entity_type="INVOICE", entity_id=inv_id, version_no=1)
            .count()
            == 1
        )
        assert (
            session.query(AuditEvent)
            .filter_by(entity_type="INVOICE", record_id=inv_id, action="CREATE")
            .count()
            == 1
        )


def test_create_rent_invoice_rejects_client_override_amount(session):
    ctx = _seed_contract(session)
    due_at = datetime.now(timezone.utc) + timedelta(days=7)

    with pytest.raises(ValueError, match="amount"):
        _service(session).create_invoice(
            actor=ctx["manager"],
            data={
                "contract_id": str(ctx["contract_id"]),
                "type": "RENT",
                "amount": "1.00",
                "due_at": due_at.isoformat(),
            },
        )
    assert session.query(Invoice).count() == 0


def test_create_electricity_invoice_via_generic_endpoint_is_rejected(session):
    ctx = _seed_contract(session)
    due_at = datetime.now(timezone.utc) + timedelta(days=7)

    with pytest.raises(ValueError, match="ELECTRICITY|meter"):
        _service(session).create_invoice(
            actor=ctx["manager"],
            data={
                "contract_id": str(ctx["contract_id"]),
                "type": "ELECTRICITY",
                "due_at": due_at.isoformat(),
            },
        )
    assert session.query(Invoice).count() == 0


def test_create_other_invoice_requires_amount_and_reason(session):
    ctx = _seed_contract(session)
    due_at = datetime.now(timezone.utc) + timedelta(days=7)
    svc = _service(session)

    with pytest.raises(ValueError, match="amount"):
        svc.create_invoice(
            actor=ctx["manager"],
            data={
                "contract_id": str(ctx["contract_id"]),
                "type": "OTHER",
                "reason": "Replacement key",
                "due_at": due_at.isoformat(),
            },
        )
    with pytest.raises(ValueError, match="reason"):
        svc.create_invoice(
            actor=ctx["manager"],
            data={
                "contract_id": str(ctx["contract_id"]),
                "type": "OTHER",
                "amount": "50.00",
                "due_at": due_at.isoformat(),
            },
        )
    with UnitOfWork(session):
        other = svc.create_invoice(
            actor=ctx["admin"],
            data={
                "contract_id": str(ctx["contract_id"]),
                "type": "OTHER",
                "amount": "50.00",
                "reason": "Replacement room key",
                "due_at": due_at.isoformat(),
            },
        )
    assert session.get(Invoice, other.id).amount == Decimal("50.00")


def test_invoice_create_requires_manager_or_admin(session):
    ctx = _seed_contract(session)
    due_at = datetime.now(timezone.utc) + timedelta(days=7)
    payload = {
        "contract_id": str(ctx["contract_id"]),
        "type": "RENT",
        "due_at": due_at.isoformat(),
    }

    with pytest.raises(UnauthorizedError):
        _service(session).create_invoice(actor=None, data=payload)
    with pytest.raises(ForbiddenError):
        _service(session).create_invoice(actor=ctx["student_actor"], data=payload)


def test_void_invoice_checks_version_reason_and_paid_status(session):
    ctx = _seed_contract(session)
    due_at = datetime.now(timezone.utc) + timedelta(days=7)
    svc = _service(session)

    with UnitOfWork(session):
        inv = svc.create_invoice(
            actor=ctx["manager"],
            data={
                "contract_id": str(ctx["contract_id"]),
                "type": "RENT",
                "due_at": due_at.isoformat(),
            },
        )
        inv_id = inv.id

    with pytest.raises(ValueError, match="reason"):
        svc.void_invoice(
            actor=ctx["manager"],
            invoice_id=inv_id,
            expected_version=1,
            reason="  ",
        )

    with pytest.raises(OptimisticLockError):
        svc.void_invoice(
            actor=ctx["manager"],
            invoice_id=inv_id,
            expected_version=99,
            reason="Stale version",
        )

    with UnitOfWork(session):
        voided = svc.void_invoice(
            actor=ctx["manager"],
            invoice_id=inv_id,
            expected_version=1,
            reason="Duplicate billing entry",
        )
    assert voided.status == "VOID"
    assert voided.version_id == 2
    assert (
        session.query(EntityVersion)
        .filter_by(entity_type="INVOICE", entity_id=inv_id)
        .count()
        == 2
    )
    assert (
        session.query(AuditEvent)
        .filter_by(entity_type="INVOICE", record_id=inv_id, action="VOID")
        .count()
        == 1
    )

    with pytest.raises(ConflictError):
        svc.void_invoice(
            actor=ctx["manager"],
            invoice_id=inv_id,
            expected_version=2,
            reason="Already void",
        )


def test_void_paid_invoice_is_denied_and_adjust_preserves_payment(session):
    ctx = _seed_contract(session)
    paid_at = datetime.now(timezone.utc)
    invoice = Invoice(
        id=uuid.uuid4(),
        contract_id=ctx["contract_id"],
        student_id=ctx["student_id"],
        room_id=None,
        type="RENT",
        period_start=ctx["period_starts_on"],
        period_end=ctx["period_ends_on"],
        billing_month=None,
        amount=Decimal("250.00"),
        status="PAID",
        due_at=paid_at + timedelta(days=7),
        paid_at=paid_at,
        version_id=1,
    )
    session.add(invoice)
    session.flush()
    payment = PaymentEvent(
        id=uuid.uuid4(),
        invoice_id=invoice.id,
        amount=Decimal("250.00"),
        paid_at=paid_at,
        recorded_by=ctx["manager"]["id"],
    )
    session.add(payment)
    session.commit()

    svc = _service(session)
    with pytest.raises(ConflictError, match="paid"):
        svc.void_invoice(
            actor=ctx["manager"],
            invoice_id=invoice.id,
            expected_version=1,
            reason="Cannot void paid",
        )

    with UnitOfWork(session):
        adj = svc.adjust_invoice(
            actor=ctx["manager"],
            invoice_id=invoice.id,
            expected_version=1,
            kind="REFUND",
            amount=Decimal("50.00"),
            reason="Overcharge correction",
        )
        adj_id = adj.id

    session.expunge_all()
    assert session.get(Invoice, invoice.id).status == "PAID"
    assert session.get(Invoice, invoice.id).amount == Decimal("250.00")
    assert session.query(PaymentEvent).filter_by(invoice_id=invoice.id).count() == 1
    persisted_adj = session.get(FinancialAdjustment, adj_id)
    assert (persisted_adj.kind, persisted_adj.amount, persisted_adj.status) == (
        "REFUND",
        Decimal("50.00"),
        "PENDING",
    )

    # Only Manager may settle an adjustment
    with pytest.raises(ForbiddenError):
        svc.settle_adjustment(actor=ctx["admin"], adjustment_id=adj_id)
    with pytest.raises(ForbiddenError):
        svc.settle_adjustment(actor=ctx["student_actor"], adjustment_id=adj_id)

    with UnitOfWork(session):
        settled = svc.settle_adjustment(actor=ctx["manager"], adjustment_id=adj_id)
    assert settled.status == "SETTLED"
    assert settled.settled_at is not None
    assert settled.settled_by == ctx["manager"]["id"]


def test_student_can_only_read_own_invoices(session):
    ctx = _seed_contract(session)
    due_at = datetime.now(timezone.utc) + timedelta(days=7)
    svc = _service(session)

    with UnitOfWork(session):
        inv = svc.create_invoice(
            actor=ctx["manager"],
            data={
                "contract_id": str(ctx["contract_id"]),
                "type": "RENT",
                "due_at": due_at.isoformat(),
            },
        )
        inv_id = inv.id

    own_items, own_total = svc.list_invoices(actor=ctx["student_actor"])
    assert own_total == 1
    assert own_items[0].id == inv_id
    assert svc.get_invoice(actor=ctx["student_actor"], invoice_id=inv_id).id == inv_id

    other_items, other_total = svc.list_invoices(actor=ctx["other_student_actor"])
    assert other_total == 0
    assert other_items == []
    with pytest.raises(ForbiddenError):
        svc.get_invoice(actor=ctx["other_student_actor"], invoice_id=inv_id)


def test_invoice_create_rolls_back_on_injected_snapshot_failure(session):
    ctx = _seed_contract(session)
    due_at = datetime.now(timezone.utc) + timedelta(days=7)
    svc = _service(session)

    with pytest.raises(IntegrityError):
        with UnitOfWork(session):
            inv = svc.create_invoice(
                actor=ctx["manager"],
                data={
                    "contract_id": str(ctx["contract_id"]),
                    "type": "RENT",
                    "due_at": due_at.isoformat(),
                },
            )
            session.add(
                EntityVersion(
                    id=uuid.uuid4(),
                    entity_type="INVOICE",
                    entity_id=inv.id,
                    version_no=1,
                    snapshot_schema_version=1,
                    snapshot_json={},
                    actor_id=ctx["manager"]["id"],
                    reason="duplicate version fault injection",
                )
            )

    session.expunge_all()
    assert session.query(Invoice).count() == 0
    assert session.query(EntityVersion).filter_by(entity_type="INVOICE").count() == 0
    assert session.query(AuditEvent).filter_by(entity_type="INVOICE").count() == 0
