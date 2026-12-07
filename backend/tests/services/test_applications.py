import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.history import EntityVersion
from app.models.invoice import Invoice
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.applications.service import ApplicationService
from app.modules.auth.service import ConflictError
from app.security.permissions import ForbiddenError
from app.services.unit_of_work import UnitOfWork


def _account(role, suffix):
    account = UserAccount(
        id=uuid.uuid4(),
        email_normalized=f"{suffix}-{uuid.uuid4()}@example.com",
        password_hash="hashed",
        role=role,
        status="ACTIVE",
        is_deleted=False,
    )
    db.session.add(account)
    return account


def _setup(db_app):
    with db_app.app_context():
        student_account = _account("STUDENT", "student")
        manager = _account("MANAGER", "manager")
        db.session.flush()
        student = Student(
            id=uuid.uuid4(),
            user_id=student_account.id,
            student_code=f"S-{uuid.uuid4().hex[:8]}",
            cccd=f"{uuid.uuid4().int % 10**16:016d}",
            full_name="Test Student",
            date_of_birth=date(2000, 1, 1),
            gender="FEMALE",
            phone_number="000",
            address="Test",
            faculty="Test",
            class_name="Test",
            academic_year="2026",
            is_deleted=False,
        )
        today = date.today()
        period = StayPeriod(
            id=uuid.uuid4(),
            name="Current period",
            starts_on=today - timedelta(days=30),
            ends_on=today + timedelta(days=60),
            status="OPEN",
            room_total_price=Decimal("1000.00"),
            water_fee_per_student=Decimal("90.00"),
            created_by=manager.id,
        )
        zone = Zone(id=uuid.uuid4(), code=f"Z-{uuid.uuid4().hex[:6]}", name="Zone",
                    gender_designation=None, status="ACTIVE", is_deleted=False)
        db.session.add_all([student, period, zone])
        db.session.flush()
        floor = Floor(id=uuid.uuid4(), zone_id=zone.id, code="1", name="Floor",
                      gender_designation=None, status="ACTIVE", is_deleted=False)
        db.session.add(floor)
        db.session.flush()
        room = Room(id=uuid.uuid4(), floor_id=floor.id, code="101", capacity=6,
                    gender_designation=None, operational_status="ACTIVE",
                    version_id=1, is_deleted=False)
        db.session.add(room)
        db.session.flush()
        db.session.expire_all()
        persisted_zone = db.session.get(Zone, zone.id)
        persisted_floor = db.session.get(Floor, floor.id)
        persisted_room = db.session.get(Room, room.id)
        persisted_student = db.session.get(Student, student.id)
        persisted_period = db.session.get(StayPeriod, period.id)
        assert persisted_zone is not None
        assert persisted_floor is not None
        assert persisted_room is not None
        assert persisted_student is not None
        assert persisted_period is not None
        assert persisted_floor.zone_id == persisted_zone.id
        assert persisted_room.floor_id == persisted_floor.id
        assert persisted_student.user_id == student_account.id
        assert persisted_period.created_by == manager.id
        db.session.commit()
        ids = (student.id, period.id, room.id, student_account.id, manager.id)

    def service():
        return ApplicationService(
            repo=None,
            facility_repo=None,
            session=db.session,
        )

    return service, ids


def test_student_can_reapply_after_rejected_application(db_app):
    service, (student_id, period_id, room_id, student_user_id, manager_id) = _setup(db_app)
    student_actor = {"id": student_user_id, "role": "STUDENT"}
    manager_actor = {"id": manager_id, "role": "MANAGER"}

    with db_app.app_context():
        with UnitOfWork(db.session):
            first = service().create_application(actor=student_actor,
                data={"stay_period_id": period_id, "desired_capacity": 4})
            first_id = first.id
        with pytest.raises(ConflictError, match="active application"):
            with UnitOfWork(db.session):
                service().create_application(actor=student_actor,
                    data={"stay_period_id": period_id, "desired_capacity": 4})
        with UnitOfWork(db.session):
            service().reject_application(actor=manager_actor, application_id=first_id,
                                         expected_version=1, reason="No room available")
        with UnitOfWork(db.session):
            second = service().create_application(actor=student_actor,
                data={"stay_period_id": period_id, "desired_capacity": 4})
            assert second.id != first_id
            assert second.status == "PENDING"
            db.session.flush()
            persisted = db.session.get(Application, second.id)
            assert persisted is not None


def test_initial_application_snapshot_contains_submission_time(db_app):
    service, (_student_id, period_id, _room_id, student_user_id, _manager_id) = _setup(db_app)
    with db_app.app_context():
        with UnitOfWork(db.session):
            application = service().create_application(
                actor={"id": student_user_id, "role": "STUDENT"},
                data={"stay_period_id": period_id, "desired_capacity": 4},
            )
        snapshot = db.session.query(EntityVersion).filter_by(
            entity_type="APPLICATION", entity_id=application.id, version_no=1
        ).one()
        assert application.submitted_at is not None
        assert snapshot.snapshot_json["submitted_at"] is not None


