"""Append-only audit event service."""

from __future__ import annotations

from typing import Any

from app.models.history import AuditEvent


def record_audit_event(
    *,
    session: Any,
    actor_id: Any,
    action: str,
    entity_type: str,
    record_id: Any,
    previous_version: int | None = None,
    new_version: int | None = None,
    reason: str | None = None,
    change_details: dict[str, Any] | None = None,
    request_id: Any = None,
) -> AuditEvent:
    """Append an immutable AuditEvent row to the current transaction."""
    event = AuditEvent(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type.upper(),
        record_id=record_id,
        previous_version=previous_version,
        new_version=new_version,
        reason=reason,
        change_details=change_details or {},
        request_id=request_id,
    )
    session.add(event)
    return event
