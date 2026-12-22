"""API tests for billing, meter-reading, and financial-adjustment endpoints."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.period import ElectricityTariff, StayPeriod
from app.models.student import Student
from app.security.sessions import SESSION_ROLE_KEY, SESSION_USER_ID_KEY


def _login_as(client, user_id, role: str) -> None:
    with client.session_transaction() as sess:
        sess[SESSION_USER_ID_KEY] = str(user_id)
        sess[SESSION_ROLE_KEY] = role


def _seed_billing_fixture(db_app):
    with db_app.app_context():
        manager = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"mgr-{uuid.uuid4().hex[:8]}@example.test",
            password_hash="test-hash",
            role="MANAGER",
            status="ACTIVE",
            is_deleted=False,
        )
        admin = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"adm-{uuid.uuid4().hex[:8]}@example.test",
            password_hash="test-hash",
            role="ADMIN",
            status="ACTIVE",
            is_deleted=False,
        )
        student_user = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"stu-{uuid.uuid4().hex[:8]}@example.test",
            password_hash="test-hash",
            role="STUDENT",
            status="ACTIVE",
            is_deleted=False,
        )
        outsider_user = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"out-{uuid.uuid4().hex[:8]}@example.test",
            password_hash="test-hash",
            role="STUDENT",
            status="ACTIVE",
            is_deleted=False,
        )
        db.session.add_all([manager, admin, student_user, outsider_user])
        db.session.flush()

        student = Student(
            id=uuid.uuid4(),
            user_id=student_user.id,
            student_code=f"S-{uuid.uuid4().hex[:8]}",
            cccd=f"{uuid.uuid4().int % 10**16:016d}",
            full_name="API Student",
            date_of_birth=date(2004, 2, 2),
            gender="FEMALE",
            phone_number="0911111111",
            address="Dorm",
            faculty="SE",
            class_name="SE01",
            academic_year="2026",
            is_deleted=False,
        )
        outsider = Student(
            id=uuid.uuid4(),
            user_id=outsider_user.id,
            student_code=f"S-{uuid.uuid4().hex[:8]}",
            cccd=f"{uuid.uuid4().int % 10**16:016d}",
            full_name="Outsider Student",
            date_of_birth=date(2004, 3, 3),
            gender="FEMALE",
            phone_number="0922222222",
            address="Dorm",
            faculty="SE",
            class_name="SE01",
            academic_year="2026",
            is_deleted=False,
        )
        zone = Zone(
            id=uuid.uuid4(),
            code=f"Z-{uuid.uuid4().hex[:6]}",
            name="Zone API",
            status="ACTIVE",
            is_deleted=False,
        )
        period = StayPeriod(
            id=uuid.uuid4(),
            name="API Period 2026",
            starts_on=date(2026, 2, 1),
            ends_on=date(2026, 6, 30),
            status="OPEN",
            room_total_price=Decimal("1000.00"),
            water_fee_per_student=Decimal("90.00"),
            created_by=manager.id,
        )
        db.session.add_all([student, outsider, zone, period])
        db.session.flush()
        floor = Floor(
            id=uuid.uuid4(),
            zone_id=zone.id,
            code="1",
            name="Floor 1",
            status="ACTIVE",
            is_deleted=False,
        )
        tariff = ElectricityTariff(
            id=uuid.uuid4(),
            stay_period_id=period.id,
            effective_month=date(2026, 2, 1),
            unit_price=Decimal("3200.00"),
            created_by=manager.id,
        )
        db.session.add_all([floor, tariff])
        db.session.flush()
        room = Room(
            id=uuid.uuid4(),
            floor_id=floor.id,
            code="101",
            capacity=6,
            operational_status="ACTIVE",
            version_id=1,
            is_deleted=False,
        )
        db.session.add(room)
        db.session.flush()
        application = Application(
            id=uuid.uuid4(),
            student_id=student.id,
            stay_period_id=period.id,
            desired_capacity=6,
            status="APPROVED",
            version_id=1,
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
            starts_on=date(2026, 2, 1),
            ends_on=date(2026, 6, 30),
            version_id=1,
        )
        db.session.add(contract)
        db.session.flush()
        stay = RoomStay(
            id=uuid.uuid4(),
            contract_id=contract.id,
            room_id=room.id,
            status="OCCUPIED",
            starts_on=date(2026, 2, 1),
            ends_on=None,
            created_by=manager.id,
        )
        db.session.add(stay)
        db.session.commit()
        return {
            "manager_id": str(manager.id),
            "admin_id": str(admin.id),
            "student_user_id": str(student_user.id),
            "student_id": str(student.id),
            "outsider_user_id": str(outsider_user.id),
            "room_id": str(room.id),
            "period_id": str(period.id),
            "contract_id": str(contract.id),
        }


def test_billing_routes_require_authentication(db_client):
    assert db_client.get("/api/v1/invoices").status_code == 401
    assert db_client.post("/api/v1/invoices", json={}).status_code == 401
    assert db_client.get("/api/v1/invoices/inv-id").status_code == 401
    assert db_client.post("/api/v1/invoices/inv-id/void", json={}).status_code == 401
    assert db_client.post("/api/v1/invoices/inv-id/adjust", json={}).status_code == 401
    assert db_client.post("/api/v1/rooms/room-id/meter-readings", json={}).status_code == 401
    assert db_client.get("/api/v1/rooms/room-id/meter-readings").status_code == 401
    assert db_client.get("/api/v1/electricity-bills").status_code == 401
    assert (
        db_client.post("/api/v1/contracts/contract-id/financial-adjustments", json={}).status_code
        == 401
    )
    assert (
        db_client.post("/api/v1/financial-adjustments/adj-id/settle", json={}).status_code
        == 401
    )


def test_billing_routes_are_registered_and_reject_unauthenticated_without_db(app):
    """Verify all Task 11 endpoints return 401 JSON errors before validation/DB access."""
    client = app.test_client()
    endpoints = [
        ("GET", "/api/v1/invoices", None),
        ("POST", "/api/v1/invoices", {}),
        ("GET", "/api/v1/invoices/not-a-uuid", None),
        ("POST", "/api/v1/invoices/not-a-uuid/void", {}),
        ("POST", "/api/v1/invoices/not-a-uuid/adjust", {}),
        ("POST", "/api/v1/rooms/not-a-uuid/meter-readings", {}),
        ("GET", "/api/v1/rooms/not-a-uuid/meter-readings", None),
        ("GET", "/api/v1/electricity-bills", None),
        ("POST", "/api/v1/contracts/not-a-uuid/financial-adjustments", {}),
        ("POST", "/api/v1/financial-adjustments/not-a-uuid/settle", {}),
    ]
    for method, path, payload in endpoints:
        resp = client.open(path, method=method, json=payload)
        assert resp.status_code == 401, f"{method} {path} returned {resp.status_code}"
        assert resp.get_json()["error"]["code"] == "unauthorized"


def test_manager_can_create_void_invoice_and_student_scope_is_enforced(db_app, db_client):
    fx = _seed_billing_fixture(db_app)
    due_at = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()

    _login_as(db_client, fx["manager_id"], "MANAGER")
    create_resp = db_client.post(
        "/api/v1/invoices",
        json={"contract_id": fx["contract_id"], "type": "RENT", "due_at": due_at},
    )
    assert create_resp.status_code == 201
    inv = create_resp.get_json()["invoice"]
    assert inv["amount"] == "166.67"
    assert inv["owner_type"] == "STUDENT"
    assert inv["status"] == "UNPAID"
    assert inv["version_id"] == 1

    # Outsider student cannot read or create
    _login_as(db_client, fx["outsider_user_id"], "STUDENT")
    assert db_client.get(f"/api/v1/invoices/{inv['id']}").status_code == 403
    assert db_client.get("/api/v1/invoices").get_json()["total"] == 0
    assert (
        db_client.post(
            "/api/v1/invoices",
            json={"contract_id": fx["contract_id"], "type": "RENT", "due_at": due_at},
        ).status_code
        == 403
    )

    # Owning student can read own invoice
    _login_as(db_client, fx["student_user_id"], "STUDENT")
    own_resp = db_client.get(f"/api/v1/invoices/{inv['id']}")
    assert own_resp.status_code == 200
    assert own_resp.get_json()["invoice"]["id"] == inv["id"]

    # Manager voids with stale version -> 409, then valid version -> 200
    _login_as(db_client, fx["manager_id"], "MANAGER")
    stale_resp = db_client.post(
        f"/api/v1/invoices/{inv['id']}/void",
        json={"expected_version": 9, "reason": "Stale test"},
    )
    assert stale_resp.status_code == 409
    void_resp = db_client.post(
        f"/api/v1/invoices/{inv['id']}/void",
        json={"expected_version": 1, "reason": "Cancelled entry"},
    )
    assert void_resp.status_code == 200
    assert void_resp.get_json()["invoice"]["status"] == "VOID"
    assert void_resp.get_json()["invoice"]["version_id"] == 2


def test_meter_reading_endpoint_creates_room_electricity_bill_with_residents(db_app, db_client):
    fx = _seed_billing_fixture(db_app)
    due_at = datetime(2026, 5, 10, 17, 0, tzinfo=timezone.utc).isoformat()

    # Student denied from recording meter readings or listing all electricity bills
    _login_as(db_client, fx["student_user_id"], "STUDENT")
    assert (
        db_client.post(
            f"/api/v1/rooms/{fx['room_id']}/meter-readings",
            json={
                "billing_month": "2026-04-01",
                "start_kwh": 100,
                "end_kwh": 150,
                "due_at": due_at,
                "stay_period_id": fx["period_id"],
            },
        ).status_code
        == 403
    )
    assert db_client.get("/api/v1/electricity-bills").status_code == 403

    # Manager records meter reading
    _login_as(db_client, fx["manager_id"], "MANAGER")
    bad_resp = db_client.post(
        f"/api/v1/rooms/{fx['room_id']}/meter-readings",
        json={
            "billing_month": "2026-04-01",
            "start_kwh": 200,
            "end_kwh": 100,
            "due_at": due_at,
            "stay_period_id": fx["period_id"],
        },
    )
    assert bad_resp.status_code == 400

    resp = db_client.post(
        f"/api/v1/rooms/{fx['room_id']}/meter-readings",
        json={
            "billing_month": "2026-04-01",
            "start_kwh": 100,
            "end_kwh": 125,
            "due_at": due_at,
            "stay_period_id": fx["period_id"],
        },
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["invoice"]["type"] == "ELECTRICITY"
    assert body["invoice"]["owner_type"] == "ROOM"
    assert body["invoice"]["room_id"] == fx["room_id"]
    assert body["invoice"]["student_id"] is None
    assert body["invoice"]["amount"] == "80000.00"  # 25 * 3200.00
    assert body["meter_reading"]["unit_price"] == "3200.00"
    assert body["meter_reading"]["usage_kwh"] == 25
    assert [r["student_id"] for r in body["residents"]] == [fx["student_id"]]
    assert "amount_owed" not in body["residents"][0]

    # Duplicate room/month rejected with 409
    dup_resp = db_client.post(
        f"/api/v1/rooms/{fx['room_id']}/meter-readings",
        json={
            "billing_month": "2026-04-01",
            "start_kwh": 125,
            "end_kwh": 150,
            "due_at": due_at,
            "stay_period_id": fx["period_id"],
        },
    )
    assert dup_resp.status_code == 409

    # List endpoints return created bill & reading
    bills_resp = db_client.get("/api/v1/electricity-bills")
    assert bills_resp.status_code == 200
    assert bills_resp.get_json()["total"] == 1
    readings_resp = db_client.get(f"/api/v1/rooms/{fx['room_id']}/meter-readings")
    assert readings_resp.status_code == 200
    assert readings_resp.get_json()["total"] == 1


def test_financial_adjustment_create_and_manager_only_settle(db_app, db_client):
    fx = _seed_billing_fixture(db_app)

    _login_as(db_client, fx["admin_id"], "ADMIN")
    create_resp = db_client.post(
        f"/api/v1/contracts/{fx['contract_id']}/financial-adjustments",
        json={"kind": "CHARGE", "amount": "75.00", "reason": "Damaged lamp"},
    )
    assert create_resp.status_code == 201
    adj = create_resp.get_json()["adjustment"]
    assert adj["status"] == "PENDING"

    # Admin cannot settle (Dormitory Manager only per API spec)
    assert db_client.post(f"/api/v1/financial-adjustments/{adj['id']}/settle", json={}).status_code == 403

    _login_as(db_client, fx["manager_id"], "MANAGER")
    settle_resp = db_client.post(
        f"/api/v1/financial-adjustments/{adj['id']}/settle",
        json={},
    )
    assert settle_resp.status_code == 200
    assert settle_resp.get_json()["adjustment"]["status"] == "SETTLED"
