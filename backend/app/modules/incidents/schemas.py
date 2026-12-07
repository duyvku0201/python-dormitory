"""Serialization helpers for incident endpoints."""

from __future__ import annotations

from typing import Any


def serialize_incident(incident: Any) -> dict[str, Any]:
    return {
        "id": str(incident.id),
        "student_id": str(incident.student_id),
        "description": incident.description,
        "status": incident.status,
        "closed_at": incident.closed_at.isoformat() if incident.closed_at else None,
        "created_at": incident.created_at.isoformat() if incident.created_at else None,
        "updated_at": incident.updated_at.isoformat() if incident.updated_at else None,
    }


def serialize_incident_event(event: Any) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "incident_id": str(event.incident_id),
        "from_status": event.from_status,
        "to_status": event.to_status,
        "actor_id": str(event.actor_id),
        "note": event.note,
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }
