"""Guarded restore service that creates a new version and audit event."""

from __future__ import annotations

from typing import Any

from app.services.audit import record_audit_event
from app.services.unit_of_work import bump_version
from app.services.versioning import SNAPSHOT_ENTITY_TYPES, build_snapshot, record_version


class RestoreError(ValueError):
    """Raised when restoring a soft-deleted entity violates constraints."""

    status_code = 409


def restore_entity(
    *,
    session: Any,
    entity: Any,
    entity_type: str,
    actor_id: Any,
    expected_version: int,
    reason: str | None = None,
    has_unique_conflict: bool = False,
    parent_is_deleted: bool = False,
    request_id: Any = None,
) -> Any:
    """Restore a soft-deleted entity, creating a new version and audit event."""
    if not getattr(entity, "is_deleted", False):
        raise RestoreError("Entity is not deleted")
    if has_unique_conflict:
        raise RestoreError("Cannot restore entity due to unique key conflict")
    if parent_is_deleted:
        raise RestoreError("Cannot restore entity while parent record is deleted")

    prev_version = getattr(entity, "version_id", None)
    new_version = bump_version(entity, expected_version) if prev_version is not None else None

    entity.is_deleted = False
    entity.deleted_at = None
    entity.deleted_by = None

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
        action="RESTORE",
        entity_type=normalized_type,
        record_id=entity.id,
        previous_version=prev_version,
        new_version=new_version,
        reason=reason,
        request_id=request_id,
    )
    return entity
