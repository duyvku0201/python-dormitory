"""Repository queries for version snapshots and append-only audit events."""

from __future__ import annotations

from typing import Any
import uuid

from app.extensions import db
from app.models.history import AuditEvent, EntityVersion


def _to_uuid(value: Any, field: str = "id") -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a valid UUID") from error


class HistoryRepository:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def list_versions(
        self,
        entity_type: str,
        entity_id: Any,
        *,
        page: int | None = None,
        page_size: int | None = None,
    ) -> list[EntityVersion] | tuple[list[EntityVersion], int]:
        query = self.session.query(EntityVersion).filter(
            EntityVersion.entity_type == entity_type.upper(),
            EntityVersion.entity_id == _to_uuid(entity_id, "entity_id"),
        )
        if page is None and page_size is None:
            return query.order_by(EntityVersion.version_no.desc(), EntityVersion.id.asc()).all()

        page = page if page is not None else 1
        page_size = page_size if page_size is not None else 50
        total = query.count()
        items = (
            query.order_by(EntityVersion.version_no.desc(), EntityVersion.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total

    def get_version(self, entity_type: str, entity_id: Any, version_no: int) -> EntityVersion | None:
        return (
            self.session.query(EntityVersion)
            .filter(
                EntityVersion.entity_type == entity_type.upper(),
                EntityVersion.entity_id == _to_uuid(entity_id, "entity_id"),
                EntityVersion.version_no == version_no,
            )
            .one_or_none()
        )

    def list_audit_events(
        self,
        *,
        entity_type: str | None = None,
        record_id: Any | None = None,
        actor_id: Any | None = None,
        action: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[AuditEvent], int]:
        query = self.session.query(AuditEvent)
        if entity_type:
            query = query.filter(AuditEvent.entity_type == entity_type.upper())
        if record_id:
            query = query.filter(AuditEvent.record_id == _to_uuid(record_id, "record_id"))
        if actor_id:
            query = query.filter(AuditEvent.actor_id == _to_uuid(actor_id, "actor_id"))
        if action:
            query = query.filter(AuditEvent.action == action.upper())

        total = query.count()
        items = (
            query.order_by(AuditEvent.occurred_at.desc(), AuditEvent.id)
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total
