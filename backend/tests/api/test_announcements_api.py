"""API tests for announcement endpoints."""


def test_announcements_routes_require_authentication(db_client):
    assert db_client.get("/api/v1/announcements").status_code == 401
    assert db_client.post("/api/v1/announcements", json={"title": "T", "body": "B"}).status_code == 401
    assert db_client.post("/api/v1/announcements/ann-id/publish").status_code == 401
    assert db_client.post("/api/v1/announcements/ann-id/archive").status_code == 401
    assert db_client.post("/api/v1/announcements/ann-id/read").status_code == 401
