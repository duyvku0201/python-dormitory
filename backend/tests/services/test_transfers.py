import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, ContractTransfer, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.history import AuditEvent, EntityVersion
from app.models.payment import FinancialAdjustment
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.auth.service import ConflictError
from app.modules.contracts.repository import ContractRepository
from app.modules.contracts.transfer_service import TransferService
from app.modules.facilities.repository import FacilityRepository
from app.services.unit_of_work import UnitOfWork


@pytest.fixture
def session(db_app):
    with db_app.app_context():
        yield db.session
        db.session.rollback()
        db.session.remove()


def _seed_contract(session):
    today = date.today()
    manager_id, student_user_id, student_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    zone_id, floor_id = uuid.uuid4(), uuid.uuid4()
    current_room_id, target_room_id = uuid.uuid4(), uuid.uuid4()
    period_id, contract_id, application_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    starts_on, ends_on = today - timedelta(days=10), today + timedelta(days=20)
    manager = UserAccount(
        id=manager_id,
        email_normalized=f"{manager_id}@example.test",
        password_hash="test-hash",
        role="MANAGER",
        status="ACTIVE",
    )
    student_user = UserAccount(
        id=student_user_id,
        email_normalized=f"{student_user_id}@example.test",
        password_hash="test-hash",
        role="STUDENT",
        status="ACTIVE",
    )
    zone = Zone(id=zone_id, code=f"Z-{zone_id.hex[:8]}", name="Test zone", status="ACTIVE")
    floor = Floor(
        id=floor_id,
        zone_id=zone_id,
        code="1",
        name="Test floor",
        status="ACTIVE",
    )
    current_room = Room(
        id=current_room_id,
        floor_id=floor_id,
        code=f"R-{current_room_id.hex[:8]}",
        capacity=4,
        operational_status="ACTIVE",
        version_id=1,
    )
    target_room = Room(
        id=target_room_id,
        floor_id=floor_id,
        code=f"R-{target_room_id.hex[:8]}",
        capacity=6,
        operational_status="ACTIVE",
        version_id=1,
    )
    student = Student(
        id=student_id,
        user_id=student_user_id,
        student_code=f"S-{student_id.hex[:8]}",
        cccd=student_id.hex[:12],
        full_name="Test Student",
        date_of_birth=date(2000, 1, 1),
        gender="FEMALE",
        phone_number="000",
        address="Test address",
        faculty="Test faculty",
        class_name="Test class",
        academic_year="2026",
    )
    period = StayPeriod(
        id=period_id,
        name=f"Test period {period_id.hex[:8]}",
        starts_on=starts_on,
        ends_on=ends_on,
        status="OPEN",
        room_total_price=Decimal("1200.00"),
        water_fee_per_student=Decimal("90.00"),
        created_by=manager_id,
    )
    application = Application(
        id=application_id,
        student_id=student_id,
        stay_period_id=period_id,
        desired_capacity=4,
        status="APPROVED",
    )
    contract = Contract(
        id=contract_id,
        application_id=application_id,
        student_id=student_id,
        stay_period_id=period_id,
        current_room_id=current_room_id,
        status="ACTIVE",
        starts_on=starts_on,
        ends_on=ends_on,
        version_id=1,
    )
    room_stay = RoomStay(
        id=uuid.uuid4(),
        contract_id=contract_id,
        room_id=current_room_id,
        status="OCCUPIED",
        starts_on=starts_on,
        ends_on=None,
        created_by=manager_id,
    )
    session.add_all([manager, student_user, zone])
    session.flush()
    session.add_all([floor, student, period])
    session.flush()
    session.add_all([current_room, target_room])
    session.flush()
    session.add(application)
    session.flush()
    session.add(contract)
    session.flush()
    session.add(room_stay)
    session.flush()
    session.commit()
    return (
        manager_id,
        student_user_id,
        contract_id,
        room_stay.id,
        current_room_id,
        target_room_id,
        period_id,
        starts_on,
        ends_on,
    )


def _service(session):
    contract_repo = ContractRepository(session=session)
    facility_repo = FacilityRepository(session=session)
    return TransferService(
        repo=contract_repo,
        facility_repo=facility_repo,
        session=session,
    )


def _request(service, student_user_id, contract_id, target_room_id):
    return service.request_transfer(
        actor={"id": student_user_id, "role": "STUDENT"},
        contract_id=contract_id,
        target_room_id=target_room_id,
        expected_version=1,
        reason="Roommate accommodation",
    )


