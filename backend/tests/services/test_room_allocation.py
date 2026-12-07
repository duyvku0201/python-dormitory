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
from app.modules.applications.allocation import RoomAllocator
from app.modules.auth.service import ConflictError
from app.modules.facilities.repository import FacilityRepository


def _manager():
    account = UserAccount(
        id=uuid.uuid4(), email_normalized=f"{uuid.uuid4()}@example.com",
        password_hash="hashed", role="MANAGER", status="ACTIVE", is_deleted=False,
    )
    db.session.add(account)
    db.session.flush()
    return account


def _add_room(*, zone_gender=None, floor_gender=None, room_gender=None,
              capacity=4, status="ACTIVE", zone_code=None):
    zone = Zone(
        id=uuid.uuid4(), code=zone_code or f"Z-{uuid.uuid4().hex[:6]}",
        name="Zone", gender_designation=zone_gender,
        status="ACTIVE", is_deleted=False,
    )
    db.session.add(zone)
    db.session.flush()
    floor = Floor(
        id=uuid.uuid4(), zone_id=zone.id, code=f"F-{uuid.uuid4().hex[:6]}",
        name="Floor", gender_designation=floor_gender,
        status="ACTIVE", is_deleted=False,
    )
    db.session.add(floor)
    db.session.flush()
    room = Room(
        id=uuid.uuid4(), floor_id=floor.id, code=f"R-{uuid.uuid4().hex[:6]}",
        capacity=capacity, gender_designation=room_gender,
        operational_status=status, version_id=1, is_deleted=False,
    )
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
    return room


def _seed_active_resident(room, gender="FEMALE", manager=None):
    account = UserAccount(
        id=uuid.uuid4(), email_normalized=f"{uuid.uuid4()}@example.com",
        password_hash="hashed", role="STUDENT", status="ACTIVE", is_deleted=False,
    )
    db.session.add(account)
    db.session.flush()
    student = Student(
        id=uuid.uuid4(), user_id=account.id,
        student_code=f"S-{uuid.uuid4().hex[:8]}",
        cccd=f"{uuid.uuid4().int % 10**16:016d}",
        full_name="Resident", date_of_birth=date(2000, 1, 1),
        gender=gender, phone_number="000", address="Test",
        faculty="Test", class_name="Test", academic_year="2026",
        is_deleted=False,
    )
    today = date.today()
    period = StayPeriod(
        id=uuid.uuid4(), name="Allocation period",
        starts_on=today - timedelta(days=30), ends_on=today + timedelta(days=60),
        status="OPEN", room_total_price=Decimal("1000"),
        water_fee_per_student=Decimal("90"), created_by=manager.id,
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


def test_allocation_prefers_zone_then_floor_then_room_and_requested_capacity(db_app):
    with db_app.app_context():
        zone_preferred_other_capacity = _add_room(
            zone_gender="FEMALE", capacity=6, zone_code="A")
        floor_preferred_requested_capacity = _add_room(
            zone_gender="MALE", floor_gender="FEMALE", capacity=4, zone_code="B")
        zone_and_capacity_preferred = _add_room(
            zone_gender="FEMALE", capacity=4, zone_code="C")
        db.session.commit()

        candidates = RoomAllocator(FacilityRepository(db.session)).candidates(
            student_gender="FEMALE", desired_capacity=4)
        assert candidates == [
            zone_and_capacity_preferred,
            zone_preferred_other_capacity,
            floor_preferred_requested_capacity,
        ]


def test_allocation_excludes_gender_conflicts_full_and_maintenance_rooms(db_app):
    with db_app.app_context():
        manager = _manager()
        eligible = _add_room(zone_gender="FEMALE")
        conflicting = _add_room(zone_gender="MALE", room_gender="MALE")
        full = _add_room(zone_gender="FEMALE")
        maintenance = _add_room(zone_gender="FEMALE", status="MAINTENANCE")
        db.session.flush()
        for _ in range(full.capacity):
            _seed_active_resident(full, "FEMALE", manager)
        db.session.commit()

        candidates = RoomAllocator(FacilityRepository(db.session)).candidates(
            student_gender="FEMALE", desired_capacity=4)
        assert candidates == [eligible]
        assert conflicting not in candidates
        assert maintenance not in candidates


def test_room_is_locked_and_capacity_rechecked_before_reservation(db_app):
    with db_app.app_context():
        manager = _manager()
        room = _add_room(zone_gender="FEMALE")
        db.session.flush()
        for _ in range(room.capacity):
            _seed_active_resident(room, "FEMALE", manager)
        db.session.commit()

        allocator = RoomAllocator(FacilityRepository(db.session))
        with pytest.raises(ConflictError, match="capacity"):
            allocator.lock_room(room_id=room.id, student_gender="FEMALE")


def test_unmarked_room_with_active_residents_rejects_other_genders(db_app):
    with db_app.app_context():
        manager = _manager()
        room = _add_room()
        db.session.flush()
        _seed_active_resident(room, "FEMALE", manager)
        db.session.commit()
        allocator = RoomAllocator(FacilityRepository(db.session))

        assert allocator.candidates(student_gender="MALE", desired_capacity=4) == []
        with pytest.raises(ConflictError, match="gender"):
            allocator.lock_room(room_id=room.id, student_gender="MALE")
