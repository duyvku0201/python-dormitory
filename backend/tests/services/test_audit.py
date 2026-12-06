"""Tests for append-only audit event service."""

import uuid

from app.services.audit import record_audit_event


class _DummySession:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)


def test_record_audit_event_appends_event():
    session = _DummySession()
    actor_id = uuid.uuid4()
    record_id = uuid.uuid4()
    request_id = uuid.uuid4()

    event = record_audit_event(
        session=session,
        actor_id=actor_id,
        action="UPDATE",
        entity_type="STUDENT",
        record_id=record_id,
        previous_version=1,
        new_version=2,
        reason="phone updated",
        change_details={"phone": ["0901", "0902"]},
        request_id=request_id,
    )

    assert len(session.added) == 1
    assert event.actor_id == actor_id
    assert event.action == "UPDATE"
    assert event.entity_type == "STUDENT"
    assert event.record_id == record_id
    assert event.previous_version == 1
    assert event.new_version == 2
    assert event.reason == "phone updated"
    assert event.change_details == {"phone": ["0901", "0902"]}
    assert event.request_id == request_id
