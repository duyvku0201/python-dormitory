"""Announcement creation, publishing, archiving, and student read tracking."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.extensions import db
from app.models.announcement import Announcement, AnnouncementRead
from app.modules.announcements.repository import AnnouncementRepository
from app.modules.announcements.schemas import serialize_announcement
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT, require_authenticated, require_roles
from app.services.audit import record_audit_event


class AnnouncementService:
    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session
        self.repository = AnnouncementRepository(self.session)

    def create_announcement(
        self,
        *,
        actor: dict[str, Any] | None,
        title: str,
        body: str,
    ) -> Announcement:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title is required")
        if not isinstance(body, str) or not body.strip():
            raise ValueError("body is required")

        ann = Announcement(
            title=title.strip(),
            body=body.strip(),
            status="DRAFT",
            author_id=verified["id"],
        )
        self.session.add(ann)
        self.session.flush()
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CREATE",
            entity_type="ANNOUNCEMENT",
            record_id=ann.id,
            change_details={"title": ann.title, "status": "DRAFT"},
        )
        return ann

    def publish_announcement(
        self,
        *,
        actor: dict[str, Any] | None,
        announcement_id: Any,
    ) -> Announcement:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        ann = self.repository.get_announcement(announcement_id)
        if ann is None:
            raise LookupError("Announcement not found")
        if ann.status == "PUBLISHED":
            return ann
        if ann.status == "ARCHIVED":
            raise ValueError("Archived announcements cannot be republished")
        ann.status = "PUBLISHED"
        ann.published_at = datetime.now(timezone.utc)
        self.session.flush()
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="PUBLISH",
            entity_type="ANNOUNCEMENT",
            record_id=ann.id,
        )
        return ann

    def archive_announcement(
        self,
        *,
        actor: dict[str, Any] | None,
        announcement_id: Any,
    ) -> Announcement:
        verified = require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        ann = self.repository.get_announcement(announcement_id)
        if ann is None:
            raise LookupError("Announcement not found")
        ann.status = "ARCHIVED"
        self.session.flush()
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="ARCHIVE",
            entity_type="ANNOUNCEMENT",
            record_id=ann.id,
        )
        return ann

    def list_announcements(
        self,
        *,
        actor: dict[str, Any] | None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        verified = require_authenticated(actor)
        if verified["role"] == ROLE_STUDENT:
            student = self.repository.get_student_by_user_id(verified["id"])
            read_ids = self.repository.get_read_ids_for_student(student.id) if student else set()
            items = self.repository.list_announcements(status="PUBLISHED")
            return [serialize_announcement(a, is_read=(a.id in read_ids)) for a in items]
        items = self.repository.list_announcements(status=status)
        return [serialize_announcement(a) for a in items]

    def list_announcements_page(
        self, *, actor: dict[str, Any] | None, status: str | None = None,
        page: int, page_size: int,
    ) -> tuple[list[dict[str, Any]], int]:
        verified = require_authenticated(actor)
        if verified["role"] == ROLE_STUDENT:
            items, total = self.repository.list_announcements_page(
                status="PUBLISHED", page=page, page_size=page_size
            )
            student = self.repository.get_student_by_user_id(verified["id"])
            read_ids = (
                self.repository.get_read_ids_for_student(
                    student.id, announcement_ids=[item.id for item in items]
                )
                if student else set()
            )
            return [serialize_announcement(a, is_read=(a.id in read_ids)) for a in items], total
        items, total = self.repository.list_announcements_page(
            status=status, page=page, page_size=page_size
        )
        return [serialize_announcement(a) for a in items], total

    def mark_read(
        self,
        *,
        actor: dict[str, Any] | None,
        announcement_id: Any,
    ) -> AnnouncementRead:
        verified = require_roles(actor, (ROLE_STUDENT,))
        student = self.repository.get_student_by_user_id(verified["id"])
        if student is None:
            raise LookupError("Student profile not found")
        ann = self.repository.get_announcement(announcement_id)
        if ann is None or ann.status != "PUBLISHED":
            raise LookupError("Published announcement not found")

        existing = self.repository.get_read_marker(ann.id, student.id)
        if existing is not None:
            return existing

        marker = AnnouncementRead(announcement_id=ann.id, student_id=student.id)
        self.session.add(marker)
        self.session.flush()
        return marker
