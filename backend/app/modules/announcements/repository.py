"""Repository queries for announcements and student read markers."""

from __future__ import annotations

from typing import Any
import uuid

from app.extensions import db
from app.models.announcement import Announcement, AnnouncementRead
from app.models.student import Student


def _to_uuid(value: Any, field: str = "id") -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a valid UUID") from error


class AnnouncementRepository:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_student_by_user_id(self, user_id: Any) -> Student | None:
        return (
            self.session.query(Student)
            .filter(Student.user_id == _to_uuid(user_id, "user_id"), Student.is_deleted.is_(False))
            .one_or_none()
        )

    def get_announcement(self, announcement_id: Any) -> Announcement | None:
        return self.session.get(Announcement, _to_uuid(announcement_id, "announcement_id"))

    def list_announcements(self, *, status: str | None = None) -> list[Announcement]:
        query = self.session.query(Announcement)
        if status:
            query = query.filter(Announcement.status == status.upper())
        return query.order_by(Announcement.published_at.desc().nullslast(), Announcement.created_at.desc()).all()

    def get_read_ids_for_student(self, student_id: Any) -> set[uuid.UUID]:
        rows = (
            self.session.query(AnnouncementRead.announcement_id)
            .filter(AnnouncementRead.student_id == _to_uuid(student_id, "student_id"))
            .all()
        )
        return {row[0] for row in rows}

    def get_read_marker(self, announcement_id: Any, student_id: Any) -> AnnouncementRead | None:
        return (
            self.session.query(AnnouncementRead)
            .filter(
                AnnouncementRead.announcement_id == _to_uuid(announcement_id, "announcement_id"),
                AnnouncementRead.student_id == _to_uuid(student_id, "student_id"),
            )
            .one_or_none()
        )
