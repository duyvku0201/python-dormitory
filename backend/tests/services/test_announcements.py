"""Unit and DB tests for announcements and idempotent student read tracking."""

from datetime import date
import uuid

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.announcement import Announcement, AnnouncementRead
from app.models.student import Student
from app.modules.announcements.service import AnnouncementService
from app.security.permissions import ForbiddenError
from app.services.unit_of_work import UnitOfWork


def _seed_announcement_actors(db_app):
    with db_app.app_context():
        manager = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"mgr-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="MANAGER",
            status="ACTIVE",
        )
        u1 = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"stu-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="STUDENT",
            status="ACTIVE",
        )
        db.session.add_all([manager, u1])
        db.session.flush()
        s1 = Student(
            id=uuid.uuid4(),
            user_id=u1.id,
            student_code=f"SV{uuid.uuid4().hex[:6]}",
            cccd=f"007{uuid.uuid4().int % 10**9:09d}",
            full_name="Reader Student",
            date_of_birth=date(2004, 4, 4),
            gender="FEMALE",
            phone_number="0904445555",
            address="Hanoi",
            faculty="SE",
            class_name="SE01",
            academic_year="2024",
        )
        db.session.add(s1)
        db.session.commit()
        return {"manager_id": str(manager.id), "student_user_id": str(u1.id), "student_id": str(s1.id)}


def test_announcement_lifecycle_visibility_and_idempotent_read(db_app):
    ctx = _seed_announcement_actors(db_app)
    with db_app.app_context():
        manager = {"id": ctx["manager_id"], "role": "MANAGER"}
        student = {"id": ctx["student_user_id"], "role": "STUDENT"}

        # Student cannot create announcements
        with pytest.raises(ForbiddenError):
            with UnitOfWork():
                AnnouncementService().create_announcement(actor=student, title="Hi", body="Nope")

        with UnitOfWork():
            draft = AnnouncementService().create_announcement(
                actor=manager,
                title="Maintenance Notice",
                body="Power outage tomorrow",
            )
            ann_id = draft.id
        assert draft.status == "DRAFT"
        assert str(draft.author_id) == ctx["manager_id"]

        # Student does NOT see drafts
        assert AnnouncementService().list_announcements(actor=student) == []

        # Manager publishes
        with UnitOfWork():
            published = AnnouncementService().publish_announcement(actor=manager, announcement_id=ann_id)
        assert published.status == "PUBLISHED"
        assert published.published_at is not None

        items = AnnouncementService().list_announcements(actor=student)
        assert len(items) == 1
        assert items[0]["is_read"] is False

        # Marking read twice is idempotent
        with UnitOfWork():
            AnnouncementService().mark_read(actor=student, announcement_id=ann_id)
        with UnitOfWork():
            AnnouncementService().mark_read(actor=student, announcement_id=ann_id)
        assert (
            db.session.query(AnnouncementRead)
            .filter_by(announcement_id=ann_id, student_id=uuid.UUID(ctx["student_id"]))
            .count()
            == 1
        )
        items_after = AnnouncementService().list_announcements(actor=student)
        assert items_after[0]["is_read"] is True

        # Archive hides from student
        with UnitOfWork():
            archived = AnnouncementService().archive_announcement(actor=manager, announcement_id=ann_id)
        assert archived.status == "ARCHIVED"
        assert AnnouncementService().list_announcements(actor=student) == []
