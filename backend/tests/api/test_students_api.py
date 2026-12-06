"""API tests for Student endpoints."""

from app import create_app


def test_students_list_requires_authentication_401():
    app = create_app("testing")
    client = app.test_client()
    resp = client.get("/api/v1/students")
    assert resp.status_code == 401
