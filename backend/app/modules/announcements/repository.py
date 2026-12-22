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
        return self._announcements_query(status=status).order_by(
            Announcement.published_at.desc().nullslast(), Announcement.created_at.desc(),
            Announcement.id.desc(),
        ).all()

    def list_announcements_page(
        self, *, status: str | None = None, page: int, page_size: int,
    ) -> tuple[list[Announcement], int]:
        query = self._announcements_query(status=status)
        total = query.count()
        if (page - 1) * page_size >= total:
            return [], total
        items = query.order_by(
            Announcement.published_at.desc().nullslast(), Announcement.created_at.desc(),
            Announcement.id.desc(),
        ).offset((page - 1) * page_size).limit(page_size).all()
        return items, total

    def _announcements_query(self, *, status: str | None):
        query = self.session.query(Announcement)
        if status:
            query = query.filter(Announcement.status == status.upper())
        return query

    def get_read_ids_for_student(
        self, student_id: Any, *, announcement_ids: list[uuid.UUID] | None = None,
    ) -> set[uuid.UUID]:
        if announcement_ids is not None and not announcement_ids:
            return set()
        query = (
            self.session.query(AnnouncementRead.announcement_id)
            .filter(AnnouncementRead.student_id == _to_uuid(student_id, "student_id"))
        )
        if announcement_ids is not None:
            query = query.filter(AnnouncementRead.announcement_id.in_(announcement_ids))
        rows = query.all()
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
