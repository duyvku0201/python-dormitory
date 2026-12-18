"""API and service tests for version history, snapshot restore, and audit events."""

from datetime import date, datetime, timezone
from decimal import Decimal
import uuid

from app.extensions import db
from app.models.account import UserAccount
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.history import AuditEvent, EntityVersion
from app.models.invoice import Invoice
from app.models.payment import PaymentEvent
from app.security.sessions import CSRF_TOKEN_KEY, SESSION_ROLE_KEY, SESSION_USER_ID_KEY
from app.services.versioning import build_snapshot, record_version
from tests.services.test_room_allocation import _seed_active_resident


def _login_as(client, user_id, role):
    with client.session_transaction() as sess:
        sess[SESSION_USER_ID_KEY] = str(user_id)
        sess[SESSION_ROLE_KEY] = role
        sess[CSRF_TOKEN_KEY] = "test-csrf"


def _seed_history_data(db_app):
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
        student = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"stu-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="STUDENT",
            status="ACTIVE",
        )
        zone = Zone(id=uuid.uuid4(), code=f"Z{uuid.uuid4().hex[:4]}", name="Zone H", gender_designation="MALE")
        db.session.add_all([admin, manager, student, zone])
        db.session.flush()
        floor = Floor(id=uuid.uuid4(), zone_id=zone.id, code="F1", name="Floor 1")
        db.session.add(floor)
        db.session.flush()
        room = Room(id=uuid.uuid4(), floor_id=floor.id, code="501", capacity=4, operational_status="ACTIVE", version_id=1)
        db.session.add(room)
        db.session.flush()

        # Version 1 snapshot
        record_version(
            session=db.session,
            entity_type="ROOM",
            entity_id=room.id,
            version_no=1,
            snapshot=build_snapshot(room),
            actor_id=manager.id,
            reason="Initial room creation",
        )
        # Mutate to version 2
        room.operational_status = "MAINTENANCE"
        room.version_id = 2
        record_version(
            session=db.session,
            entity_type="ROOM",
            entity_id=room.id,
            version_no=2,
            snapshot=build_snapshot(room),
            actor_id=manager.id,
            reason="Scheduled maintenance",
        )

        # Also create a PAID invoice to verify restore cannot erase payment
        invoice = Invoice(
            id=uuid.uuid4(),
            room_id=room.id,
            type="ELECTRICITY",
            period_start=date(2026, 9, 1),
            period_end=date(2026, 9, 30),
            billing_month=date(2026, 9, 1),
            amount=Decimal("100000.00"),
            status="UNPAID",
            due_at=datetime(2026, 10, 5, tzinfo=timezone.utc),
            version_id=1,
        )
        db.session.add(invoice)
        db.session.flush()
        record_version(
            session=db.session,
            entity_type="INVOICE",
            entity_id=invoice.id,
            version_no=1,
            snapshot=build_snapshot(invoice),
            actor_id=manager.id,
            reason="Issued bill",
        )
        invoice.status = "PAID"
        invoice.paid_at = datetime(2026, 10, 1, tzinfo=timezone.utc)
        invoice.version_id = 2
        payment = PaymentEvent(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            amount=Decimal("100000.00"),
            paid_at=invoice.paid_at,
            recorded_by=manager.id,
        )
        db.session.add(payment)
        db.session.commit()
        return {
            "admin_id": str(admin.id),
            "manager_id": str(manager.id),
            "student_id": str(student.id),
            "room_id": str(room.id),
            "invoice_id": str(invoice.id),
            "payment_id": str(payment.id),
        }


def test_history_routes_require_authentication(db_client):
    assert db_client.get("/api/v1/history/ROOM/r-id/versions").status_code == 401
    assert db_client.get("/api/v1/history/ROOM/r-id/versions/1").status_code == 401
    assert db_client.post("/api/v1/history/ROOM/r-id/restore", json={}).status_code == 401
    assert db_client.get("/api/v1/audit-events").status_code == 401


def test_manager_can_list_read_and_restore_room_snapshot_as_new_version(db_app, db_client):
    ctx = _seed_history_data(db_app)
    _login_as(db_client, ctx["manager_id"], "MANAGER")

    list_resp = db_client.get(f"/api/v1/history/ROOM/{ctx['room_id']}/versions")
    assert list_resp.status_code == 200
    assert [v["version_no"] for v in list_resp.get_json()["items"]] == [2, 1]

    detail_resp = db_client.get(f"/api/v1/history/ROOM/{ctx['room_id']}/versions/1")
    assert detail_resp.status_code == 200
    assert detail_resp.get_json()["version"]["snapshot_json"]["operational_status"] == "ACTIVE"

    restore_resp = db_client.post(
        f"/api/v1/history/ROOM/{ctx['room_id']}/restore",
        json={"version_no": 1, "expected_version": 2, "reason": "Maintenance finished"},
    )
    assert restore_resp.status_code == 200
    assert restore_resp.get_json()["version_id"] == 3

    with db_app.app_context():
        room = db.session.get(Room, uuid.UUID(ctx["room_id"]))
        assert room.operational_status == "ACTIVE"
        assert room.version_id == 3
        assert db.session.query(EntityVersion).filter_by(entity_type="ROOM", entity_id=room.id).count() == 3


