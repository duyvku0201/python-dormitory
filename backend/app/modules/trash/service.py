"""Trash listing and guarded restore service for soft-deleted master data."""

from __future__ import annotations

from typing import Any
import uuid

from sqlalchemy import Integer, case, literal, union_all

from app.extensions import db
from app.models.facility import Floor, Room, Zone
from app.models.student import Student
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, require_roles
from app.services.restore import RestoreError, restore_entity

_TRASH_MODELS: dict[str, Any] = {
    "STUDENT": Student,
    "ZONE": Zone,
    "FLOOR": Floor,
    "ROOM": Room,
}


def _to_uuid(value: Any, field: str = "id") -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a valid UUID") from error


def _label_for(entity_type: str, row: Any) -> str:
    if entity_type == "STUDENT":
        return f"{row.student_code} - {row.full_name}"
    if entity_type in ("ZONE", "FLOOR"):
        return f"{row.code} - {row.name}"
    return row.code


class TrashService:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def list_trash(
        self,
        *,
        actor: dict[str, Any] | None,
        entity_type: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
    ) -> list[dict[str, Any]] | tuple[list[dict[str, Any]], int]:
        require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        types = [entity_type.upper()] if entity_type else list(_TRASH_MODELS.keys())
        for t in types:
            if t not in _TRASH_MODELS:
                raise ValueError(f"Unsupported trash entity type: {t}")

        if page is not None or page_size is not None:
            page = page if page is not None else 1
            page_size = page_size if page_size is not None else 50
            selects = []
            for t in types:
                model = _TRASH_MODELS[t]
                if t == "STUDENT":
                    label = model.student_code + literal(" - ") + model.full_name
                elif t in ("ZONE", "FLOOR"):
                    label = model.code + literal(" - ") + model.name
                else:
                    label = model.code
                version_id = getattr(model, "version_id", literal(None, type_=Integer()))
                selects.append(
                    self.session.query(
                        literal(t).label("entity_type"),
                        model.id.label("id"),
                        label.label("label"),
                        model.deleted_at.label("deleted_at"),
                        model.deleted_by.label("deleted_by"),
                        version_id.label("version_id"),
                    )
                    .filter(model.is_deleted.is_(True))
                    .statement
                )

            rows = union_all(*selects).subquery()
            total = self.session.query(rows.c.id).count()
            type_order = case(
                *((rows.c.entity_type == t, index) for index, t in enumerate(_TRASH_MODELS)),
                else_=len(_TRASH_MODELS),
            )
            paged_rows = (
                self.session.query(
                    rows.c.entity_type,
                    rows.c.id,
                    rows.c.label,
                    rows.c.deleted_at,
                    rows.c.deleted_by,
                    rows.c.version_id,
                )
                .order_by(type_order, rows.c.deleted_at.desc(), rows.c.id.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
                .all()
            )
            return (
                [
                    {
                        "entity_type": row.entity_type,
                        "id": str(row.id),
                        "label": row.label,
                        "deleted_at": row.deleted_at.isoformat() if row.deleted_at else None,
                        "deleted_by": str(row.deleted_by) if row.deleted_by else None,
                        "version_id": row.version_id,
                    }
                    for row in paged_rows
                ],
                total,
            )

        items: list[dict[str, Any]] = []
        for t in types:
            model = _TRASH_MODELS[t]
            rows = (
                self.session.query(model)
                .filter(model.is_deleted.is_(True))
                .order_by(model.deleted_at.desc(), model.id.asc())
                .all()
            )
            for row in rows:
                items.append(
                    {
                        "entity_type": t,
                        "id": str(row.id),
                        "label": _label_for(t, row),
                        "deleted_at": row.deleted_at.isoformat() if row.deleted_at else None,
                        "deleted_by": str(row.deleted_by) if row.deleted_by else None,
                        "version_id": getattr(row, "version_id", None),
                    }
                )
        return items

    def restore_item(
        self,
        *,
        actor: dict[str, Any] | None,
        entity_type: str,
        record_id: Any,
        expected_version: int | None = None,
        reason: str | None = None,
    ) -> Any:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        normalized = (entity_type or "").upper()
        if normalized not in _TRASH_MODELS:
            raise ValueError(f"Unsupported trash entity type: {entity_type}")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required")

        model = _TRASH_MODELS[normalized]
        entity = self.session.get(model, _to_uuid(record_id, "record_id"))
        if entity is None:
            raise LookupError(f"{normalized} not found")
        if not entity.is_deleted:
            raise RestoreError("Entity is not deleted")

        parent_is_deleted = False
        if normalized == "FLOOR":
            zone = self.session.get(Zone, entity.zone_id)
            parent_is_deleted = zone is None or zone.is_deleted
        elif normalized == "ROOM":
            floor = self.session.get(Floor, entity.floor_id)
            parent_is_deleted = floor is None or floor.is_deleted

        current_version = getattr(entity, "version_id", None)
        effective_expected_version = (
            expected_version
            if expected_version is not None
            else (current_version if current_version is not None else 1)
        )

        return restore_entity(
            session=self.session,
            entity=entity,
            entity_type=normalized,
            actor_id=verified["id"],
            expected_version=effective_expected_version,
            reason=reason.strip(),
            parent_is_deleted=parent_is_deleted,
        )
