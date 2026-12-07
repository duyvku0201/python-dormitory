import uuid

from app.extensions import db
from app.models.account import UserAccount
from app.models.facility import Zone
from app.models.history import AuditEvent


def test_facility_routes_require_authentication(db_client):
    client = db_client
    response = client.get("/api/v1/zones")

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_manager_can_create_a_zone(db_app, db_client):
    client = db_client
    db_app.config["CSRF_ENABLED"] = False

    with db_app.app_context():
        manager = UserAccount(
            id=uuid.uuid4(),
            email_normalized="zone-manager@example.com",
            password_hash="hashed",
            role="MANAGER",
            status="ACTIVE",
            is_deleted=False,
        )
        db.session.add(manager)
        db.session.commit()
        actor_id = manager.id

    with client.session_transaction() as session:
        session["actor_id"] = str(actor_id)
        session["actor_role"] = "MANAGER"

    response = client.post(
        "/api/v1/zones",
        json={"code": "TZ-A", "name": "North"},
    )

    assert response.status_code == 201
    zone_id = response.get_json()["zone"]["id"]

    with db_app.app_context():
        zone = db.session.get(Zone, uuid.UUID(zone_id))
        assert zone is not None
        assert zone.code == "TZ-A"
        assert zone.name == "North"

        audit = db.session.query(AuditEvent).filter_by(
            action="CREATE",
            entity_type="ZONE",
            record_id=zone.id,
        ).one()
        assert audit.actor_id == actor_id
