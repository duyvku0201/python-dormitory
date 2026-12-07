import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.auth.service import ConflictError
from app.modules.facilities.service import FacilityService
from app.services.soft_delete import SoftDeleteError
from app.services.unit_of_work import UnitOfWork


MANAGER = None


def _account(role="MANAGER"):
    account = UserAccount(
        id=uuid.uuid4(), email_normalized=f"{uuid.uuid4()}@example.com",
        password_hash="hashed", role=role, status="ACTIVE", is_deleted=False,
    )
    db.session.add(account)
    return account


def _hierarchy(*, zone_gender="MALE", floor_gender=None, room_gender=None, capacity=4,
               room_status="ACTIVE"):
    zone = Zone(id=uuid.uuid4(), code=f"Z-{uuid.uuid4().hex[:6]}",
                name="North", gender_designation=zone_gender,
                status="ACTIVE", is_deleted=False)
    db.session.add(zone)
    db.session.flush()
    floor = Floor(id=uuid.uuid4(), zone_id=zone.id, code="1", name="First",
                  gender_designation=floor_gender, status="ACTIVE", is_deleted=False)
    db.session.add(floor)
    db.session.flush()
    room = Room(id=uuid.uuid4(), floor_id=floor.id, code=f"R-{uuid.uuid4().hex[:6]}",
                capacity=capacity, gender_designation=room_gender,
                operational_status=room_status, version_id=1, is_deleted=False)
    db.session.add(room)
    db.session.flush()
    db.session.expire_all()
    persisted_zone = db.session.get(Zone, zone.id)
    persisted_floor = db.session.get(Floor, floor.id)
    persisted_room = db.session.get(Room, room.id)
    assert persisted_zone is not None
    assert persisted_floor is not None
    assert persisted_room is not None
    assert persisted_floor.zone_id == persisted_zone.id
    assert persisted_room.floor_id == persisted_floor.id
    return zone, floor, room


def _seed_resident(room, gender="FEMALE", manager=None):
    account = _account("STUDENT")
    db.session.flush()
    student = Student(
        id=uuid.uuid4(), user_id=account.id,
        student_code=f"S-{uuid.uuid4().hex[:8]}", cccd=f"{uuid.uuid4().int % 10**16:016d}",
        full_name="Resident", date_of_birth=date(2000, 1, 1), gender=gender,
        phone_number="000", address="Test", faculty="Test", class_name="Test",
        academic_year="2026", is_deleted=False,
    )
    today = date.today()
    period = StayPeriod(
        id=uuid.uuid4(), name="Resident period", starts_on=today - timedelta(days=30),
        ends_on=today + timedelta(days=60), status="OPEN",
        room_total_price=Decimal("1000"), water_fee_per_student=Decimal("90"),
        created_by=manager.id,
    )
    db.session.add_all([student, period])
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
        status="PENDING_PAYMENT", starts_on=today,
        ends_on=period.ends_on, version_id=1,
    )
    db.session.add(contract)
    db.session.flush()
    stay = RoomStay(
        id=uuid.uuid4(), contract_id=contract.id, room_id=room.id,
        status="RESERVED", starts_on=today, created_by=manager.id,
    )
    db.session.add(stay)
    db.session.flush()
    db.session.expire_all()
    persisted_period = db.session.get(StayPeriod, period.id)
    persisted_student = db.session.get(Student, student.id)
    persisted_application = db.session.get(Application, application.id)
    persisted_contract = db.session.get(Contract, contract.id)
    persisted_stay = db.session.get(RoomStay, stay.id)
    assert persisted_period is not None
    assert persisted_student is not None
    assert persisted_application is not None
    assert persisted_contract is not None
    assert persisted_stay is not None
    assert persisted_student.user_id == account.id
    assert persisted_application.student_id == persisted_student.id
    assert persisted_application.stay_period_id == persisted_period.id
    assert persisted_contract.application_id == persisted_application.id
    assert persisted_contract.student_id == persisted_student.id
    assert persisted_contract.stay_period_id == persisted_period.id
    assert persisted_contract.current_room_id == room.id
    assert persisted_stay.contract_id == persisted_contract.id
    assert persisted_stay.room_id == room.id
    return student


def test_deleted_zone_codes_remain_reserved(db_app):
    with db_app.app_context():
        manager = _account()
        db.session.flush()
        zone = Zone(id=uuid.uuid4(), code="A", name="Old", status="ACTIVE",
                    is_deleted=True, deleted_at=date.today(), deleted_by=manager.id)
        db.session.add(zone)
        db.session.commit()
        actor = {"id": manager.id, "role": "MANAGER"}
        with pytest.raises(ConflictError, match="code"):
            with UnitOfWork(db.session):
                FacilityService(session=db.session).create_zone(
                    actor=actor, data={"code": "A", "name": "New"})


def test_room_gender_eligibility_uses_most_specific_designation(db_app):
    with db_app.app_context():
        manager = _account()
        db.session.flush()
        _zone, floor, room = _hierarchy(zone_gender="MALE", floor_gender="FEMALE")
        db.session.commit()
        service = FacilityService(session=db.session)
        assert service.is_room_eligible(room_id=room.id, student_gender="FEMALE")
        assert not service.is_room_eligible(room_id=room.id, student_gender="MALE")


def test_unmarked_occupied_room_is_eligible_only_for_current_residents_gender(db_app):
    with db_app.app_context():
        manager = _account()
        db.session.flush()
        _zone, _floor, room = _hierarchy(zone_gender=None, floor_gender=None, room_gender=None)
        db.session.commit()
        _seed_resident(room, "FEMALE", manager)
        db.session.commit()
        service = FacilityService(session=db.session)
        assert service.is_room_eligible(room_id=room.id, student_gender="FEMALE")
        assert not service.is_room_eligible(room_id=room.id, student_gender="MALE")


