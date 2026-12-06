"""Tests for guarded soft-delete and restore services."""

import uuid
import pytest

from app.services.soft_delete import SoftDeleteError, soft_delete_entity
from app.services.restore import RestoreError, restore_entity


class _FakeSession:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)


class _DummyEntity:
    def __init__(self, *, version_id=1, is_deleted=False):
        self.id = uuid.uuid4()
        self.version_id = version_id
        self.is_deleted = is_deleted
        self.deleted_at = None
        self.deleted_by = None
        self.code = "R101"


def test_soft_delete_marks_deleted_bumps_version_and_audits():
    session = _FakeSession()
    entity = _DummyEntity(version_id=1)
    actor_id = uuid.uuid4()

    soft_delete_entity(
        session=session,
        entity=entity,
        entity_type="ROOM",
        actor_id=actor_id,
        expected_version=1,
        reason="renovation",
    )

    assert entity.is_deleted is True
    assert entity.deleted_at is not None
    assert entity.deleted_by == actor_id
    assert entity.version_id == 2
    assert len(session.added) == 2  # EntityVersion + AuditEvent


def test_soft_delete_blocked_when_occupied_or_paid():
    session = _FakeSession()
    entity = _DummyEntity(version_id=1)

    with pytest.raises(SoftDeleteError, match="active occupancy"):
        soft_delete_entity(
            session=session,
            entity=entity,
            entity_type="ROOM",
            actor_id=uuid.uuid4(),
            expected_version=1,
            has_active_children=True,
            children_error="Cannot delete room with active occupancy",
        )


def test_restore_creates_new_version_and_clears_deleted_flags():
    session = _FakeSession()
    entity = _DummyEntity(version_id=2, is_deleted=True)
    actor_id = uuid.uuid4()

    restore_entity(
        session=session,
        entity=entity,
        entity_type="INVOICE",
        actor_id=actor_id,
        expected_version=2,
        reason="restore invoice without touching payments",
    )

    assert entity.is_deleted is False
    assert entity.deleted_at is None
    assert entity.deleted_by is None
    assert entity.version_id == 3
    assert len(session.added) == 2  # EntityVersion + AuditEvent


def test_restore_blocked_on_unique_conflict_or_deleted_parent():
    session = _FakeSession()
    entity = _DummyEntity(version_id=2, is_deleted=True)

    with pytest.raises(RestoreError, match="unique"):
        restore_entity(
            session=session,
            entity=entity,
            entity_type="STUDENT",
            actor_id=uuid.uuid4(),
            expected_version=2,
            has_unique_conflict=True,
        )

    with pytest.raises(RestoreError, match="parent"):
        restore_entity(
            session=session,
            entity=entity,
            entity_type="ROOM",
            actor_id=uuid.uuid4(),
            expected_version=2,
            parent_is_deleted=True,
        )
