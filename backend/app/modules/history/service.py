"""Version history read, snapshot restore, and audit-event query service."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
import uuid

from app.extensions import db
from app.models.application import Application
from app.models.contract import Contract
from app.models.facility import Room
from app.models.invoice import Invoice
from app.models.payment import PaymentEvent
from app.models.student import Student
from app.modules.facilities.service import FacilityService
from app.modules.history.repository import HistoryRepository, _to_uuid
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, require_roles
from app.services.audit import record_audit_event
from app.services.restore import RestoreError
from app.services.unit_of_work import bump_version
from app.services.versioning import SNAPSHOT_ENTITY_TYPES, build_snapshot, record_version

_ENTITY_MODELS = {
    "STUDENT": Student,
    "ROOM": Room,
    "APPLICATION": Application,
    "CONTRACT": Contract,
    "INVOICE": Invoice,
}

_RESTORABLE_FIELDS: dict[str, tuple[str, ...]] = {
    "STUDENT": ("full_name", "phone_number", "address", "faculty", "class_name", "academic_year"),
    "ROOM": ("code", "capacity", "gender_designation", "operational_status"),
    "APPLICATION": ("desired_capacity", "status", "rejection_reason"),
    "CONTRACT": ("status", "ends_on", "end_reason"),
    "INVOICE": ("amount", "status", "due_at", "period_start", "period_end"),
}


def _coerce_field(model_cls: Any, field: str, value: Any) -> Any:
    if value is None:
        return None
    col = model_cls.__table__.columns.get(field)
    if col is None:
        return value
    py_type = col.type.python_type
    if py_type is date and isinstance(value, str):
        return date.fromisoformat(value)
    if py_type is datetime and isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    if py_type is Decimal:
        return Decimal(str(value))
    if py_type is uuid.UUID and isinstance(value, str):
        return uuid.UUID(value)
    return value


class HistoryService:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session
        self.repository = HistoryRepository(self.session)

    def _validate_entity_type(self, entity_type: str) -> str:
        normalized = (entity_type or "").upper()
        if normalized not in SNAPSHOT_ENTITY_TYPES:
            raise ValueError(f"Unsupported history entity type: {entity_type}")
        return normalized

    def list_versions(
        self,
        *,
        actor: dict[str, Any] | None,
        entity_type: str,
        entity_id: Any,
        page: int | None = None,
        page_size: int | None = None,
    ):
        require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        normalized = self._validate_entity_type(entity_type)
        result = self.repository.list_versions(
            normalized,
            entity_id,
            page=page,
            page_size=page_size,
        )
        if page is None and page_size is None:
            return result
        items, total = result
        model = _ENTITY_MODELS[normalized]
        current_version = (
            self.session.query(model.version_id)
            .filter(model.id == _to_uuid(entity_id, "entity_id"))
            .scalar()
        )
        return items, total, current_version

    def get_version(
        self,
        *,
        actor: dict[str, Any] | None,
        entity_type: str,
        entity_id: Any,
        version_no: int,
    ):
        require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        normalized = self._validate_entity_type(entity_type)
        entry = self.repository.get_version(normalized, entity_id, version_no)
        if entry is None:
            raise LookupError("Version snapshot not found")
        return entry

    def restore_version(
        self,
        *,
        actor: dict[str, Any] | None,
        entity_type: str,
        entity_id: Any,
        version_no: int,
        expected_version: int,
        reason: str,
    ) -> Any:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        normalized = self._validate_entity_type(entity_type)
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required")

        target_snapshot = self.repository.get_version(normalized, entity_id, version_no)
        if target_snapshot is None:
            raise LookupError("Version snapshot not found")

        model_cls = _ENTITY_MODELS[normalized]
        parsed_id = _to_uuid(entity_id, "entity_id")
        facility_service = FacilityService(session=self.session) if normalized == "ROOM" else None
        entity = (
            facility_service.repo.get_room_for_update(parsed_id)
            if facility_service is not None
            else self.session.get(model_cls, parsed_id)
        )
        if entity is None:
            raise LookupError(f"{normalized} not found")

        snapshot_data = target_snapshot.snapshot_json or {}
        if facility_service is not None:
            facility_service.validate_room_changes(
                entity,
                {field: snapshot_data[field] for field in _RESTORABLE_FIELDS["ROOM"] if field in snapshot_data},
            )
        if normalized in {"APPLICATION", "CONTRACT", "INVOICE"}:
            if "status" in snapshot_data and snapshot_data["status"] != entity.status:
                raise RestoreError("Cannot change a transaction's lifecycle state through restore")
            if (
                normalized == "CONTRACT"
                and "ends_on" in snapshot_data
                and _coerce_field(model_cls, "ends_on", snapshot_data["ends_on"]) != entity.ends_on
            ):
                raise RestoreError("Cannot change a contract's end date through restore")

        # Guard: restoring a paid invoice cannot erase payment or revert PAID status
        if normalized == "INVOICE":
            has_payment = (
                self.session.query(PaymentEvent.id)
                .filter(PaymentEvent.invoice_id == entity.id)
                .first()
                is not None
            )
            if (entity.status == "PAID" or has_payment) and snapshot_data.get("status") != "PAID":
                raise RestoreError("Cannot restore a paid invoice to an unpaid or void state")
            if (
                (entity.status == "PAID" or has_payment)
                and "amount" in snapshot_data
                and _coerce_field(model_cls, "amount", snapshot_data["amount"]) != entity.amount
            ):
                raise RestoreError("Cannot change the amount of a paid invoice through restore")

        prev_version = entity.version_id
        new_version = bump_version(entity, expected_version)

        for field in _RESTORABLE_FIELDS[normalized]:
            if field in snapshot_data:
                setattr(entity, field, _coerce_field(model_cls, field, snapshot_data[field]))

        self.session.flush()

        record_version(
            session=self.session,
            entity_type=normalized,
            entity_id=entity.id,
            version_no=new_version,
            snapshot=build_snapshot(entity),
            actor_id=verified["id"],
            reason=f"Restored from v{version_no}: {reason.strip()}",
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="RESTORE_VERSION",
            entity_type=normalized,
            record_id=entity.id,
            previous_version=prev_version,
            new_version=new_version,
            reason=reason.strip(),
            change_details={"restored_from_version": version_no},
        )
        return entity

    def list_audit_events(
        self,
        *,
        actor: dict[str, Any] | None,
        entity_type: str | None = None,
        record_id: Any | None = None,
        actor_id: Any | None = None,
        action: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ):
        require_roles(actor, (ROLE_ADMIN,))
        return self.repository.list_audit_events(
            entity_type=entity_type,
            record_id=record_id,
            actor_id=actor_id,
            action=action,
            page=page,
            page_size=page_size,
        )
