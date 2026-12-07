"""Tests for guarded soft-delete and restore services."""

from datetime import datetime, timezone
import uuid

import pytest
from sqlalchemy import func, select

from app.extensions import db
from app.models.account import UserAccount
from app.models.facility import Floor, Room, Zone
from app.models.history import AuditEvent, EntityVersion
from app.services.soft_delete import SoftDeleteError, soft_delete_entity
from app.services.restore import RestoreError, restore_entity
from app.services.unit_of_work import UnitOfWork


def _create_actor_and_room():
    actor = UserAccount(
        id=uuid.uuid4(),
        email_normalized=f"{uuid.uuid4()}@example.com",
        password_hash="hashed",
        role="MANAGER",
        status="ACTIVE",
        is_deleted=False,
    )
    db.session.add(actor)
    db.session.flush()

    zone = Zone(
        id=uuid.uuid4(),
        code=f"Z-{uuid.uuid4().hex[:8]}",
        name="North",
        gender_designation=None,
        status="ACTIVE",
        is_deleted=False,
    )
    db.session.add(zone)
    db.session.flush()

    floor = Floor(
        id=uuid.uuid4(),
        zone_id=zone.id,
        code=f"F-{uuid.uuid4().hex[:6]}",
        name="First",
        gender_designation=None,
        status="ACTIVE",
        is_deleted=False,
    )
    db.session.add(floor)
    db.session.flush()

    room = Room(
        id=uuid.uuid4(),
        floor_id=floor.id,
        code=f"R-{uuid.uuid4().hex[:8]}",
        capacity=4,
        gender_designation=None,
        operational_status="ACTIVE",
        version_id=1,
        is_deleted=False,
    )
    db.session.add(room)
    db.session.flush()
    db.session.commit()
    return actor.id, room.id


def test_soft_delete_marks_deleted_bumps_version_and_audits(db_app):
    with db_app.app_context():
        actor_id, room_id = _create_actor_and_room()
        room = db.session.get(Room, room_id)

        with UnitOfWork(session=db.session) as uow:
            soft_delete_entity(
                session=uow.session,
                entity=room,
                entity_type="ROOM",
                actor_id=actor_id,
                expected_version=1,
                reason="renovation",
            )

        persisted = db.session.get(Room, room_id)
        assert persisted.is_deleted is True
        assert persisted.deleted_at is not None
        assert persisted.deleted_by == actor_id
        assert persisted.version_id == 2

        versions = db.session.execute(
            select(EntityVersion).where(
                EntityVersion.entity_type == "ROOM",
                EntityVersion.entity_id == room_id,
            )
        ).scalars().all()
        audits = db.session.execute(
            select(AuditEvent).where(
                AuditEvent.entity_type == "ROOM",
                AuditEvent.record_id == room_id,
            )
        ).scalars().all()
        assert [version.version_no for version in versions] == [2]
        assert len(audits) == 1
        assert audits[0].action == "SOFT_DELETE"
        assert audits[0].previous_version == 1
        assert audits[0].new_version == 2


def test_soft_delete_blocked_when_occupied_or_paid(db_app):
    with db_app.app_context():
        actor_id, room_id = _create_actor_and_room()
        room = db.session.get(Room, room_id)

        with pytest.raises(SoftDeleteError, match="active occupancy"):
            soft_delete_entity(
                session=db.session,
                entity=room,
                entity_type="ROOM",
                actor_id=actor_id,
                expected_version=1,
                has_active_children=True,
                children_error="Cannot delete room with active occupancy",
            )

        persisted = db.session.get(Room, room_id)
        assert persisted.is_deleted is False
        assert persisted.deleted_at is None
        assert persisted.deleted_by is None
        assert persisted.version_id == 1
        assert db.session.scalar(select(func.count()).select_from(EntityVersion)) == 0
        assert db.session.scalar(select(func.count()).select_from(AuditEvent)) == 0


def test_restore_creates_new_version_and_clears_deleted_flags(db_app):
    with db_app.app_context():
        actor_id, room_id = _create_actor_and_room()
        room = db.session.get(Room, room_id)
        room.is_deleted = True
        room.deleted_at = datetime.now(timezone.utc)
        room.deleted_by = actor_id
        room.version_id = 2
        db.session.commit()

        with UnitOfWork(session=db.session) as uow:
            restore_entity(
                session=uow.session,
                entity=room,
                entity_type="ROOM",
                actor_id=actor_id,
                expected_version=2,
                reason="restore room",
            )

        persisted = db.session.get(Room, room_id)
        assert persisted.is_deleted is False
        assert persisted.deleted_at is None
        assert persisted.deleted_by is None
        assert persisted.version_id == 3

        versions = db.session.execute(
            select(EntityVersion).where(
                EntityVersion.entity_type == "ROOM",
                EntityVersion.entity_id == room_id,
            )
        ).scalars().all()
        audits = db.session.execute(
            select(AuditEvent).where(
                AuditEvent.entity_type == "ROOM",
                AuditEvent.record_id == room_id,
            )
        ).scalars().all()
        assert [version.version_no for version in versions] == [3]
        assert len(audits) == 1
        assert audits[0].action == "RESTORE"
        assert audits[0].previous_version == 2
        assert audits[0].new_version == 3


def test_restore_blocked_on_unique_conflict_or_deleted_parent(db_app):
    with db_app.app_context():
        actor_id, room_id = _create_actor_and_room()
        room = db.session.get(Room, room_id)
        room.is_deleted = True
        room.deleted_at = datetime.now(timezone.utc)
        room.deleted_by = actor_id
        room.version_id = 2
        db.session.commit()

        with pytest.raises(RestoreError, match="unique"):
            restore_entity(
                session=db.session,
                entity=room,
                entity_type="ROOM",
                actor_id=actor_id,
                expected_version=2,
                has_unique_conflict=True,
            )

        with pytest.raises(RestoreError, match="parent"):
            restore_entity(
                session=db.session,
                entity=room,
                entity_type="ROOM",
                actor_id=actor_id,
                expected_version=2,
                parent_is_deleted=True,
            )

        persisted = db.session.get(Room, room_id)
        assert persisted.is_deleted is True
        assert persisted.deleted_at is not None
        assert persisted.deleted_by == actor_id
        assert persisted.version_id == 2
        assert db.session.scalar(select(func.count()).select_from(EntityVersion)) == 0
        assert db.session.scalar(select(func.count()).select_from(AuditEvent)) == 0
