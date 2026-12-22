"""Room candidate ranking and capacity-safe reservation selection."""

from __future__ import annotations

from typing import Any

from app.models.facility import Floor, Room, Zone
from app.modules.auth.service import ConflictError
from app.modules.facilities.service import FacilityService


class RoomAllocator:
    """Rank eligible rooms and recheck capacity while holding the room lock."""

    def __init__(self, facility_repo: Any) -> None:
        self.repo = facility_repo

    @staticmethod
    def _active(room: Room, floor: Floor, zone: Zone) -> bool:
        return (
            not room.is_deleted
            and not floor.is_deleted
            and not zone.is_deleted
            and room.operational_status == "ACTIVE"
            and floor.status == "ACTIVE"
            and zone.status == "ACTIVE"
        )

    @staticmethod
    def _designation_rank(designation: str | None, student_gender: str) -> int:
        if designation is None:
            return 1
        return 0 if designation.strip().upper() == student_gender.strip().upper() else 2

    def _has_gender_conflict(self, room_id: Any, student_gender: str) -> bool:
        return any(
            not isinstance(gender, str)
            or gender.strip().upper() != student_gender.strip().upper()
            for gender in self.repo.list_active_stay_genders(room_id)
        )

    def candidates(self, *, student_gender: str, desired_capacity: int) -> list[Room]:
        if desired_capacity not in {4, 6, 8}:
            raise ValueError("desired_capacity must be one of 4, 6, or 8")
        ranked: list[tuple[tuple[Any, ...], Room]] = []
        for room, floor, zone in self.repo.list_room_hierarchies_for_allocation():
            if not self._active(room, floor, zone):
                continue
            if not FacilityService.is_gender_eligible(room, floor, zone, student_gender):
                continue
            if self._has_gender_conflict(room.id, student_gender):
                continue
            if self.repo.count_active_stays(room.id) >= room.capacity:
                continue
            rank = (
                self._designation_rank(zone.gender_designation, student_gender),
                self._designation_rank(floor.gender_designation, student_gender),
                self._designation_rank(room.gender_designation, student_gender),
                room.capacity != desired_capacity,
                zone.code,
                floor.code,
                room.code,
            )
            ranked.append((rank, room))
        ranked.sort(key=lambda candidate: candidate[0])
        return [room for _rank, room in ranked]

    def candidate_page(
        self, *, student_gender: str, desired_capacity: int, page: int, page_size: int
    ) -> tuple[list[Room], int]:
        if desired_capacity not in {4, 6, 8}:
            raise ValueError("desired_capacity must be one of 4, 6, or 8")
        rows, total = self.repo.list_eligible_room_page(
            student_gender=student_gender,
            desired_capacity=desired_capacity,
            page=page,
            page_size=page_size,
        )
        return [room for room, _floor, _zone in rows], total

    def lock_room(self, *, room_id: Any, student_gender: str) -> Room:
        room = self.repo.get_room_for_update(room_id)
        hierarchy = self.repo.get_room_hierarchy(room_id) if room is not None else None
        if hierarchy is None:
            raise LookupError("Room not found")
        room, floor, zone = hierarchy
        if not self._active(room, floor, zone):
            raise ConflictError("Room is inactive, deleted, or under maintenance")
        if not FacilityService.is_gender_eligible(room, floor, zone, student_gender):
            raise ConflictError("Room is not eligible for the student's gender")
        if self._has_gender_conflict(room.id, student_gender):
            raise ConflictError("Room contains residents of another gender")
        if self.repo.count_active_stays(room.id) >= room.capacity:
            raise ConflictError("Room has no remaining capacity")
        return room
