"""Incident reporting and immutable state-transition service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from app.extensions import db
from app.models.incident import Incident, IncidentEvent
from app.modules.incidents.repository import IncidentRepository
from app.security.permissions import (
    ForbiddenError,
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLE_STUDENT,
    require_authenticated,
    require_roles,
)
from app.services.audit import record_audit_event

ALLOWED_TRANSITIONS: dict[str, str] = {
    "SUBMITTED": "RECEIVED",
    "RECEIVED": "IN_PROGRESS",
    "IN_PROGRESS": "RESOLVED",
    "RESOLVED": "CLOSED",
}


class IncidentService:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session
        self.repository = IncidentRepository(self.session)

    def create_incident(
        self,
        *,
        actor: dict[str, Any] | None,
        description: str,
    ) -> Incident:
        verified = require_roles(actor, (ROLE_STUDENT,))
        if not isinstance(description, str) or not description.strip():
            raise ValueError("description is required")
        student = self.repository.get_student_by_user_id(verified["id"])
        if student is None:
            raise LookupError("Student profile not found")

        incident = Incident(
            id=uuid.uuid4(),
            student_id=student.id,
            description=description.strip(),
            status="SUBMITTED",
        )
        self.session.add(incident)
        self.session.flush()

        self.session.add(
            IncidentEvent(
                id=uuid.uuid4(),
                incident_id=incident.id,
                from_status=None,
                to_status="SUBMITTED",
                actor_id=verified["id"],
                note="Incident submitted",
            )
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CREATE",
            entity_type="INCIDENT",
            record_id=incident.id,
            reason="Incident submitted",
            change_details={"to_status": "SUBMITTED"},
        )
        self.session.flush()
        return incident

    def list_incidents(
        self,
        *,
        actor: dict[str, Any] | None,
        status: str | None = None,
    ) -> list[Incident]:
        verified = require_authenticated(actor)
        if verified["role"] == ROLE_STUDENT:
            student = self.repository.get_student_by_user_id(verified["id"])
            if student is None:
                return []
            return self.repository.list_incidents(student_id=student.id, status=status)
        return self.repository.list_incidents(status=status)

    def list_incidents_page(
        self, *, actor: dict[str, Any] | None, status: str | None = None,
        page: int, page_size: int,
    ) -> tuple[list[Incident], int]:
        verified = require_authenticated(actor)
        if verified["role"] == ROLE_STUDENT:
            student = self.repository.get_student_by_user_id(verified["id"])
            if student is None:
                return [], 0
            return self.repository.list_incidents_page(
                student_id=student.id, status=status, page=page, page_size=page_size
            )
        return self.repository.list_incidents_page(status=status, page=page, page_size=page_size)

    def get_incident(
        self,
        *,
        actor: dict[str, Any] | None,
        incident_id: Any,
    ) -> tuple[Incident, list[IncidentEvent]]:
        verified = require_authenticated(actor)
        incident = self.repository.get_incident(incident_id)
        if incident is None:
            raise LookupError("Incident not found")
        if verified["role"] == ROLE_STUDENT:
            student = self.repository.get_student_by_user_id(verified["id"])
            if student is None or incident.student_id != student.id:
                raise ForbiddenError("You do not have permission to view this incident")
        return incident, self.repository.list_events(incident.id)

    def transition_incident(
        self,
        *,
        actor: dict[str, Any] | None,
        incident_id: Any,
        to_status: str,
        note: str | None = None,
    ) -> Incident:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        target = (to_status or "").upper()
        incident = self.repository.get_incident_for_update(incident_id)
        if incident is None:
            raise LookupError("Incident not found")
        if incident.status == "CLOSED":
            raise ValueError("Incident is CLOSED and terminal; cannot reopen")

        expected_next = ALLOWED_TRANSITIONS.get(incident.status)
        if target != expected_next:
            raise ValueError(f"Invalid transition from {incident.status} to {target}")

        from_status = incident.status
        incident.status = target
        if target == "CLOSED":
            incident.closed_at = datetime.now(timezone.utc)

        self.session.add(
            IncidentEvent(
                id=uuid.uuid4(),
                incident_id=incident.id,
                from_status=from_status,
                to_status=target,
                actor_id=verified["id"],
                note=note.strip() if isinstance(note, str) and note.strip() else None,
            )
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="TRANSITION",
            entity_type="INCIDENT",
            record_id=incident.id,
            reason=note.strip() if isinstance(note, str) and note.strip() else None,
            change_details={"from_status": from_status, "to_status": target},
        )
        self.session.flush()
        return incident

    def close_incident(
        self,
        *,
        actor: dict[str, Any] | None,
        incident_id: Any,
        note: str | None = None,
    ) -> Incident:
        verified = require_authenticated(actor)
        incident = self.repository.get_incident_for_update(incident_id)
        if incident is None:
            raise LookupError("Incident not found")
        if verified["role"] == ROLE_STUDENT:
            student = self.repository.get_student_by_user_id(verified["id"])
            if student is None or incident.student_id != student.id:
                raise ForbiddenError("You do not have permission to close this incident")
        if incident.status == "CLOSED":
            raise ValueError("Incident is already CLOSED")

        from_status = incident.status
        incident.status = "CLOSED"
        incident.closed_at = datetime.now(timezone.utc)
        self.session.add(
            IncidentEvent(
                id=uuid.uuid4(),
                incident_id=incident.id,
                from_status=from_status,
                to_status="CLOSED",
                actor_id=verified["id"],
                note=note.strip() if isinstance(note, str) and note.strip() else None,
            )
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CLOSE",
            entity_type="INCIDENT",
            record_id=incident.id,
            reason=note.strip() if isinstance(note, str) and note.strip() else None,
            change_details={"from_status": from_status, "to_status": "CLOSED"},
        )
        self.session.flush()
        return incident
