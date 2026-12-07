"""API tests for payments, financial adjustments, and restrictions."""


def test_record_payment_requires_authentication(db_client):
    response = db_client.post(
        "/api/v1/invoices/inv-id/record-payment",
        json={"expected_version": 1, "paid_at": "2026-09-05T10:00:00+00:00"},
    )
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_release_restrictions_requires_authentication(db_client):
    response = db_client.post(
        "/api/v1/invoices/inv-id/release-restrictions",
        json={"reason": "Verified payment"},
    )
    assert response.status_code == 401


def test_list_restrictions_requires_authentication(db_client):
    response = db_client.get("/api/v1/restrictions")
    assert response.status_code == 401


def test_create_financial_adjustment_requires_authentication(db_client):
    response = db_client.post(
        "/api/v1/contracts/c-id/financial-adjustments",
        json={"kind": "CHARGE", "amount": "50.00", "reason": "Fee"},
    )
    assert response.status_code == 401


def test_settle_financial_adjustment_requires_authentication(db_client):
    response = db_client.post(
        "/api/v1/financial-adjustments/adj-id/settle",
        json={"settled_at": "2026-09-10T00:00:00+00:00"},
    )
    assert response.status_code == 401