def test_manager_cannot_cancel_a_student_application(db_app):
    service, (_student_id, period_id, _room_id, student_user_id, manager_id) = _setup(db_app)
    student_actor = {"id": student_user_id, "role": "STUDENT"}
    manager_actor = {"id": manager_id, "role": "MANAGER"}
    with db_app.app_context():
        with UnitOfWork(db.session):
            application = service().create_application(actor=student_actor,
                data={"stay_period_id": period_id, "desired_capacity": 4})
            application_id = application.id
        with pytest.raises(ForbiddenError):
            with UnitOfWork(db.session):
                service().cancel_application(actor=manager_actor, application_id=application_id,
                                             expected_version=1, reason="Use rejection")
        db.session.expire_all()
        assert db.session.get(Application, application_id).status == "PENDING"
        with UnitOfWork(db.session):
            cancelled = service().cancel_application(actor=student_actor,
                application_id=application_id, expected_version=1)
        db.session.expire_all()
        assert db.session.get(Application, application_id).status == "CANCELLED"
        assert cancelled.status == "CANCELLED"


def test_approval_creates_reservation_contract_invoices_and_history(db_app):
    service, (_student_id, period_id, room_id, student_user_id, manager_id) = _setup(db_app)
    student_actor = {"id": student_user_id, "role": "STUDENT"}
    manager_actor = {"id": manager_id, "role": "MANAGER"}
    due_at = datetime.now(timezone.utc) + timedelta(days=7)
    with db_app.app_context():
        with UnitOfWork(db.session):
            application = service().create_application(actor=student_actor,
                data={"stay_period_id": period_id, "desired_capacity": 4})
            application_id = application.id
        with UnitOfWork(db.session):
            service().review_application(actor=manager_actor, application_id=application_id,
                                         expected_version=1, reason="Reviewed")
        with UnitOfWork(db.session):
            approved, contract, invoices = service().approve_application(
                actor=manager_actor, application_id=application_id, expected_version=2,
                room_id=room_id, due_at=due_at, reason="Approved")

        db.session.expire_all()
        persisted_app = db.session.get(Application, application_id)
        persisted_contract = db.session.get(Contract, contract.id)
        persisted_stays = db.session.query(RoomStay).filter_by(contract_id=contract.id).all()
        persisted_invoices = db.session.query(Invoice).filter_by(contract_id=contract.id).all()
        assert persisted_app.status == "APPROVED"
        assert persisted_contract.status == "PENDING_PAYMENT"
        assert persisted_contract.starts_on == date.today()
        assert len(persisted_invoices) == 2
        assert {invoice.type for invoice in persisted_invoices} == {"RENT", "WATER"}
        rent = next(invoice for invoice in persisted_invoices if invoice.type == "RENT")
        water = next(invoice for invoice in persisted_invoices if invoice.type == "WATER")
        assert rent.amount == Decimal("166.67")
        assert water.amount == Decimal("90.00")
        assert all(invoice.due_at == due_at for invoice in persisted_invoices)
        assert len(persisted_stays) == 1 and persisted_stays[0].status == "RESERVED"
        assert db.session.query(EntityVersion).filter_by(entity_type="APPLICATION", entity_id=application_id).count() >= 3


def test_approval_failure_rolls_back_all_staged_application_records(db_app):
    service, (_student_id, period_id, room_id, student_user_id, manager_id) = _setup(db_app)
    student_actor = {"id": student_user_id, "role": "STUDENT"}
    manager_actor = {"id": manager_id, "role": "MANAGER"}
    with db_app.app_context():
        with UnitOfWork(db.session):
            application = service().create_application(actor=student_actor,
                data={"stay_period_id": period_id, "desired_capacity": 4})
            application_id = application.id
        with UnitOfWork(db.session):
            service().review_application(actor=manager_actor, application_id=application_id,
                                         expected_version=1, reason="Reviewed")

        with pytest.raises(IntegrityError):
            with UnitOfWork(db.session):
                service().approve_application(actor=manager_actor, application_id=application_id,
                    expected_version=2, room_id=room_id,
                    due_at=datetime.now(timezone.utc) + timedelta(days=7),
                    reason="Approval test")
                db.session.add(EntityVersion(
                    id=uuid.uuid4(), entity_type="APPLICATION", entity_id=application_id,
                    version_no=2, snapshot_schema_version=1, snapshot_json={},
                    actor_id=manager_id, reason="duplicate constraint injection",
                ))

        db.session.expire_all()
        persisted_app = db.session.get(Application, application_id)
        assert persisted_app.status == "UNDER_REVIEW"
        assert db.session.query(Contract).filter_by(application_id=application_id).count() == 0
        assert db.session.query(RoomStay).join(Contract, RoomStay.contract_id == Contract.id).filter(
            Contract.application_id == application_id
        ).count() == 0
