import uuid

import pytest

from app.models.facility import Floor, Room, Zone
from app.modules.auth.service import ConflictError
from app.modules.facilities.service import FacilityService
from app.services.soft_delete import SoftDeleteError


MANAGER = {"id": uuid.uuid4(), "role": "MANAGER"}


class _MemorySession:
    def __init__(self):
        self.added = []

    def add(self, item):
        self.added.append(item)


class _MemoryFacilityRepository:
    def __init__(self):
        self.zones = {}
        self.floors = {}
        self.rooms = {}
        self.active_stays = {}
        self.active_stay_genders = {}
        self.locked_room_ids = []

    def get_zone(self, zone_id):
        return self.zones.get(zone_id)

    def get_zone_by_code(self, code):
        return next((zone for zone in self.zones.values() if zone.code == code), None)

    def save_zone(self, zone):
        self.zones[zone.id] = zone

    def has_active_floors(self, zone_id):
        return any(floor.zone_id == zone_id and not floor.is_deleted for floor in self.floors.values())

    def get_floor(self, floor_id):
        return self.floors.get(floor_id)

    def get_floor_by_code(self, zone_id, code):
        return next(
            (floor for floor in self.floors.values() if floor.zone_id == zone_id and floor.code == code),
            None,
        )

    def save_floor(self, floor):
        self.floors[floor.id] = floor

    def has_active_rooms(self, floor_id):
        return any(room.floor_id == floor_id and not room.is_deleted for room in self.rooms.values())

    def get_room(self, room_id):
        return self.rooms.get(room_id)

    def get_room_for_update(self, room_id):
        self.locked_room_ids.append(room_id)
        return self.get_room(room_id)

    def get_room_by_code(self, floor_id, code):
        return next(
            (room for room in self.rooms.values() if room.floor_id == floor_id and room.code == code),
            None,
        )

    def save_room(self, room):
        self.rooms[room.id] = room

    def get_room_hierarchy(self, room_id):
        room = self.rooms.get(room_id)
        floor = self.floors.get(room.floor_id) if room else None
        zone = self.zones.get(floor.zone_id) if floor else None
        return (room, floor, zone) if room and floor and zone else None

    def list_room_hierarchies_for_allocation(self):
        hierarchies = []
        for room_id in self.rooms:
            hierarchy = self.get_room_hierarchy(room_id)
            if hierarchy is not None:
                hierarchies.append(hierarchy)
        return hierarchies

    def list_room_hierarchies_for_update(self, *, zone_id=None, floor_id=None):
        hierarchies = self.list_room_hierarchies_for_allocation()
        selected = [
            hierarchy
            for hierarchy in hierarchies
            if (zone_id is None or hierarchy[2].id == zone_id)
            and (floor_id is None or hierarchy[1].id == floor_id)
        ]
        self.locked_room_ids.extend(room.id for room, _floor, _zone in selected)
        return selected

    def count_active_stays(self, room_id):
        return self.active_stays.get(room_id, 0)

    def list_active_stay_genders(self, room_id):
        return self.active_stay_genders.get(room_id, [])

    def has_active_stays(self, room_id):
        return self.count_active_stays(room_id) > 0

    def has_gender_conflict(self, room, gender):
        hierarchy = self.get_room_hierarchy(room.id)
        return hierarchy is None or not FacilityService.is_gender_eligible(*hierarchy, gender)


def _service(repo):
    return FacilityService(repo=repo, session=_MemorySession())


def _room_hierarchy(repo, *, zone_gender="MALE", floor_gender=None, room_gender=None):
    zone = Zone(id=uuid.uuid4(), code="A", name="North", gender_designation=zone_gender, status="ACTIVE", is_deleted=False)
    floor = Floor(id=uuid.uuid4(), zone_id=zone.id, code="1", name="First", status="ACTIVE", is_deleted=False)
    room = Room(
        id=uuid.uuid4(),
        floor_id=floor.id,
        code="101",
        capacity=4,
        gender_designation=room_gender,
        operational_status="ACTIVE",
        version_id=1,
        is_deleted=False,
    )
    floor.gender_designation = floor_gender
    repo.zones[zone.id] = zone
    repo.floors[floor.id] = floor
    repo.rooms[room.id] = room
    return zone, floor, room


def test_deleted_zone_codes_remain_reserved():
    repo = _MemoryFacilityRepository()
    existing = Zone(id=uuid.uuid4(), code="A", name="Old", status="ACTIVE", is_deleted=True)
    repo.zones[existing.id] = existing

    with pytest.raises(ConflictError, match="code"):
        _service(repo).create_zone(actor=MANAGER, data={"code": "A", "name": "New"})


def test_room_gender_eligibility_uses_most_specific_designation():
    repo = _MemoryFacilityRepository()
    _zone, _floor, room = _room_hierarchy(repo, zone_gender="MALE", floor_gender="FEMALE")
    service = _service(repo)

    assert service.is_room_eligible(room_id=room.id, student_gender="FEMALE")
    assert not service.is_room_eligible(room_id=room.id, student_gender="MALE")


