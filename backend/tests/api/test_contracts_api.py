from app import create_app


def test_transfer_request_route_is_registered_and_requires_authentication():
    app = create_app("testing")
    client = app.test_client()

    response = client.post(
        "/api/v1/contracts/contract-id/transfer-requests",
        json={"target_room_id": "room-id", "expected_version": 1, "reason": "Move"},
    )

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_transfer_decision_route_is_registered_and_requires_authentication():
    app = create_app("testing")
    client = app.test_client()

    response = client.post(
        "/api/v1/transfer-requests/transfer-id/approve",
        json={"expected_version": 1, "reason": "Approved"},
    )

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_transfer_queue_route_is_registered_and_requires_manager_authentication():
    app = create_app("testing")
    client = app.test_client()

    response = client.get("/api/v1/transfer-requests")

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_early_checkout_route_is_registered_and_requires_manager_authentication():
    app = create_app("testing")
    client = app.test_client()

    response = client.post(
        "/api/v1/contracts/contract-id/checkout",
        json={
            "expected_version": 1,
            "effective_on": "2026-12-10",
            "closing_meter_kwh": 1234,
            "reason": "Early return",
        },
    )

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_termination_route_is_registered_and_requires_manager_authentication():
    app = create_app("testing")
    client = app.test_client()

    response = client.post(
        "/api/v1/contracts/contract-id/terminate",
        json={
            "expected_version": 1,
            "effective_on": "2026-12-10",
            "termination_type": "VIOLATION",
            "reason": "Policy violation",
        },
    )

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_unpaid_cancellation_route_is_registered_and_requires_manager_authentication():
    app = create_app("testing")
    client = app.test_client()

    response = client.post(
        "/api/v1/contracts/contract-id/confirm-cancel",
        json={
            "expected_version": 1,
            "application_expected_version": 2,
            "reason": "Unpaid for seven days",
        },
    )

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"
