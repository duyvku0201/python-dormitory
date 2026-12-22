"""API tests for billing endpoints."""


def test_invoices_list_requires_authentication(db_client):
    response = db_client.get("/api/v1/invoices")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_invoices_create_requires_authentication(db_client):
    response = db_client.post("/api/v1/invoices", json={})
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_invoice_void_requires_authentication(db_client):
    response = db_client.post("/api/v1/invoices/inv-id/void", json={"expected_version": 1, "reason": "Mistake"})
    assert response.status_code == 401


def test_invoice_adjust_requires_authentication(db_client):
    response = db_client.post("/api/v1/invoices/inv-id/adjust", json={"kind": "CHARGE", "amount": "10.00", "reason": "Fee"})
    assert response.status_code == 401


def test_meter_reading_route_requires_authentication(db_client):
    response = db_client.post(
        "/api/v1/rooms/room-id/meter-readings",
        json={
            "stay_period_id": "period-id",
            "billing_month": "2026-10-01",
            "start_kwh": 0,
            "end_kwh": 100,
            "due_at": "2026-11-05T00:00:00+00:00",
        },
    )
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"