def test_restore_paid_invoice_to_unpaid_is_rejected_and_preserves_payment(db_app, db_client):
    ctx = _seed_history_data(db_app)
    _login_as(db_client, ctx["manager_id"], "MANAGER")

    resp = db_client.post(
        f"/api/v1/history/INVOICE/{ctx['invoice_id']}/restore",
        json={"version_no": 1, "expected_version": 2, "reason": "Try rollback paid"},
    )
    assert resp.status_code == 409

    with db_app.app_context():
        assert db.session.get(PaymentEvent, uuid.UUID(ctx["payment_id"])) is not None
        assert db.session.get(Invoice, uuid.UUID(ctx["invoice_id"])).status == "PAID"


def test_restore_paid_invoice_cannot_change_settled_amount(db_app, db_client):
    ctx = _seed_history_data(db_app)
    with db_app.app_context():
        invoice = db.session.get(Invoice, uuid.UUID(ctx["invoice_id"]))
        snapshot = build_snapshot(invoice)
        snapshot["amount"] = "1.00"
        record_version(
            session=db.session, entity_type="INVOICE", entity_id=invoice.id,
            version_no=2, snapshot=snapshot, actor_id=uuid.UUID(ctx["manager_id"]),
            reason="Synthetic historical snapshot",
        )
        db.session.commit()
    _login_as(db_client, ctx["manager_id"], "MANAGER")
    response = db_client.post(
        f"/api/v1/history/INVOICE/{ctx['invoice_id']}/restore",
        json={"version_no": 2, "expected_version": 2, "reason": "Attempt to change settled amount"},
    )
    assert response.status_code == 409
    with db_app.app_context():
        assert db.session.get(Invoice, uuid.UUID(ctx["invoice_id"])).amount == Decimal("100000.00")
        assert db.session.get(PaymentEvent, uuid.UUID(ctx["payment_id"])).amount == Decimal("100000.00")


def test_restore_room_cannot_reduce_capacity_below_occupancy(db_app, db_client):
    ctx = _seed_history_data(db_app)
    with db_app.app_context():
        room = db.session.get(Room, uuid.UUID(ctx["room_id"]))
        manager = db.session.get(UserAccount, uuid.UUID(ctx["manager_id"]))
        room.capacity = 6
        db.session.flush()
        for _ in range(5):
            _seed_active_resident(room, "MALE", manager)
        db.session.commit()
    _login_as(db_client, ctx["manager_id"], "MANAGER")
    response = db_client.post(
        f"/api/v1/history/ROOM/{ctx['room_id']}/restore",
        json={"version_no": 1, "expected_version": 2, "reason": "Attempt to reduce capacity"},
    )
    assert response.status_code == 409
    with db_app.app_context():
        assert db.session.get(Room, uuid.UUID(ctx["room_id"])).capacity == 6


def test_restore_contract_cannot_reverse_lifecycle_without_workflow(db_app, db_client):
    ctx = _seed_history_data(db_app)
    with db_app.app_context():
        room = db.session.get(Room, uuid.UUID(ctx["room_id"]))
        manager = db.session.get(UserAccount, uuid.UUID(ctx["manager_id"]))
        student = _seed_active_resident(room, "MALE", manager)
        contract = db.session.query(Contract).filter_by(student_id=student.id).one()
        record_version(session=db.session, entity_type="CONTRACT", entity_id=contract.id,
                       version_no=1, snapshot=build_snapshot(contract), actor_id=manager.id,
                       reason="Reserved")
        contract.status = "ACTIVE"
        contract.version_id = 2
        db.session.query(RoomStay).filter_by(contract_id=contract.id).one().status = "OCCUPIED"
        record_version(session=db.session, entity_type="CONTRACT", entity_id=contract.id,
                       version_no=2, snapshot=build_snapshot(contract), actor_id=manager.id,
                       reason="Activated")
        contract_id = str(contract.id)
        db.session.commit()
    _login_as(db_client, ctx["manager_id"], "MANAGER")
    response = db_client.post(
        f"/api/v1/history/CONTRACT/{contract_id}/restore",
        json={"version_no": 1, "expected_version": 2, "reason": "Attempt lifecycle reversal"},
    )
    assert response.status_code == 409
    with db_app.app_context():
        assert db.session.get(Contract, uuid.UUID(contract_id)).status == "ACTIVE"


def test_student_denied_history_and_only_admin_can_read_audit_events(db_app, db_client):
    ctx = _seed_history_data(db_app)

    _login_as(db_client, ctx["student_id"], "STUDENT")
    assert db_client.get(f"/api/v1/history/ROOM/{ctx['room_id']}/versions").status_code == 403
    assert db_client.get("/api/v1/audit-events").status_code == 403

    _login_as(db_client, ctx["manager_id"], "MANAGER")
    assert db_client.get("/api/v1/audit-events").status_code == 403

    _login_as(db_client, ctx["admin_id"], "ADMIN")
    assert db_client.get("/api/v1/audit-events").status_code == 200
