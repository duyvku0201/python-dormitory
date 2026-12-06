from app import create_app


def test_application_routes_require_authentication():
    app = create_app("testing")
    client = app.test_client()

    response = client.get("/api/v1/applications")

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"
