"""API tests for Student endpoints."""

def test_students_list_requires_authentication_401(db_client):
    client = db_client
    resp = client.get("/api/v1/students")
    assert resp.status_code == 401
