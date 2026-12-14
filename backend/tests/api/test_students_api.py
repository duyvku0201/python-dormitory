"""API tests for Student endpoints."""

def test_students_list_requires_authentication_401(db_client):
    client = db_client
    resp = client.get("/api/v1/students")
    assert resp.status_code == 401


def test_student_can_read_and_update_only_own_contact_fields(db_client):
    profile = {
        "student_code": "SV-002", "full_name": "Synthetic Student",
        "cccd": "000000000002", "date_of_birth": "2004-01-02",
        "gender": "FEMALE", "phone_number": "0000000000",
        "address": "Old address", "faculty": "Computing",
        "class_name": "A1", "academic_year": "2023",
    }
    response = db_client.post("/api/v1/auth/register", json={
        "email": "profile@example.com", "password": "Password123!", "profile": profile,
    })
    assert response.status_code == 201
    response = db_client.get("/api/v1/students/me")
    assert response.status_code == 200
    student = response.get_json()["student"]
    assert student["full_name"] == profile["full_name"]
    assert student["date_of_birth"] == profile["date_of_birth"]
    denied = db_client.patch("/api/v1/students/me", json={
        "expected_version": student["version_id"], "full_name": "Changed",
    })
    assert denied.status_code == 403
    saved = db_client.patch("/api/v1/students/me", json={
        "expected_version": student["version_id"],
        "phone_number": "0000000001", "address": "New address",
    })
    assert saved.status_code == 200
    assert saved.get_json()["student"]["address"] == "New address"
    assert saved.get_json()["student"]["version_id"] == student["version_id"] + 1
    stale = db_client.patch("/api/v1/students/me", json={
        "expected_version": student["version_id"], "address": "Stale address",
    })
    assert stale.status_code == 409
    assert db_client.get("/api/v1/students/me").get_json()["student"]["address"] == "New address"
