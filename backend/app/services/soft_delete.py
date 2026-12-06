"""Guarded soft-delete service with versioning and audit logging."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.services.audit import record_audit_event
from app.services.unit_of_work import bump_version
from app.services.versioning import SNAPSHOT_ENTITY_TYPES, build_snapshot, record_version


class SoftDeleteError(ValueError):
    """Raised when a soft-delete operation violates business constraints."""

    status_code = 409


def soft_delete_entity(
    *,
    session: Any,
    entity: Any,
    entity_type: str,
    actor_id: Any,
    expected_version: int,
    reason: str | None = None,
    has_active_children: bool = False,
    children_error: str = "Cannot delete entity with active children or occupancy",
    is_paid: bool = False,
    request_id: Any = None,
) -> Any:
    """Soft-delete an entity after checking occupancy/children/paid constraints."""
    if getattr(entity, "is_deleted", False):
        raise SoftDeleteError("Entity is already deleted")
    if has_active_children:
        raise SoftDeleteError(children_error)
    if is_paid:
        raise SoftDeleteError("Cannot delete a paid invoice")

    prev_version = getattr(entity, "version_id", None)
    new_version = bump_version(entity, expected_version) if prev_version is not None else None

    entity.is_deleted = True
    entity.deleted_at = datetime.now(timezone.utc)
    entity.deleted_by = actor_id

    normalized_type = entity_type.upper()
    if normalized_type in SNAPSHOT_ENTITY_TYPES and new_version is not None:
        record_version(
            session=session,
            entity_type=normalized_type,
            entity_id=entity.id,
            version_no=new_version,
            snapshot=build_snapshot(entity),
            actor_id=actor_id,
            reason=reason,
        )

    record_audit_event(
        session=session,
        actor_id=actor_id,
        action="SOFT_DELETE",
        entity_type=normalized_type,
        record_id=entity.id,
        previous_version=prev_version,
        new_version=new_version,
        reason=reason,
        request_id=request_id,
    )
    return entity
