"""Tests for Student profile service: CRUD, masking, RBAC, soft delete/restore."""

import uuid
from datetime import date

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract
from app.models.facility import Floor, Room, Zone
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.students.schemas import mask_national_id
from app.modules.students.service import StudentService
from app.security.permissions import ForbiddenError
from app.services.soft_delete import SoftDeleteError
from app.services.unit_of_work import UnitOfWork


def test_mask_national_id_hides_full_cccd():
    assert mask_national_id("079203001234") == "********1234"
    assert mask_national_id("1234") == "1234"
    assert mask_national_id(None) is None


def test_student_can_only_update_own_phone_and_address(db_app):
    with db_app.app_context():
        manager = UserAccount(
            id=uuid.uuid4(), email_normalized=f"manager-{uuid.uuid4()}@example.com",
            password_hash="hashed", role="MANAGER", status="ACTIVE", is_deleted=False,
        )
        db.session.add(manager)
        db.session.flush()
        service = StudentService(session=db.session)
        user_id = uuid.uuid4()
        db.session.add(UserAccount(
            id=user_id, email_normalized=f"student-{uuid.uuid4()}@example.com",
            password_hash="hashed", role="STUDENT", status="ACTIVE", is_deleted=False,
        ))
        db.session.flush()
        manager_actor = {"id": manager.id, "role": "MANAGER"}

        with UnitOfWork(db.session):
            student = service.create_student(
                actor=manager_actor,
                data={
                    "user_id": user_id,
                    "student_code": "SV001",
                    "full_name": "Nguyen Van A",
                    "cccd": "079203001234",
                    "phone_number": "0901111111",
                    "address": "HCMC",
                    "date_of_birth": "2000-01-01",
                    "gender": "FEMALE",
                    "faculty": "Test",
                    "class_name": "Test",
                    "academic_year": "2026",
                },
            )
            student_id = student.id

        db.session.expire_all()
        persisted = db.session.get(Student, student_id)
        assert persisted.date_of_birth == date(2000, 1, 1)
        assert persisted.gender == "FEMALE"
        assert persisted.faculty == "Test"
        assert persisted.class_name == "Test"
        assert persisted.academic_year == "2026"
        with UnitOfWork(db.session):
            updated = service.update_student(
                actor={"id": user_id, "role": "STUDENT"},
                student_id=student_id, expected_version=1,
                data={"phone_number": "0902222222", "address": "Ha Noi"},
            )

        db.session.expire_all()
        persisted = db.session.get(Student, student_id)
        assert persisted.phone_number == "0902222222"
        assert persisted.version_id == 2
        with pytest.raises(ForbiddenError):
            with UnitOfWork(db.session):
                service.update_student(
                    actor={"id": user_id, "role": "STUDENT"},
                    student_id=student_id, expected_version=2,
                    data={"full_name": "Hacker"},
                )

        other_id = uuid.uuid4()
        db.session.add(UserAccount(
            id=other_id, email_normalized=f"other-{uuid.uuid4()}@example.com",
            password_hash="hashed", role="STUDENT", status="ACTIVE", is_deleted=False,
        ))
        db.session.commit()
        with pytest.raises(ForbiddenError):
            with UnitOfWork(db.session):
                service.update_student(
                    actor={"id": other_id, "role": "STUDENT"},
                    student_id=student_id, expected_version=2,
                    data={"phone_number": "0903333333"},
                )


def test_delete_student_blocked_when_active_contract_exists(db_app):
    with db_app.app_context():
        manager = UserAccount(
            id=uuid.uuid4(), email_normalized=f"manager-{uuid.uuid4()}@example.com",
            password_hash="hashed", role="MANAGER", status="ACTIVE", is_deleted=False,
        )
        student_account = UserAccount(
            id=uuid.uuid4(), email_normalized=f"student-{uuid.uuid4()}@example.com",
            password_hash="hashed", role="STUDENT", status="ACTIVE", is_deleted=False,
        )
        db.session.add_all([manager, student_account])
        db.session.flush()
        student = Student(
            id=uuid.uuid4(), user_id=student_account.id,
            student_code="SV002", cccd="079203009999",
            full_name="Tran Thi B", date_of_birth=date(2000, 1, 1),
            gender="FEMALE", phone_number="", address="", faculty="Test",
            class_name="Test", academic_year="2026", is_deleted=False,
        )
        period = StayPeriod(
            id=uuid.uuid4(), name="Period", starts_on=date.today(),
            ends_on=date.today().replace(year=date.today().year + 1),
            status="OPEN", room_total_price=1000000,
            water_fee_per_student=100000, created_by=manager.id,
        )
        zone = Zone(id=uuid.uuid4(), code="Z", name="Zone",
                    status="ACTIVE", is_deleted=False)
        db.session.add_all([student, period, zone])
        db.session.flush()
        floor = Floor(id=uuid.uuid4(), zone_id=zone.id, code="1",
                      name="Floor", status="ACTIVE", is_deleted=False)
        db.session.add(floor)
        db.session.flush()
        room = Room(id=uuid.uuid4(), floor_id=floor.id, code="101", capacity=4,
                    operational_status="ACTIVE", version_id=1, is_deleted=False)
        db.session.add(room)
        db.session.flush()
        application = Application(
            id=uuid.uuid4(), student_id=student.id, stay_period_id=period.id,
            desired_capacity=4, status="APPROVED", version_id=1,
        )
        db.session.add(application)
        db.session.flush()
        contract = Contract(
            id=uuid.uuid4(), application_id=application.id, student_id=student.id,
            stay_period_id=period.id, current_room_id=room.id,
            status="PENDING_CHECKIN", starts_on=period.starts_on,
            ends_on=period.ends_on, version_id=1,
        )
        db.session.add(contract)
        db.session.flush()
        db.session.expire_all()
        persisted_zone = db.session.get(Zone, zone.id)
        persisted_floor = db.session.get(Floor, floor.id)
        persisted_room = db.session.get(Room, room.id)
        persisted_student = db.session.get(Student, student.id)
        persisted_period = db.session.get(StayPeriod, period.id)
        persisted_application = db.session.get(Application, application.id)
        persisted_contract = db.session.get(Contract, contract.id)
        assert persisted_zone is not None
        assert persisted_floor is not None
        assert persisted_room is not None
        assert persisted_student is not None
        assert persisted_period is not None
        assert persisted_application is not None
        assert persisted_contract is not None
        assert persisted_floor.zone_id == persisted_zone.id
        assert persisted_room.floor_id == persisted_floor.id
        assert persisted_student.user_id == student_account.id
        assert persisted_application.student_id == persisted_student.id
        assert persisted_application.stay_period_id == persisted_period.id
        assert persisted_contract.application_id == persisted_application.id
        assert persisted_contract.student_id == persisted_student.id
        assert persisted_contract.stay_period_id == persisted_period.id
        assert persisted_contract.current_room_id == persisted_room.id
        db.session.commit()

        with pytest.raises(SoftDeleteError, match="active contract"):
            with UnitOfWork(db.session):
                StudentService(session=db.session).delete_student(
                    actor={"id": manager.id, "role": "MANAGER"},
                    student_id=student.id, expected_version=1, reason="cleanup",
                )
        db.session.expire_all()
        assert db.session.get(Student, student.id).is_deleted is False
