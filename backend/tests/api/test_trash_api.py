"""API and service tests for listing and restoring soft-deleted master data."""

from datetime import datetime, timezone
import uuid

from app.extensions import db
from app.models.account import UserAccount
from app.models.facility import Floor, Room, Zone
from app.security.sessions import CSRF_TOKEN_KEY, SESSION_ROLE_KEY, SESSION_USER_ID_KEY


def _login_as(client, user_id, role):
    with client.session_transaction() as sess:
        sess[SESSION_USER_ID_KEY] = str(user_id)
        sess[SESSION_ROLE_KEY] = role
        sess[CSRF_TOKEN_KEY] = "test-csrf"


def _seed_deleted_facilities(db_app):
    with db_app.app_context():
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
        now = datetime.now(timezone.utc)
        zone = Zone(
            id=uuid.uuid4(),
            code=f"ZD{uuid.uuid4().hex[:3]}",
            name="Deleted Zone",
            gender_designation="MALE",
            is_deleted=True,
            deleted_at=now,
            deleted_by=manager.id,
        )
        db.session.add_all([manager, student, zone])
        db.session.flush()
        floor = Floor(
            id=uuid.uuid4(),
            zone_id=zone.id,
            code="F1",
            name="Deleted Floor",
            is_deleted=True,
            deleted_at=now,
            deleted_by=manager.id,
        )
        db.session.add(floor)
        db.session.flush()
        room = Room(
            id=uuid.uuid4(),
            floor_id=floor.id,
            code="601",
            capacity=4,
            operational_status="ACTIVE",
            is_deleted=True,
            deleted_at=now,
            deleted_by=manager.id,
            version_id=2,
        )
        db.session.add(room)
        db.session.commit()
        return {
            "manager_id": str(manager.id),
            "student_id": str(student.id),
            "zone_id": str(zone.id),
            "floor_id": str(floor.id),
            "room_id": str(room.id),
        }


def test_trash_routes_require_authentication_and_deny_students(db_app, db_client):
    assert db_client.get("/api/v1/trash").status_code == 401
    assert db_client.post("/api/v1/trash/ZONE/z-id/restore", json={}).status_code == 401

    ctx = _seed_deleted_facilities(db_app)
    _login_as(db_client, ctx["student_id"], "STUDENT")
    assert db_client.get("/api/v1/trash").status_code == 403


def test_manager_can_list_trash_and_restore_respecting_parent_state(db_app, db_client):
    ctx = _seed_deleted_facilities(db_app)
    _login_as(db_client, ctx["manager_id"], "MANAGER")

    list_resp = db_client.get("/api/v1/trash")
    assert list_resp.status_code == 200
    items = list_resp.get_json()["items"]
    assert len(items) == 3

    # Cannot restore room while parent floor is deleted
    blocked_room = db_client.post(
        f"/api/v1/trash/ROOM/{ctx['room_id']}/restore",
        json={"expected_version": 2, "reason": "Try restore orphan"},
    )
    assert blocked_room.status_code == 409

    # Restore zone -> floor -> room
    z_resp = db_client.post(
        f"/api/v1/trash/ZONE/{ctx['zone_id']}/restore",
        json={"reason": "Restore zone"},
    )
    assert z_resp.status_code == 200

    f_resp = db_client.post(
        f"/api/v1/trash/FLOOR/{ctx['floor_id']}/restore",
        json={"reason": "Restore floor"},
    )
    assert f_resp.status_code == 200

    r_resp = db_client.post(
        f"/api/v1/trash/ROOM/{ctx['room_id']}/restore",
        json={"expected_version": 2, "reason": "Restore room"},
    )
    assert r_resp.status_code == 200
    assert r_resp.get_json()["version_id"] == 3

    with db_app.app_context():
        assert db.session.get(Room, uuid.UUID(ctx["room_id"])).is_deleted is False


def test_restore_versioned_entity_without_expected_version_uses_current_version(db_app, db_client):
    ctx = _seed_deleted_facilities(db_app)
    _login_as(db_client, ctx["manager_id"], "MANAGER")

    assert (
        db_client.post(
            f"/api/v1/trash/ZONE/{ctx['zone_id']}/restore",
            json={"reason": "Restore zone"},
        ).status_code
        == 200
    )
    assert (
        db_client.post(
            f"/api/v1/trash/FLOOR/{ctx['floor_id']}/restore",
            json={"reason": "Restore floor"},
        ).status_code
        == 200
    )

    r_resp = db_client.post(
        f"/api/v1/trash/ROOM/{ctx['room_id']}/restore",
        json={"reason": "Restore room without expected_version"},
    )
    assert r_resp.status_code == 200
    assert r_resp.get_json()["version_id"] == 3
    assert r_resp.get_json()["is_deleted"] is False

    with db_app.app_context():
        assert db.session.get(Room, uuid.UUID(ctx["room_id"])).is_deleted is False
