"""Validation and response serialization for facility resources."""

from __future__ import annotations

from typing import Any


def _validate_payload(
    data: dict[str, Any],
    *,
    fields: frozenset[str],
    required: frozenset[str] = frozenset(),
    partial: bool = False,
) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    unknown = set(data) - fields
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    missing = required - set(data)
    if not partial and missing:
        raise ValueError(f"Missing required field(s): {', '.join(sorted(missing))}")
    return dict(data)


def _normalize_text(value: Any, field: str, *, max_length: int, optional: bool = False) -> str | None:
    if value is None and optional:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    normalized = value.strip()
    if optional and not normalized:
        return None
    if not normalized:
        raise ValueError(f"{field} is required")
    if len(normalized) > max_length:
        raise ValueError(f"{field} must be at most {max_length} characters")
    return normalized


def _normalize_status(data: dict[str, Any], field: str, allowed: frozenset[str]) -> None:
    if field not in data:
        return
    value = _normalize_text(data[field], field, max_length=16).upper()
    if value not in allowed:
        raise ValueError(f"{field} must be one of {', '.join(sorted(allowed))}")
    data[field] = value


def validate_zone_payload(data: dict[str, Any], *, partial: bool = False) -> dict[str, Any]:
    fields = frozenset({"code", "name", "gender_designation", "status"})
    result = _validate_payload(
        data,
        fields=fields,
        required=frozenset({"code", "name"}),
        partial=partial,
    )
    for field, max_length in (("code", 24), ("name", 120)):
        if field in result:
            result[field] = _normalize_text(result[field], field, max_length=max_length)
    if "gender_designation" in result:
        result["gender_designation"] = _normalize_text(
            result["gender_designation"], "gender_designation", max_length=16, optional=True
        )
        if result["gender_designation"] is not None:
            result["gender_designation"] = result["gender_designation"].upper()
    _normalize_status(result, "status", frozenset({"ACTIVE", "INACTIVE"}))
    if not partial:
        result.setdefault("gender_designation", None)
        result.setdefault("status", "ACTIVE")
    return result


def validate_floor_payload(data: dict[str, Any], *, partial: bool = False) -> dict[str, Any]:
    result = _validate_payload(
        data,
        fields=frozenset({"code", "name", "gender_designation", "status"}),
        required=frozenset({"code", "name"}),
        partial=partial,
    )
    for field, max_length in (("code", 24), ("name", 120)):
        if field in result:
            result[field] = _normalize_text(result[field], field, max_length=max_length)
    if "gender_designation" in result:
        result["gender_designation"] = _normalize_text(
            result["gender_designation"], "gender_designation", max_length=16, optional=True
        )
        if result["gender_designation"] is not None:
            result["gender_designation"] = result["gender_designation"].upper()
    _normalize_status(result, "status", frozenset({"ACTIVE", "INACTIVE"}))
    if not partial:
        result.setdefault("gender_designation", None)
        result.setdefault("status", "ACTIVE")
    return result


def validate_room_payload(data: dict[str, Any], *, partial: bool = False) -> dict[str, Any]:
    result = _validate_payload(
        data,
        fields=frozenset({"code", "capacity", "gender_designation", "operational_status"}),
        required=frozenset({"code", "capacity"}),
        partial=partial,
    )
    if "code" in result:
        result["code"] = _normalize_text(result["code"], "code", max_length=24)
    if "capacity" in result:
        capacity = result["capacity"]
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity not in {4, 6, 8}:
            raise ValueError("capacity must be one of 4, 6, or 8")
    if "gender_designation" in result:
        result["gender_designation"] = _normalize_text(
            result["gender_designation"], "gender_designation", max_length=16, optional=True
        )
        if result["gender_designation"] is not None:
            result["gender_designation"] = result["gender_designation"].upper()
    _normalize_status(
        result, "operational_status", frozenset({"ACTIVE", "MAINTENANCE", "INACTIVE"})
    )
    if not partial:
        result.setdefault("gender_designation", None)
        result.setdefault("operational_status", "ACTIVE")
    return result


def serialize_zone(zone: Any) -> dict[str, Any]:
    return {
        "id": str(zone.id),
        "code": zone.code,
        "name": zone.name,
        "gender_designation": zone.gender_designation,
        "status": zone.status,
        "is_deleted": bool(zone.is_deleted),
    }


def serialize_floor(floor: Any) -> dict[str, Any]:
    return {
        "id": str(floor.id),
        "zone_id": str(floor.zone_id),
        "code": floor.code,
        "name": floor.name,
        "gender_designation": floor.gender_designation,
        "status": floor.status,
        "is_deleted": bool(floor.is_deleted),
    }


def room_availability_status(room: Any, occupancy: int, *, parent_active: bool = True) -> str:
    if room.is_deleted or not parent_active or room.operational_status == "INACTIVE":
        return "UNAVAILABLE"
    if room.operational_status == "MAINTENANCE":
        return "MAINTENANCE"
    return "FULL" if occupancy >= room.capacity else "AVAILABLE"


def serialize_room(
    room: Any,
    *,
    occupancy: int,
    parent_active: bool = True,
) -> dict[str, Any]:
    return {
        "id": str(room.id),
        "floor_id": str(room.floor_id),
        "code": room.code,
        "capacity": room.capacity,
        "gender_designation": room.gender_designation,
        "operational_status": room.operational_status,
        "availability_status": room_availability_status(
            room, occupancy, parent_active=parent_active
        ),
        "occupancy": occupancy,
        "version_id": room.version_id,
        "is_deleted": bool(room.is_deleted),
    }
