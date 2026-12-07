"""Serialization helpers for version history and audit events."""

from __future__ import annotations

from typing import Any


def serialize_version(version: Any) -> dict[str, Any]:
    return {
        "id": str(version.id),
        "entity_type": version.entity_type,
        "entity_id": str(version.entity_id),
        "version_no": version.version_no,
        "snapshot_schema_version": version.snapshot_schema_version,
        "snapshot_json": version.snapshot_json,
        "actor_id": str(version.actor_id) if version.actor_id else None,
        "reason": version.reason,
        "created_at": version.created_at.isoformat() if version.created_at else None,
    }


def serialize_audit_event(event: Any) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "actor_id": str(event.actor_id) if event.actor_id else None,
        "action": event.action,
        "entity_type": event.entity_type,
        "record_id": str(event.record_id),
        "previous_version": event.previous_version,
        "new_version": event.new_version,
        "occurred_at": event.occurred_at.isoformat() if event.occurred_at else None,
        "reason": event.reason,
        "change_details": event.change_details,
        "request_id": str(event.request_id) if event.request_id else None,
    }