def test_room_availability_is_derived_from_occupancy_and_maintenance(db_app):
    with db_app.app_context():
        manager = _account()
        db.session.flush()
        _zone, _floor, room = _hierarchy()
        db.session.commit()
        service = FacilityService(session=db.session)
        actor = {"id": manager.id, "role": "MANAGER"}
        for _ in range(3):
            _seed_resident(room, "MALE", manager)
        db.session.commit()
        assert service.get_room_details(actor=actor, room_id=room.id)["availability_status"] == "AVAILABLE"
        for _ in range(1):
            _seed_resident(room, "MALE", manager)
        db.session.commit()
        assert service.get_room_details(actor=actor, room_id=room.id)["availability_status"] == "FULL"
        with UnitOfWork(db.session):
            service.update_room(actor=actor, room_id=room.id, expected_version=1,
                                data={"operational_status": "MAINTENANCE"}, reason="Maintenance")
        assert service.get_room_details(actor=actor, room_id=room.id)["availability_status"] == "MAINTENANCE"


def test_room_capacity_cannot_be_reduced_below_active_reservations(db_app):
    with db_app.app_context():
        manager = _account()
        db.session.flush()
        _zone, _floor, room = _hierarchy(zone_gender=None)
        db.session.commit()
        for _ in range(5):
            _seed_resident(room, "MALE", manager)
        db.session.commit()
        service = FacilityService(session=db.session)
        with pytest.raises(ConflictError, match="capacity"):
            with UnitOfWork(db.session):
                service.update_room(actor={"id": manager.id, "role": "MANAGER"},
                    room_id=room.id, expected_version=1, data={"capacity": 4},
                    reason="Capacity correction")


@pytest.mark.parametrize("entity_type", ["zone", "floor", "room"])
def test_gender_designation_cannot_conflict_with_current_residents(db_app, entity_type):
    with db_app.app_context():
        manager = _account()
        db.session.flush()
        zone, floor, room = _hierarchy(zone_gender=None, floor_gender=None, room_gender=None)
        db.session.commit()
        _seed_resident(room, "FEMALE", manager)
        db.session.commit()
        service = FacilityService(session=db.session)
        actor = {"id": manager.id, "role": "MANAGER"}
        with pytest.raises(ConflictError, match="[Gg]ender"):
            with UnitOfWork(db.session):
                if entity_type == "zone":
                    service.update_zone(actor=actor, zone_id=zone.id,
                        data={"gender_designation": "MALE"}, reason="Correct")
                elif entity_type == "floor":
                    service.update_floor(actor=actor, floor_id=floor.id,
                        data={"gender_designation": "MALE"}, reason="Correct")
                else:
                    service.update_room(actor=actor, room_id=room.id, expected_version=1,
                        data={"gender_designation": "MALE"}, reason="Correct")
        db.session.expire_all()
        assert db.session.get({"zone": Zone, "floor": Floor, "room": Room}[entity_type],
                              {"zone": zone.id, "floor": floor.id, "room": room.id}[entity_type]).gender_designation is None


@pytest.mark.parametrize("entity_type", ["zone", "floor"])
def test_deactivating_parent_locks_descendant_rooms(db_app, entity_type):
    with db_app.app_context():
        manager = _account()
        db.session.flush()
        zone, floor, room = _hierarchy()
        db.session.commit()
        service = FacilityService(session=db.session)
        actor = {"id": manager.id, "role": "MANAGER"}
        with UnitOfWork(db.session):
            if entity_type == "zone":
                service.update_zone(actor=actor, zone_id=zone.id,
                    data={"status": "INACTIVE"}, reason="Temporarily close")
            else:
                service.update_floor(actor=actor, floor_id=floor.id,
                    data={"status": "INACTIVE"}, reason="Temporarily close")
        db.session.expire_all()
        persisted = db.session.get({"zone": Zone, "floor": Floor}[entity_type],
                                   {"zone": zone.id, "floor": floor.id}[entity_type])
        assert persisted.status == "INACTIVE"
        assert db.session.get(Room, room.id).operational_status == "ACTIVE"


def test_zone_cannot_be_deleted_while_it_has_active_floors(db_app):
    with db_app.app_context():
        manager = _account()
        db.session.flush()
        zone, _floor, _room = _hierarchy()
        db.session.commit()
        with pytest.raises(SoftDeleteError, match="active floors"):
            with UnitOfWork(db.session):
                FacilityService(session=db.session).delete_zone(
                    actor={"id": manager.id, "role": "MANAGER"},
                    zone_id=zone.id, reason="cleanup")


def test_facility_mutations_require_an_audit_reason(db_app):
    with db_app.app_context():
        manager = _account()
        db.session.flush()
        zone = Zone(id=uuid.uuid4(), code="B", name="South",
                    status="ACTIVE", is_deleted=False)
        db.session.add(zone)
        db.session.commit()
        service = FacilityService(session=db.session)
        with pytest.raises(ValueError, match="reason"):
            service.delete_zone(actor={"id": manager.id, "role": "MANAGER"},
                                zone_id=zone.id)
        _zone, _floor, room = _hierarchy()
        db.session.commit()
        with pytest.raises(ValueError, match="reason"):
            service.update_room(actor={"id": manager.id, "role": "MANAGER"},
                room_id=room.id, expected_version=1, data={"code": "102"})
