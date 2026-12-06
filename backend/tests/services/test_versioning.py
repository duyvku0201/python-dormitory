"""Tests for entity versioning and JSONB snapshot service."""

import uuid
import pytest

from app.services.versioning import (
    SNAPSHOT_ENTITY_TYPES,
    VersioningError,
    build_snapshot,
    record_version,
)


class _DummySession:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)


class _DummyStudent:
    __tablename__ = "students"

    def __init__(self):
        self.id = uuid.uuid4()
        self.version_id = 1
        self.student_code = "SV001"
        self.full_name = "Nguyen Van A"
        self.password_hash = "secret_hash_should_not_appear"
        self.token = "secret_token"


def test_build_snapshot_excludes_secret_and_hash_fields():
    student = _DummyStudent()
    snap = build_snapshot(student)
    assert snap["student_code"] == "SV001"
    assert snap["full_name"] == "Nguyen Van A"
    assert "password_hash" not in snap
    assert "token" not in snap


def test_record_version_accepts_only_five_snapshot_entities():
    assert SNAPSHOT_ENTITY_TYPES == {"STUDENT", "ROOM", "APPLICATION", "CONTRACT", "INVOICE"}
    session = _DummySession()
    with pytest.raises(VersioningError):
        record_version(
            session=session,
            entity_type="PAYMENT",
            entity_id=uuid.uuid4(),
            version_no=1,
            snapshot={"amount": 100},
            actor_id=uuid.uuid4(),
        )


def test_record_version_appends_entity_version():
    session = _DummySession()
    entity_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    ev = record_version(
        session=session,
        entity_type="STUDENT",
        entity_id=entity_id,
        version_no=2,
        snapshot={"student_code": "SV001"},
        actor_id=actor_id,
        reason="update profile",
    )
    assert len(session.added) == 1
    assert ev.entity_type == "STUDENT"
    assert ev.entity_id == entity_id
    assert ev.version_no == 2
    assert ev.actor_id == actor_id
    assert ev.reason == "update profile"
