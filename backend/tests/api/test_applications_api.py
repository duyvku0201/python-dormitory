def test_application_routes_require_authentication(db_client):
    client = db_client
    response = client.get("/api/v1/applications")

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"