def test_unmarked_occupied_room_is_eligible_only_for_current_residents_gender():
    repo = _MemoryFacilityRepository()
    _zone, _floor, room = _room_hierarchy(
        repo,
        zone_gender=None,
        floor_gender=None,
        room_gender=None,
    )
    repo.active_stays[room.id] = 1
    repo.active_stay_genders[room.id] = ["FEMALE"]
    service = _service(repo)

    assert service.is_room_eligible(room_id=room.id, student_gender="FEMALE")
    assert not service.is_room_eligible(room_id=room.id, student_gender="MALE")


def test_room_availability_is_derived_from_occupancy_and_maintenance():
    repo = _MemoryFacilityRepository()
    _zone, _floor, room = _room_hierarchy(repo)
    service = _service(repo)

    repo.active_stays[room.id] = 3
    assert service.get_room_details(actor=MANAGER, room_id=room.id)["availability_status"] == "AVAILABLE"
    repo.active_stays[room.id] = 4
    assert service.get_room_details(actor=MANAGER, room_id=room.id)["availability_status"] == "FULL"

    room.operational_status = "MAINTENANCE"
    assert service.get_room_details(actor=MANAGER, room_id=room.id)["availability_status"] == "MAINTENANCE"


def test_room_capacity_cannot_be_reduced_below_active_reservations():
    repo = _MemoryFacilityRepository()
    _zone, _floor, room = _room_hierarchy(repo)
    repo.active_stays[room.id] = 5

    with pytest.raises(ConflictError, match="capacity"):
        _service(repo).update_room(
            actor=MANAGER,
            room_id=room.id,
            expected_version=1,
            data={"capacity": 4},
            reason="Capacity correction",
        )


@pytest.mark.parametrize("entity_type", ["zone", "floor", "room"])
def test_gender_designation_cannot_conflict_with_current_residents(entity_type):
    repo = _MemoryFacilityRepository()
    zone, floor, room = _room_hierarchy(repo, zone_gender=None, floor_gender=None, room_gender=None)
    entity = {"zone": zone, "floor": floor, "room": room}[entity_type]
    entity.gender_designation = "FEMALE"
    repo.active_stays[room.id] = 1
    repo.active_stay_genders[room.id] = ["FEMALE"]
    service = _service(repo)

    with pytest.raises(ConflictError, match="[Gg]ender"):
        if entity_type == "zone":
            service.update_zone(
                actor=MANAGER,
                zone_id=zone.id,
                data={"gender_designation": "MALE"},
                reason="Correct designation",
            )
        elif entity_type == "floor":
            service.update_floor(
                actor=MANAGER,
                floor_id=floor.id,
                data={"gender_designation": "MALE"},
                reason="Correct designation",
            )
        else:
            service.update_room(
                actor=MANAGER,
                room_id=room.id,
                expected_version=1,
                data={"gender_designation": "MALE"},
                reason="Correct designation",
            )

    assert entity.gender_designation == "FEMALE"
    assert repo.locked_room_ids == [room.id]


@pytest.mark.parametrize("entity_type", ["zone", "floor"])
def test_deactivating_parent_locks_descendant_rooms(entity_type):
    repo = _MemoryFacilityRepository()
    zone, floor, room = _room_hierarchy(repo)
    service = _service(repo)

    if entity_type == "zone":
        service.update_zone(
            actor=MANAGER,
            zone_id=zone.id,
            data={"status": "INACTIVE"},
            reason="Temporarily close zone",
        )
    else:
        service.update_floor(
            actor=MANAGER,
            floor_id=floor.id,
            data={"status": "INACTIVE"},
            reason="Temporarily close floor",
        )

    assert repo.locked_room_ids == [room.id]


def test_zone_cannot_be_deleted_while_it_has_active_floors():
    repo = _MemoryFacilityRepository()
    zone, _floor, _room = _room_hierarchy(repo)

    with pytest.raises(SoftDeleteError, match="active floors"):
        _service(repo).delete_zone(actor=MANAGER, zone_id=zone.id, reason="cleanup")


def test_facility_mutations_require_an_audit_reason():
    repo = _MemoryFacilityRepository()
    zone = Zone(
        id=uuid.uuid4(),
        code="B",
        name="South",
        status="ACTIVE",
        is_deleted=False,
    )
    repo.save_zone(zone)
    service = _service(repo)

    with pytest.raises(ValueError, match="reason"):
        service.delete_zone(actor=MANAGER, zone_id=zone.id)

    repo = _MemoryFacilityRepository()
    _zone, _floor, room = _room_hierarchy(repo)
    service = _service(repo)
    with pytest.raises(ValueError, match="reason"):
        service.update_room(
            actor=MANAGER,
            room_id=room.id,
            expected_version=1,
            data={"code": "102"},
        )
