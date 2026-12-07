"""API tests for incident endpoints."""


def test_incidents_routes_require_authentication(db_client):
    assert db_client.get("/api/v1/incidents").status_code == 401
    assert db_client.post("/api/v1/incidents", json={"description": "Broken door"}).status_code == 401
    assert db_client.get("/api/v1/incidents/inc-id").status_code == 401
    assert db_client.post("/api/v1/incidents/inc-id/transition", json={"to_status": "RECEIVED"}).status_code == 401
    assert db_client.post("/api/v1/incidents/inc-id/close", json={"note": "Done"}).status_code == 401
