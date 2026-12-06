import uuid

import pytest

from app.models.facility import Floor, Room, Zone
from app.modules.auth.service import ConflictError
from app.modules.applications.allocation import RoomAllocator


class _MemoryFacilityRepository:
    def __init__(self):
        self.hierarchies = {}
        self.active_stays = {}
        self.active_stay_genders = {}
        self.locked_rooms = []

    def list_room_hierarchies_for_allocation(self):
        return list(self.hierarchies.values())

    def get_room_hierarchy(self, room_id):
        return self.hierarchies.get(room_id)

    def get_room_for_update(self, room_id):
        self.locked_rooms.append(room_id)
        hierarchy = self.get_room_hierarchy(room_id)
        return hierarchy[0] if hierarchy else None

    def count_active_stays(self, room_id):
        return self.active_stays.get(room_id, 0)

    def list_active_stay_genders(self, room_id):
        return self.active_stay_genders.get(room_id, [])


def _add_room(repo, *, zone_gender=None, floor_gender=None, room_gender=None, capacity=4, status="ACTIVE"):
    zone = Zone(
        id=uuid.uuid4(),
        code=str(len(repo.hierarchies)),
        name="Zone",
        gender_designation=zone_gender,
        status="ACTIVE",
        is_deleted=False,
    )
    floor = Floor(
        id=uuid.uuid4(),
        zone_id=zone.id,
        code="1",
        name="Floor",
        gender_designation=floor_gender,
        status="ACTIVE",
        is_deleted=False,
    )
    room = Room(
        id=uuid.uuid4(),
        floor_id=floor.id,
        code=str(len(repo.hierarchies)),
        capacity=capacity,
        gender_designation=room_gender,
        operational_status=status,
        version_id=1,
        is_deleted=False,
    )
    repo.hierarchies[room.id] = (room, floor, zone)
    return room


def test_allocation_prefers_zone_then_floor_then_room_and_requested_capacity():
    repo = _MemoryFacilityRepository()
    zone_preferred_other_capacity = _add_room(
        repo, zone_gender="FEMALE", capacity=6
    )
    floor_preferred_requested_capacity = _add_room(
        repo, zone_gender="MALE", floor_gender="FEMALE", capacity=4
    )
    zone_and_capacity_preferred = _add_room(
        repo, zone_gender="FEMALE", capacity=4
    )

    candidates = RoomAllocator(repo).candidates(
        student_gender="FEMALE",
        desired_capacity=4,
    )

    assert candidates == [
        zone_and_capacity_preferred,
        zone_preferred_other_capacity,
        floor_preferred_requested_capacity,
    ]


def test_allocation_excludes_gender_conflicts_full_and_maintenance_rooms():
    repo = _MemoryFacilityRepository()
    eligible = _add_room(repo, zone_gender="FEMALE")
    conflicting = _add_room(repo, zone_gender="MALE", room_gender="MALE")
    full = _add_room(repo, zone_gender="FEMALE")
    maintenance = _add_room(repo, zone_gender="FEMALE", status="MAINTENANCE")
    repo.active_stays[full.id] = full.capacity

    candidates = RoomAllocator(repo).candidates(
        student_gender="FEMALE",
        desired_capacity=4,
    )

    assert candidates == [eligible]
    assert conflicting not in candidates
    assert maintenance not in candidates


def test_room_is_locked_and_capacity_rechecked_before_reservation():
    repo = _MemoryFacilityRepository()
    room = _add_room(repo, zone_gender="FEMALE")
    repo.active_stays[room.id] = room.capacity
    allocator = RoomAllocator(repo)

    with pytest.raises(ConflictError, match="capacity"):
        allocator.lock_room(room_id=room.id, student_gender="FEMALE")

    assert repo.locked_rooms == [room.id]


def test_unmarked_room_with_active_residents_rejects_other_genders():
    repo = _MemoryFacilityRepository()
    room = _add_room(repo)
    repo.active_stays[room.id] = 1
    repo.active_stay_genders[room.id] = ["FEMALE"]
    allocator = RoomAllocator(repo)

    assert allocator.candidates(student_gender="MALE", desired_capacity=4) == []

    with pytest.raises(ConflictError, match="gender"):
        allocator.lock_room(room_id=room.id, student_gender="MALE")
