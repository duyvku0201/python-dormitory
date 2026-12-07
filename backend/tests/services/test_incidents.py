"""Unit and DB tests for incident reporting and immutable event transitions."""

from datetime import date
import uuid

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.history import AuditEvent
from app.models.incident import Incident, IncidentEvent
from app.models.student import Student
from app.modules.incidents.service import IncidentService
from app.security.permissions import ForbiddenError
from app.services.unit_of_work import UnitOfWork


def _seed_incident_actors(db_app):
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
            email_normalized=f"stu1-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="STUDENT",
            status="ACTIVE",
        )
        u2 = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"stu2-{uuid.uuid4().hex[:6]}@example.test",
            password_hash="hash",
            role="STUDENT",
            status="ACTIVE",
        )
        db.session.add_all([manager, u1, u2])
        db.session.flush()
        s1 = Student(
            id=uuid.uuid4(),
            user_id=u1.id,
            student_code=f"SV{uuid.uuid4().hex[:6]}",
            cccd=f"005{uuid.uuid4().int % 10**9:09d}",
            full_name="Student One",
            date_of_birth=date(2004, 1, 1),
            gender="MALE",
            phone_number="0901000001",
            address="Hanoi",
            faculty="CS",
            class_name="CS01",
            academic_year="2024",
        )
        s2 = Student(
            id=uuid.uuid4(),
            user_id=u2.id,
            student_code=f"SV{uuid.uuid4().hex[:6]}",
            cccd=f"006{uuid.uuid4().int % 10**9:09d}",
            full_name="Student Two",
            date_of_birth=date(2004, 1, 2),
            gender="FEMALE",
            phone_number="0901000002",
            address="Hanoi",
            faculty="CS",
            class_name="CS02",
            academic_year="2024",
        )
        db.session.add_all([s1, s2])
        db.session.commit()
        return {
            "manager_id": str(manager.id),
            "u1_id": str(u1.id),
            "u2_id": str(u2.id),
            "s1_id": str(s1.id),
        }


def test_incident_full_lifecycle_records_immutable_events(db_app):
    ctx = _seed_incident_actors(db_app)
    with db_app.app_context():
        student = {"id": ctx["u1_id"], "role": "STUDENT"}
        manager = {"id": ctx["manager_id"], "role": "MANAGER"}

        with UnitOfWork():
            inc = IncidentService().create_incident(actor=student, description="Broken fan in room 101")
            inc_id = inc.id
        assert db.session.get(Incident, inc_id).status == "SUBMITTED"

        for target in ("RECEIVED", "IN_PROGRESS", "RESOLVED", "CLOSED"):
            with UnitOfWork():
                inc = IncidentService().transition_incident(
                    actor=manager,
                    incident_id=inc_id,
                    to_status=target,
                    note=f"Moving to {target}",
                )
            assert inc.status == target

        assert inc.closed_at is not None
        events = (
            db.session.query(IncidentEvent)
            .filter_by(incident_id=inc_id)
            .order_by(IncidentEvent.created_at.asc())
            .all()
        )
        assert [e.to_status for e in events] == ["SUBMITTED", "RECEIVED", "IN_PROGRESS", "RESOLVED", "CLOSED"]
        assert db.session.query(AuditEvent).filter_by(entity_type="INCIDENT", record_id=inc_id).count() == 5

        # CLOSED is terminal; cannot reopen
        with pytest.raises(ValueError, match="terminal|CLOSED"):
            with UnitOfWork():
                IncidentService().transition_incident(
                    actor=manager,
                    incident_id=inc_id,
                    to_status="IN_PROGRESS",
                    note="Cannot reopen",
                )


def test_invalid_transition_skipping_states_is_rejected(db_app):
    ctx = _seed_incident_actors(db_app)
    with db_app.app_context():
        student = {"id": ctx["u1_id"], "role": "STUDENT"}
        manager = {"id": ctx["manager_id"], "role": "MANAGER"}
        with UnitOfWork():
            inc = IncidentService().create_incident(actor=student, description="Water leak")
            inc_id = inc.id

        with pytest.raises(ValueError, match="transition"):
            with UnitOfWork():
                IncidentService().transition_incident(
                    actor=manager,
                    incident_id=inc_id,
                    to_status="RESOLVED",
                )


def test_student_ownership_and_self_close(db_app):
    ctx = _seed_incident_actors(db_app)
    with db_app.app_context():
        s1 = {"id": ctx["u1_id"], "role": "STUDENT"}
        s2 = {"id": ctx["u2_id"], "role": "STUDENT"}
        with UnitOfWork():
            inc = IncidentService().create_incident(actor=s1, description="Flickering light")
            inc_id = inc.id

        # Another student cannot view or close
        with pytest.raises(ForbiddenError):
            IncidentService().get_incident(actor=s2, incident_id=inc_id)
        with pytest.raises(ForbiddenError):
            with UnitOfWork():
                IncidentService().close_incident(actor=s2, incident_id=inc_id, note="Not mine")

        # Owner can close
        with UnitOfWork():
            closed = IncidentService().close_incident(actor=s1, incident_id=inc_id, note="No longer needed")
        assert closed.status == "CLOSED"
        assert closed.closed_at is not None