def _fill_target_room(session, *, target_room_id, period_id, ends_on, manager_id, capacity):
    for index in range(capacity):
        account_id, student_id = uuid.uuid4(), uuid.uuid4()
        application_id, contract_id = uuid.uuid4(), uuid.uuid4()
        session.add(
            UserAccount(
                id=account_id,
                email_normalized=f"{account_id}@example.test",
                password_hash="test-hash",
                role="STUDENT",
                status="ACTIVE",
            )
        )
        session.flush()
        session.add(
            Student(
                id=student_id,
                user_id=account_id,
                student_code=f"S-{student_id.hex[:8]}",
                cccd=student_id.hex[:12],
                full_name=f"Occupant {index}",
                date_of_birth=date(2000, 1, 1),
                gender="FEMALE",
                phone_number="000",
                address="Test address",
                faculty="Test faculty",
                class_name="Test class",
                academic_year="2026",
            )
        )
        session.flush()
        session.add(
            Application(
                id=application_id,
                student_id=student_id,
                stay_period_id=period_id,
                desired_capacity=4,
                status="APPROVED",
            )
        )
        session.flush()
        contract = Contract(
            id=contract_id,
            application_id=application_id,
            student_id=student_id,
            stay_period_id=period_id,
            current_room_id=target_room_id,
            status="ACTIVE",
            starts_on=date.today() - timedelta(days=10),
            ends_on=ends_on,
            version_id=1,
        )
        session.add(contract)
        session.flush()
        session.add(
            RoomStay(
                id=uuid.uuid4(),
                contract_id=contract_id,
                room_id=target_room_id,
                status="OCCUPIED",
                starts_on=contract.starts_on,
                ends_on=None,
                created_by=manager_id,
            )
        )
    session.commit()


def test_student_transfer_request_is_pending_without_changing_assignment(session):
    (
        _manager_id,
        student_user_id,
        contract_id,
        room_stay_id,
        current_room_id,
        target_room_id,
        *_,
    ) = _seed_contract(session)

    transfer = _request(_service(session), student_user_id, contract_id, target_room_id)
    transfer_id = transfer.id
    session.commit()
    session.expunge_all()

    persisted = session.get(ContractTransfer, transfer_id)
    contract = session.get(Contract, contract_id)
    room_stay = session.get(RoomStay, room_stay_id)
    assert (persisted.status, persisted.from_room_id, persisted.to_room_id) == (
        "PENDING",
        current_room_id,
        target_room_id,
    )
    assert contract.current_room_id == current_room_id
    assert room_stay.status == "OCCUPIED"
    assert (
        session.query(AuditEvent)
        .filter_by(action="TRANSFER_REQUEST", record_id=contract_id)
        .count()
        == 1
    )


def test_manager_approval_moves_room_and_creates_prorated_refund(session):
    (
        manager_id,
        student_user_id,
        contract_id,
        room_stay_id,
        _current_room_id,
        target_room_id,
        *_,
    ) = _seed_contract(session)
    transfer = _request(_service(session), student_user_id, contract_id, target_room_id)
    transfer_id = transfer.id
    session.commit()

    approved, _contract, adjustment = _service(session).approve_transfer(
        actor={"id": manager_id, "role": "MANAGER"},
        transfer_id=transfer_id,
        expected_version=1,
        reason="Approved",
    )
    adjustment_id = adjustment.id
    session.commit()
    session.expunge_all()

    persisted_transfer = session.get(ContractTransfer, transfer_id)
    contract = session.get(Contract, contract_id)
    old_stay = session.get(RoomStay, room_stay_id)
    new_stay = (
        session.query(RoomStay)
        .filter_by(contract_id=contract_id, status="OCCUPIED")
        .one()
    )
    adjustment = session.get(FinancialAdjustment, adjustment_id)
    assert (persisted_transfer.status, persisted_transfer.decision_reason) == (
        "APPROVED",
        "Approved",
    )
    assert (contract.current_room_id, contract.version_id) == (target_room_id, 2)
    assert (old_stay.status, old_stay.ends_on) == ("ENDED", date.today())
    assert (new_stay.room_id, new_stay.starts_on) == (target_room_id, date.today())
    assert (adjustment.kind, adjustment.amount) == ("REFUND", Decimal("66.67"))


def test_manager_approval_creates_prorated_charge_for_more_expensive_room(session):
    (
        manager_id,
        student_user_id,
        contract_id,
        _room_stay_id,
        current_room_id,
        target_room_id,
        *_,
    ) = _seed_contract(session)
    session.get(Room, current_room_id).capacity = 6
    session.get(Room, target_room_id).capacity = 4
    session.commit()
    transfer = _request(_service(session), student_user_id, contract_id, target_room_id)
    transfer_id = transfer.id
    session.commit()

    _transfer, _contract, adjustment = _service(session).approve_transfer(
        actor={"id": manager_id, "role": "MANAGER"},
        transfer_id=transfer_id,
        expected_version=1,
        reason="Approved",
    )
    adjustment_id = adjustment.id
    session.commit()
    session.expunge_all()

    persisted = session.get(FinancialAdjustment, adjustment_id)
    assert (persisted.kind, persisted.amount) == ("CHARGE", Decimal("66.67"))


