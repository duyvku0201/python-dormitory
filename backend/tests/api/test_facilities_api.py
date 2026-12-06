import uuid

from app import create_app


def test_facility_routes_require_authentication():
    app = create_app("testing")
    client = app.test_client()

    response = client.get("/api/v1/zones")

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_manager_can_create_a_zone(monkeypatch):
    app = create_app("testing")
    client = app.test_client()
    actor_id = uuid.uuid4()

    class _UnitOfWork:
        def __enter__(self):
            return self

        def __exit__(self, _exc_type, _exc_value, _traceback):
            return False

    class _FacilityService:
        def create_zone(self, *, actor, data):
            assert actor == {"id": str(actor_id), "role": "MANAGER"}
            assert data == {"code": "A", "name": "North"}

            class Zone:
                id = "zone-id"
                code = "A"
                name = "North"
                gender_designation = None
                status = "ACTIVE"
                is_deleted = False

            return Zone()

    from app.modules.facilities import routes

    monkeypatch.setattr(routes, "FacilityService", lambda: _FacilityService())
    monkeypatch.setattr(routes, "UnitOfWork", _UnitOfWork)

    client.application.config["CSRF_ENABLED"] = False
    with client.session_transaction() as session:
        session["actor_id"] = str(actor_id)
        session["actor_role"] = "MANAGER"

    response = client.post("/api/v1/zones", json={"code": "A", "name": "North"})

    assert response.status_code == 201
    assert response.get_json()["zone"]["id"] == "zone-id"
