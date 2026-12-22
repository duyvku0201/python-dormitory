"""Flask endpoints for contract lifecycle actions."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.contracts.checkout_service import CheckoutService
from app.modules.contracts.schemas import parse_date, serialize_contract, serialize_transfer
from app.modules.contracts.service import ContractService
from app.modules.contracts.transfer_service import TransferService
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

contracts_blueprint = Blueprint("contracts", __name__)


def _payload() -> dict:
    payload = request.get_json(silent=True)
    if payload is None and not request.data:
        return {}
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    return payload


def _expected_version(payload: dict) -> int:
    try:
        value = int(payload.pop("expected_version"))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("expected_version must be an integer") from error
    if value < 1:
        raise ValueError("expected_version must be positive")
    return value


def _integer(payload: dict, field: str) -> int:
    try:
        value = int(payload.pop(field))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{field} must be an integer") from error
    if value < 1:
        raise ValueError(f"{field} must be positive")
    return value


def _reason(payload: dict) -> str:
    reason = payload.pop("reason", None)
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("reason is required")
    return reason.strip()


@contracts_blueprint.get("/api/v1/contracts")
def list_contracts():
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 20))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    items, total = ContractService().list_contracts(
        actor=get_current_actor(), status=request.args.get("status"),
        page=page, page_size=page_size,
    )
    return jsonify({
        "items": [
            {
                **serialize_contract(contract),
                "room": {"code": room.code, "floor": floor.code, "zone": zone.code},
                "has_pending_transfer": has_pending_transfer,
            }
            for contract, room, floor, zone, has_pending_transfer in items
        ],
        "total": total, "page": page, "page_size": page_size,
    })


@contracts_blueprint.post("/api/v1/contracts/<contract_id>/transfer-requests")
def request_transfer(contract_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    reason = _reason(payload)
    target_room_id = payload.pop("target_room_id", None)
    if not target_room_id:
        raise ValueError("target_room_id is required")
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        transfer = TransferService().request_transfer(
            actor=get_current_actor(),
            contract_id=contract_id,
            target_room_id=target_room_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify({"transfer": serialize_transfer(transfer)}), 201


@contracts_blueprint.get("/api/v1/contracts/<contract_id>/transfer-room-options")
def transfer_room_options(contract_id: str):
    service = TransferService()
    if "page" not in request.args and "page_size" not in request.args:
        items = service.list_target_rooms(actor=get_current_actor(), contract_id=contract_id)
        return jsonify({"items": items})
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 20))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    items, total = service.list_target_rooms(
        actor=get_current_actor(), contract_id=contract_id, page=page, page_size=page_size
    )
    return jsonify({"items": items, "total": total, "page": page, "page_size": page_size})


@contracts_blueprint.get("/api/v1/transfer-requests")
def list_transfers():
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 100))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    service = TransferService()
    items, total = service.list_transfers(
        actor=get_current_actor(),
        status=request.args.get("status", "PENDING"),
        page=page,
        page_size=page_size,
    )
    versions = service.contract_versions(items)
    return jsonify(
        {
            "items": [
                {**serialize_transfer(transfer), "contract_version": versions.get(transfer.contract_id)}
                for transfer in items
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    )


@contracts_blueprint.post("/api/v1/transfer-requests/<transfer_id>/approve")
def approve_transfer(transfer_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    reason = _reason(payload)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        transfer, contract, adjustment = TransferService().approve_transfer(
            actor=get_current_actor(),
            transfer_id=transfer_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify(
        {
            "transfer": serialize_transfer(transfer),
            "contract": {
                "id": str(contract.id),
                "current_room_id": str(contract.current_room_id),
                "status": contract.status,
                "version_id": contract.version_id,
            },
            "adjustment": (
                {
                    "id": str(adjustment.id),
                    "kind": adjustment.kind,
                    "amount": str(adjustment.amount),
                    "status": adjustment.status,
                }
                if adjustment is not None
                else None
            ),
        }
    )


@contracts_blueprint.post("/api/v1/transfer-requests/<transfer_id>/reject")
def reject_transfer(transfer_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    reason = _reason(payload)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        transfer = TransferService().reject_transfer(
            actor=get_current_actor(),
            transfer_id=transfer_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify({"transfer": serialize_transfer(transfer)})


@contracts_blueprint.post("/api/v1/contracts/<contract_id>/checkout")
def checkout_contract(contract_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    reason = _reason(payload)
    effective_on = parse_date(payload.pop("effective_on", None), "effective_on")
    closing_meter_kwh = payload.pop("closing_meter_kwh", None)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        contract, adjustment = CheckoutService().checkout(
            actor=get_current_actor(),
            contract_id=contract_id,
            expected_version=expected_version,
            effective_on=effective_on,
            closing_meter_kwh=closing_meter_kwh,
            reason=reason,
        )
    return jsonify(
        {
            "contract": serialize_contract(contract),
            "adjustment": (
                {
                    "id": str(adjustment.id),
                    "kind": adjustment.kind,
                    "amount": str(adjustment.amount),
                    "status": adjustment.status,
                }
                if adjustment is not None
                else None
            ),
        }
    )


@contracts_blueprint.post("/api/v1/contracts/<contract_id>/terminate")
def terminate_contract(contract_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    reason = _reason(payload)
    effective_on = parse_date(payload.pop("effective_on", None), "effective_on")
    termination_type = payload.pop("termination_type", None)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        contract = ContractService().terminate(
            actor=get_current_actor(),
            contract_id=contract_id,
            expected_version=expected_version,
            effective_on=effective_on,
            termination_type=termination_type,
            reason=reason,
        )
    return jsonify({"contract": serialize_contract(contract)})


@contracts_blueprint.post("/api/v1/contracts/<contract_id>/confirm-cancel")
def confirm_unpaid_cancellation(contract_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    application_expected_version = _integer(payload, "application_expected_version")
    reason = _reason(payload)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        contract = ContractService().confirm_unpaid_cancellation(
            actor=get_current_actor(),
            contract_id=contract_id,
            expected_version=expected_version,
            application_expected_version=application_expected_version,
            reason=reason,
        )
    return jsonify({"contract": serialize_contract(contract)})