def test_manager_approval_rechecks_target_capacity_before_moving(session):
    (
        manager_id,
        student_user_id,
        contract_id,
        room_stay_id,
        current_room_id,
        target_room_id,
        period_id,
        _starts_on,
        ends_on,
    ) = _seed_contract(session)
    _fill_target_room(
        session,
        target_room_id=target_room_id,
        period_id=period_id,
        ends_on=ends_on,
        manager_id=manager_id,
        capacity=6,
    )
    transfer = _request(_service(session), student_user_id, contract_id, target_room_id)
    transfer_id = transfer.id
    session.commit()

    with pytest.raises(ConflictError, match="no remaining capacity"):
        _service(session).approve_transfer(
            actor={"id": manager_id, "role": "MANAGER"},
            transfer_id=transfer_id,
            expected_version=1,
            reason="Approved",
        )

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).current_room_id == current_room_id
    assert session.get(RoomStay, room_stay_id).status == "OCCUPIED"
    assert session.get(ContractTransfer, transfer_id).status == "PENDING"
    assert (
        session.query(RoomStay)
        .filter_by(room_id=target_room_id, status="OCCUPIED")
        .count()
        == 6
    )


def test_student_cannot_request_transfer_to_an_ineligible_gender_area(session):
    (
        _manager_id,
        student_user_id,
        contract_id,
        room_stay_id,
        current_room_id,
        target_room_id,
        *_,
    ) = _seed_contract(session)
    target_room = session.get(Room, target_room_id)
    target_room.gender_designation = "MALE"
    session.commit()

    with pytest.raises(ConflictError, match="gender"):
        _request(_service(session), student_user_id, contract_id, target_room_id)

    session.rollback()
    session.expunge_all()
    assert session.get(Contract, contract_id).current_room_id == current_room_id
    assert session.get(RoomStay, room_stay_id).status == "OCCUPIED"
    assert session.query(ContractTransfer).count() == 0


def test_manager_rejection_leaves_room_assignment_unchanged(session):
    (
        manager_id,
        student_user_id,
        contract_id,
        room_stay_id,
        current_room_id,
        target_room_id,
        *_,
    ) = _seed_contract(session)
    transfer = _request(_service(session), student_user_id, contract_id, target_room_id)
    transfer_id = transfer.id
    session.commit()

    _service(session).reject_transfer(
        actor={"id": manager_id, "role": "MANAGER"},
        transfer_id=transfer_id,
        expected_version=1,
        reason="No availability",
    )
    session.commit()
    session.expunge_all()

    persisted = session.get(ContractTransfer, transfer_id)
    assert (persisted.status, persisted.decision_reason) == ("REJECTED", "No availability")
    assert session.get(Contract, contract_id).current_room_id == current_room_id
    assert session.get(RoomStay, room_stay_id).status == "OCCUPIED"


def test_approval_rolls_back_all_changes_when_database_constraint_fails(session):
    (
        manager_id,
        student_user_id,
        contract_id,
        room_stay_id,
        current_room_id,
        target_room_id,
        *_,
    ) = _seed_contract(session)
    transfer = _request(_service(session), student_user_id, contract_id, target_room_id)
    transfer_id = transfer.id
    session.commit()
    blocker = EntityVersion(
        id=uuid.uuid4(),
        entity_type="CONTRACT",
        entity_id=contract_id,
        version_no=2,
        snapshot_schema_version=1,
        snapshot_json={"existing": "version"},
        actor_id=manager_id,
        reason="Constraint rollback blocker",
    )
    session.add(blocker)
    session.commit()

    with pytest.raises(IntegrityError):
        with UnitOfWork(session):
            _service(session).approve_transfer(
                actor={"id": manager_id, "role": "MANAGER"},
                transfer_id=transfer_id,
                expected_version=1,
                reason="Approved",
            )

    session.expunge_all()
    contract = session.get(Contract, contract_id)
    old_stay = session.get(RoomStay, room_stay_id)
    persisted_transfer = session.get(ContractTransfer, transfer_id)
    assert (contract.current_room_id, contract.version_id) == (current_room_id, 1)
    assert (old_stay.status, old_stay.ends_on) == ("OCCUPIED", None)
    assert (persisted_transfer.status, persisted_transfer.decision_reason) == (
        "PENDING",
        None,
    )
    assert (
        session.query(RoomStay)
        .filter_by(contract_id=contract_id, status="OCCUPIED")
        .count()
        == 1
    )
    assert (
        session.query(FinancialAdjustment)
        .filter_by(contract_id=contract_id)
        .count()
        == 0
    )
    assert (
        session.query(EntityVersion)
        .filter_by(entity_type="CONTRACT", entity_id=contract_id, version_no=2)
        .count()
        == 1
    )
    assert (
        session.query(AuditEvent)
        .filter_by(action="TRANSFER", record_id=contract_id)
        .count()
        == 0
    )
