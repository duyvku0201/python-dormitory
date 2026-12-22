"""Repository queries for incidents and immutable incident events."""

from __future__ import annotations

from typing import Any
import uuid

from app.extensions import db
from app.models.incident import Incident, IncidentEvent
from app.models.student import Student


def _to_uuid(value: Any, field: str = "id") -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a valid UUID") from error


class IncidentRepository:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_student_by_user_id(self, user_id: Any) -> Student | None:
        return (
            self.session.query(Student)
            .filter(Student.user_id == _to_uuid(user_id, "user_id"), Student.is_deleted.is_(False))
            .one_or_none()
        )

    def get_incident(self, incident_id: Any) -> Incident | None:
        return self.session.get(Incident, _to_uuid(incident_id, "incident_id"))

    def get_incident_for_update(self, incident_id: Any) -> Incident | None:
        return (
            self.session.query(Incident)
            .filter(Incident.id == _to_uuid(incident_id, "incident_id"))
            .with_for_update()
            .one_or_none()
        )

    def list_incidents(
        self,
        *,
        student_id: Any | None = None,
        status: str | None = None,
    ) -> list[Incident]:
        return self._incidents_query(student_id=student_id, status=status).order_by(
            Incident.created_at.desc(), Incident.id.desc()
        ).all()

    def list_incidents_page(
        self, *, student_id: Any | None = None, status: str | None = None,
        page: int, page_size: int,
    ) -> tuple[list[Incident], int]:
        query = self._incidents_query(student_id=student_id, status=status)
        total = query.count()
        if (page - 1) * page_size >= total:
            return [], total
        items = query.order_by(Incident.created_at.desc(), Incident.id.desc()).offset(
            (page - 1) * page_size
        ).limit(page_size).all()
        return items, total

    def _incidents_query(self, *, student_id: Any | None, status: str | None):
        query = self.session.query(Incident)
        if student_id is not None:
            query = query.filter(Incident.student_id == _to_uuid(student_id, "student_id"))
        if status:
            query = query.filter(Incident.status == status.upper())
        return query

    def list_events(self, incident_id: Any) -> list[IncidentEvent]:
        return (
            self.session.query(IncidentEvent)
            .filter(IncidentEvent.incident_id == _to_uuid(incident_id, "incident_id"))
            .order_by(IncidentEvent.created_at.asc())
            .all()
        )
