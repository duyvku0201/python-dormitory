"""Append-only JSONB versioning service for snapshot-backed entities."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.models.history import EntityVersion

SNAPSHOT_ENTITY_TYPES = frozenset({"STUDENT", "ROOM", "APPLICATION", "CONTRACT", "INVOICE"})
_SENSITIVE_KEY_PARTS = ("password", "secret", "token", "hash")


class VersioningError(ValueError):
    """Raised when versioning rules are violated."""


def _serialize_value(value: Any) -> Any:
    if isinstance(value, (UUID, datetime, date)):
        return value.isoformat() if isinstance(value, (datetime, date)) else str(value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: _serialize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize_value(v) for v in value]
    return value


def build_snapshot(entity: Any) -> dict[str, Any]:
    """Build a JSON-safe snapshot dict excluding sensitive/secret fields."""
    snapshot: dict[str, Any] = {}
    if hasattr(entity, "__table__"):
        keys = [col.name for col in entity.__table__.columns]
    else:
        keys = [k for k in vars(entity) if not k.startswith("_")]

    for key in keys:
        lower_key = key.lower()
        if any(part in lower_key for part in _SENSITIVE_KEY_PARTS):
            continue
        snapshot[key] = _serialize_value(getattr(entity, key))
    return snapshot


def record_version(
    *,
    session: Any,
    entity_type: str,
    entity_id: Any,
    version_no: int,
    snapshot: dict[str, Any],
    actor_id: Any = None,
    reason: str | None = None,
    snapshot_schema_version: int = 1,
) -> EntityVersion:
    """Append an immutable EntityVersion row to the current transaction."""
    normalized_type = entity_type.upper()
    if normalized_type not in SNAPSHOT_ENTITY_TYPES:
        raise VersioningError(f"Unsupported snapshot entity_type: {entity_type}")
    if version_no <= 0:
        raise VersioningError("version_no must be positive")

    entry = EntityVersion(
        entity_type=normalized_type,
        entity_id=entity_id,
        version_no=version_no,
        snapshot_schema_version=snapshot_schema_version,
        snapshot_json=snapshot,
        actor_id=actor_id,
        reason=reason,
    )
    session.add(entry)
    return entry
